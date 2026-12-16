import java.io.*;
import java.lang.reflect.Field;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.*;
import net.minecraft.Util;
import net.minecraft.nbt.*;
import net.minecraft.util.profiling.jfr.JvmProfiler;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.storage.*;

/** Single owner, synchronous submissions, fixed inline DEFLATE. No shared or external writers. */
final class Store42 extends RegionFile {
    static final int HOST=0, REUSE=1, KEEP=2, CLOCK=3;
    private record Confirmed(byte[] raw,byte[] frame,int length,int offset) {}
    private final Confirmed[] cache;
    private final int arm;
    private final RegionStorageInfo storage;
    private final ByteBuffer header;
    final Channel42 io;
    private boolean busy,broken;
    private byte[] next;
    private int length;
    long retained,peak;
    int hits,skipped;

    private static Field field(String name) throws ReflectiveOperationException {
        Field f=RegionFile.class.getDeclaredField(name);
        f.setAccessible(true);
        return f;
    }
    Store42(Path file,int arm) throws Exception {
        this(file,arm,new RegionStorageInfo("chronon",null,"entities"));
    }
    private Store42(Path file,int arm,RegionStorageInfo info) throws Exception {
        super(info,file,file.getParent(),RegionFileVersion.VERSION_DEFLATE,true);
        this.storage=info;
        this.arm=arm;
        cache=arm==HOST?null:new Confirmed[1024];
        var channel=field("file");
        io=new Channel42((FileChannel)channel.get(this));
        channel.set(this,io);
        header=((ByteBuffer)field("header").get(this)).duplicate().clear();
    }

    static int nowSeconds() { return (int)(Util.getEpochMillis()/1000L); }
    static int slot(ChunkPos p) {
        if (p.x>>5!=6 || p.z>>5!=6) throw new IllegalArgumentException("foreign region");
        return (p.z&31)*32+(p.x&31);
    }
    int location(ChunkPos pos) { return header.getInt(4*slot(pos)); }
    int stamp(ChunkPos pos) { return header.getInt(4096+4*slot(pos)); }

    private void begin() throws IOException {
        if (busy || broken) throw new IOException("reentrant, failed or closed store");
        busy=true;
    }
    private void finish(boolean ok) {
        next=null;
        busy=false;
        if (!ok) {
            broken=true;
            invalidate();
        }
    }
    synchronized void invalidate() {
        if (cache!=null) Arrays.fill(cache,null);
        retained=0;
    }
    private void remove(int k) {
        var old=cache[k];
        if (old!=null) {
            retained-=old.raw.length+(old.frame==null?0:old.frame.length);
            cache[k]=null;
        }
    }
    // Called by the real RegionFile.ChunkBuffer when a fresh stream closes.
    @Override protected synchronized void write(ChunkPos pos,ByteBuffer payload) throws IOException {
        if (!busy || broken) throw new IOException("untracked write");
        if (cache!=null) {
            length=payload.remaining();
            if (length>4096 || payload.get(payload.position()+4)!=2) throw new IOException("outside fixture");
            if (arm==REUSE) {
                next=new byte[length];
                payload.duplicate().get(next);
            }
        }
        super.write(pos,payload);
    }

    private void keep(ChunkPos pos) throws IOException {
        int at=4096+4*slot(pos);
        int stamp=nowSeconds();
        if (arm==KEEP || stamp!=header.getInt(at)) {
            header.putInt(at,stamp);
            io.write(header.rewind(),0);
        } else skipped++;
        // Preserve the host's inline-record external-file cleanup, including errors.
        Files.deleteIfExists(getPath().getParent().resolve("c."+pos.x+"."+pos.z+".mcc"));
    }

    synchronized void save(ChunkPos pos,CompoundTag tag) throws IOException {
        int k=slot(pos);
        begin();
        boolean ok=false;
        try {
            if (arm==HOST) {
                try (var out=getChunkDataOutputStream(pos)) { NbtIo.write(tag,out); }
            } else {
                var buf=new ByteArrayOutputStream(2048);
                NbtIo.write(tag,new DataOutputStream(buf));
                byte[] raw=buf.toByteArray();
                var old=cache[k];
                if (old!=null && old.offset==location(pos) && Arrays.equals(old.raw,raw)) {
                    hits++;
                    JvmProfiler.INSTANCE.onRegionFileWrite(storage,pos,RegionFileVersion.VERSION_DEFLATE,old.length-4);
                    if (arm==REUSE) {
                        super.write(pos,ByteBuffer.wrap(old.frame));
                        cache[k]=new Confirmed(old.raw,old.frame,old.length,location(pos));
                    } else keep(pos);
                } else {
                    remove(k);
                    length=0;
                    try (var out=getChunkDataOutputStream(pos)) { out.write(raw); }
                    if (length==0 || arm==REUSE && next==null) throw new IOException("missing record");
                    cache[k]=new Confirmed(raw,next,length,location(pos));
                    retained+=raw.length+(next==null?0:next.length);
                    peak=Math.max(peak,retained);
                }
            }
            ok=true;
        } finally { finish(ok); }
    }

    @Override public synchronized void clear(ChunkPos pos) throws IOException {
        int k=slot(pos);
        begin();
        boolean ok=false;
        try {
            if (cache!=null) remove(k);
            super.clear(pos);
            ok=true;
        } finally { finish(ok); }
    }
    @Override public synchronized void flush() throws IOException {
        begin();
        boolean ok=false;
        try { super.flush(); ok=true; }
        finally { finish(ok); }
    }
    @Override public synchronized void close() throws IOException {
        if (busy) throw new IOException("in flight");
        broken=true;
        invalidate();
        io.closing=true;
        super.close();
    }
}

package research.deadlines;

import java.io.*;
import java.nio.file.*;
import java.util.*;
import net.minecraft.Util;
import net.minecraft.nbt.*;
import net.minecraft.util.profiling.jfr.JvmProfiler;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.storage.*;
import research.deadlines.mixin.Access43;
import static research.deadlines.Save15.*;

/** Scoped to one disposable region and one window. Only the winning IOWorker version reaches stream(). */
public final class Cache43 {
    static final class Written extends DataOutputStream {
        Written() { super(OutputStream.nullOutputStream()); }
    }
    record Entry(Write request,byte[] raw,int size,int location) {}
    static volatile Cache43 session;
    final Path path;
    final int arm;
    final Entry[] entries=new Entry[1024];
    final Write[] latest=new Write[1024];
    volatile RegionFile file;
    volatile boolean broken;

    Cache43(Path path,int arm) {
        this.path=path.toAbsolutePath().normalize();
        this.arm=arm;
    }
    static int key(ChunkPos p) { return 32*(p.z&31)+(p.x&31); }
    // Invoked on submission. An unconfirmed predecessor or a newer pending request forbids reuse.
    void note(Write w,ChunkPos pos) {
        w.cache=this;
        w.key=key(pos);
        w.prior=latest[w.key];
        if (w.prior!=null) {
            w.overlap=w.prior.done==0;
            w.prior.newer=true;
        }
        latest[w.key]=w;
    }
    public static void forget(RegionFile f,ChunkPos pos) {
        var c=session;
        if (c==null || c.file!=f) return;
        if (pos==null) {
            Arrays.fill(c.entries,null);
            c.file=null;
        } else c.entries[key(pos)]=null;
    }
    public static void poison(RegionFile f) {
        var c=session;
        if (c!=null && c.file==f) {
            c.broken=true;
            forget(f,null);
        }
    }
    static void sample(Write w,boolean before) {
        var header=((Access43)w.region).header43();
        int at=4*w.key;
        int p=header.getInt(at),s=header.getInt(at+4096);
        if (before) {
            w.old=p;
            w.oldStamp=s;
        } else {
            w.location=p;
            w.stamp=s;
        }
    }
    public static DataOutputStream stream(RegionFile f,ChunkPos pos,CompoundTag tag) throws IOException {
        var w=current.get();
        var c=session;
        if (w==null || w.tag!=tag || c==null || w.cache!=c || w.key!=key(pos)
                || !f.getPath().toAbsolutePath().normalize().equals(c.path))
            return f.getChunkDataOutputStream(pos);
        synchronized (f) {
            if (c.file!=f) {
                Arrays.fill(c.entries,null);
                c.file=f;
            }
            w.region=f;
            sample(w,true);
            w.lo=(int)(Util.getEpochMillis()/1000L);
            if (c.arm==0 || c.broken || ((Access43)f).version43()!=RegionFileVersion.VERSION_DEFLATE)
                return f.getChunkDataOutputStream(pos);
            try {
                c.commit(w,f,pos,tag);
                return new Written();
            } catch (IOException | RuntimeException failure) {
                poison(f);
                current.remove();
                throw failure;
            }
        }
    }
    public static void encode(CompoundTag tag,DataOutput out) throws IOException {
        if (!(out instanceof Written)) NbtIo.write(tag,out);
    }
    private void commit(Write w,RegionFile f,ChunkPos pos,CompoundTag tag) throws IOException {
        var bytes=new ByteArrayOutputStream(2048);
        NbtIo.write(tag,new DataOutputStream(bytes));
        byte[] raw=bytes.toByteArray();
        var old=entries[w.key];
        if (old!=null && old.request==w.prior && !w.overlap && !w.newer && w.prior.done>0 &&
                !w.prior.failed && w.old==old.location && Arrays.equals(raw,old.raw)) {
            var access=(Access43)f;
            JvmProfiler.INSTANCE.onRegionFileWrite(access.info43(),pos,access.version43(),old.size-4);
            int stamp=(int)(Util.getEpochMillis()/1000L);
            if (arm==1 || stamp!=w.oldStamp) {
                w.action=2;
                access.header43().putInt(4096+4*w.key,stamp);
                access.writeHeader43();
            } else w.action=3;
            Files.deleteIfExists(access.external43(pos));
            entries[w.key]=new Entry(w,old.raw,old.size,w.old);
        } else {
            w.action=1;
            entries[w.key]=null;
            try (var out=f.getChunkDataOutputStream(pos)) { out.write(raw); }
            int location=((Access43)f).header43().getInt(4*w.key);
            if (w.data!=null && w.data.length<=4096 && w.data[4]==2 && (location&255)==1)
                entries[w.key]=new Entry(w,raw,w.data.length,location);
        }
    }
}

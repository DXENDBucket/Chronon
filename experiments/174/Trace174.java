package research.line;

import java.util.concurrent.locks.LockSupport;
import java.nio.ByteBuffer;
import java.util.IdentityHashMap;
import java.util.zip.CRC32C;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.ChunkAccess;
import static research.line.Bench49.*;

/** Observe the server's write futures, including requests outside the measured rectangle. */
public final class Trace174 {
    public interface Access {
        boolean chronon$checkpoint(ChunkAccess chunk);
    }
    private static final int LIMIT=8192;
    private static final int[] turn=new int[LIMIT],x=new int[LIMIT],z=new int[LIMIT],kind=new int[LIMIT];
    private static final long[] start=new long[LIMIT],returned=new long[LIMIT],finished=new long[LIMIT];
    private static final long[] entered=new long[LIMIT],file=new long[LIMIT],written=new long[LIMIT],
        exited=new long[LIMIT],bytes=new long[LIMIT],crc=new long[LIMIT],version=new long[LIMIT];
    private static final IdentityHashMap<CompoundTag,Integer> tags=new IdentityHashMap<>();
    private static final ThreadLocal<Integer> current=new ThreadLocal<>();
    private static int request;
    static long prepareNs,checkpointNs,barrier;
    static int count;
    private static long now() { return System.nanoTime()-epoch; }

    public static long track(CompoundTag tag) {
        if (Writes107.world!=null) {
            int id=Writes107.issued;
            version[id]=tag.getLong("LastUpdate");
            synchronized(tags) { check(tags.put(tag,id)==null,"reused live tag"); }
        }
        return System.nanoTime();
    }
    public static void enter(CompoundTag tag) {
        Integer id;
        synchronized(tags) { id=tags.remove(tag); }
        if (id!=null) {
            check(current.get()==null,"nested store");
            current.set(id);
            entered[id]=now();
        }
    }
    public static void beginFile(ByteBuffer buf) {
        Integer id=current.get();
        if (id==null) return;
        check(file[id]==0,"duplicate file write");
        bytes[id]=buf.remaining();
        CRC32C hash=new CRC32C();
        hash.update(buf.duplicate());
        crc[id]=hash.getValue();
        file[id]=now();
    }
    public static void endFile() {
        Integer id=current.get();
        if (id!=null) written[id]=now();
    }
    public static void leave() {
        Integer id=current.get();
        if (id!=null) {
            exited[id]=now();
            current.remove();
        }
    }

    static void record(int id,ChunkPos p,long begin,long submitted,boolean target) {
        check(id<LIMIT && (request==0 || target),"unmatched checkpoint");
        start[id]=begin-epoch;
        returned[id]=submitted-epoch;
        turn[id]=step;
        x[id]=p.x;
        z[id]=p.z;
        kind[id]=target?request+1:0;
    }
    static void done(int id) { finished[id]=now(); }

    static void checkpoint(ServerLevel w) {
        prepareNs=checkpointNs=barrier=count=0;
        if (step<1023 || step>1031) return;
        long t=System.nanoTime();
        var access=(Access)(Object)w.getChunkSource().chunkMap;
        int page=Wide143.COUNT/8;
        int from=step==1023?0:(step-1024)*page;
        int to=step==1023?Wide143.COUNT:from+page;
        request=step==1023?1:2;
        for(int i=from;i<to;i++) {
            var c=w.getChunk(i%4,i/4);
            c.setUnsaved(true);
            int before=Wide143.issued;
            check(access.chronon$checkpoint(c) && Wide143.issued==before+1,"missing request "+i);
            count++;
        }
        request=0;
        checkpointNs=System.nanoTime()-t;
        if (step==1023) {
            long a=System.nanoTime();
            while (Writes107.done.get()!=Writes107.issued || Wide143.completed.get()!=Wide143.issued) {
                check(Writes107.failed.get()==0 && System.nanoTime()-a<30000000000L,"preparation fence");
                LockSupport.parkNanos(100000L);
            }
            Wide143.drain();
            prepareNs=System.nanoTime()-a;
        }
    }

    // Reading done with acquire semantics after the fence publishes all completed slots.
    static void finish() {
        check(Writes107.issued==Writes107.done.get(),"incomplete callbacks");
        long lo=now(),stamp=System.currentTimeMillis(),hi=now();
        System.out.println("ANCHOR174 "+lo+","+stamp+","+hi);
        for (int i=0;i<Writes107.issued;i++) {
            check(finished[i]>=returned[i] && returned[i]>=start[i],"bad callback");
            System.out.println("REQ174 "+i+","+turn[i]+","+kind[i]+","+x[i]+","+z[i]+","+
                               start[i]+","+returned[i]+","+finished[i]+","+entered[i]+","+file[i]+","+
                               written[i]+","+exited[i]+","+bytes[i]+","+crc[i]+","+version[i]);
        }
    }
}

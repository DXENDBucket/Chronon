package research.line;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.Level;
import static research.line.Bench49.*;

/** Fixed 4 x 8 rectangle. Use the original snapshot, adding forced chunks before installation. */
public final class Wide143 {
    static final int CX=4,CZ=8,COUNT=CX*CZ,WIDTH=8*CX,DEPTH=8*CZ,PLANE=WIDTH*DEPTH;
    static int visited,issued;
    static final AtomicInteger completed=new AtomicInteger();
    private static ChunkPos awaiting;

    static boolean contains(int x,int z) {
        return x>=0 && x<CX && z>=0 && z<CZ;
    }

    static void extend(ServerLevel w) {
        check(w.getForcedChunks().size()==16,"snapshot forced size");
        for (int z=0;z<CZ;z++) for (int x=0;x<CX;x++) {
            check(w.getForcedChunks().contains(ChunkPos.asLong(x,z))==(z<4),"snapshot rectangle");
            if (z>=4) check(w.setChunkForced(x,z,true),"force extension");
        }
    }

    static void loaded(ServerLevel w) {
        var forced=w.getForcedChunks();
        check(forced.size()==COUNT,"forced size");
        for (int z=0;z<CZ;z++) for (int x=0;x<CX;x++) {
            var p=new BlockPos(x*16,-58,z*16);
            check(forced.contains(ChunkPos.asLong(x,z)) && w.hasChunkAt(p) &&
                  w.shouldTickBlocksAt(p),"inactive chunk "+x+","+z);
        }
    }

    static boolean ticking(Level w,BlockPos p) {
        if (visited>=COUNT || p.getX()!=16*(visited%CX) || p.getZ()!=16*(visited/CX) ||
                p.getY()!=-58 || !w.hasChunkAt(p) || !w.shouldTickBlocksAt(p)) return false;
        visited++;
        return true;
    }

    static int index(BlockPos p) {
        return p.getX()/2+WIDTH*(p.getZ()/2)+PLANE*((p.getY()+58)/5);
    }

    static void geometry(ServerLevel w) {
        int i=0;
        for (int y=-58;y<-58+5*(live/PLANE);y+=5)
            for (int z=0;z<16*CZ;z+=2) for (int x=0;x<16*CX;x+=2) {
                var p=pos[i];
                check(p.getX()==x && p.getZ()==z && p.getY()==y && !w.isOutsideBuildHeight(p.below())
                        && !w.isOutsideBuildHeight(p.above(2)) && index(p)==i && index(p.above())==i,
                        "layout or inverse");
                i++;
            }
        check(i==live,"partial layer");
    }

    static void encoded(ChunkPos p) {
        check(awaiting==null,"missing write");
        awaiting=p;
    }

    // The old counter covers the whole server. Also match the writes of the target rectangle.
    static void observe(ChunkPos p,CompletableFuture<Void> f) {
        if (awaiting==null) return;
        check(p.equals(awaiting),"write position");
        awaiting=null;
        issued++;
        f.whenComplete((v,t)->{ if (t==null) completed.incrementAndGet(); });
    }

    static void drain() {
        check(awaiting==null && issued==completed.get(),"incomplete target writes");
    }
}

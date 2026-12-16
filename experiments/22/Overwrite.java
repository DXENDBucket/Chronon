package research.deadlines;

import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.storage.RegionFileStorage;
import static research.deadlines.Contracts.*;

/** Regression cases independent of the timed six-window benchmark. */
public final class Overwrite {
    static final int N=2048;

    public static void first(RegionFileStorage storage,ChunkPos pos,CompoundTag tag,CompletableFuture<Void> result) {
        // Called inside one mailbox. Keep one cleanup on the internal result.
        // A replaced tag fails identity/byte validation at commit and falls back.
        if (Prep.active.containsKey(new Prep.Key(storage,pos))) {
            Prep.merged.incrementAndGet();
            return;
        }
        Prep.offer(storage,pos,tag,result);
    }

    static void runCases(int mode) throws Exception {
        var dir=Files.createTempDirectory(Path.of("."),"overwrite22-");
        var changed=tag(100);
        var noise=tag(201);
        var random=new byte[64*1024];
        new Random(22).nextBytes(random);
        noise.putByteArray("noise",random);
        try (var w=new Worker(dir)) {
            get(w.store(A,tag(1)));
            get(w.store(B,tag(2)));
            get(w.store(C,tag(3)));
            get(w.store(D,tag(4)));
            get(w.synchronize(true));
            Prep.reset(mode!=0);
            try (var first=new Gate(); var pending=new Gate()) {
                var block=w.scanChunk(A,first);
                first.waitForScan();
                var update=w.store(B,changed);
                var overflow=w.store(C,noise);
                var check=w.scanChunk(A,pending);
                first.close();
                pending.waitForScan();
                changed.putInt("value",101);
                pending.close();
                get(block);
                get(check);
                get(update);
                get(overflow);
            }
            get(w.synchronize(true));
            if (mode!=0) require(Prep.invalid.get()==1 && Prep.rejected.get()==1 && Prep.used.get()==0,
                                  "did not exercise both fallbacks");
            Prep.finish(0,2);
            Prep.reset(mode!=0);
            try (var first=new Gate(); var pending=new Gate()) {
                var block=w.scanChunk(A,first);
                first.waitForScan();
                var results=new ArrayList<CompletableFuture<Void>>();
                for (int i=0;i<N;i++) results.add(w.store(D,tag(1000+i)));
                var check=w.scanChunk(A,pending);
                var sync=w.synchronize(true);
                first.close();
                pending.waitForScan();
                require(results.stream().noneMatch(CompletableFuture::isDone),"early overwrite");
                if (mode==2) require(Prep.offered.get()==1 && Prep.active.size()==1 &&
                    Prep.free.size()==Prep.LIMIT-1 && Prep.merged.get()==N-1,"slot bound");
                pending.close();
                get(block);
                get(check);
                get(sync);
                for (var r:results) get(r);
            }
            if (mode==2) require(Prep.invalid.get()==1 && Prep.used.get()==0,"stale candidate");
        }
        try (var w=new Worker(dir)) {
            require(tag(101).equals(get(w.loadAsync(B)).orElseThrow()),"changed value lost");
            require(noise.equals(get(w.loadAsync(C)).orElseThrow()),"overflow lost");
            require(tag(999+N).equals(get(w.loadAsync(D)).orElseThrow()),"last write lost");
        }
        Prep.finish(1,N);
    }

    public static void run() throws Exception {
        int mode=Integer.getInteger("chronon.mode");
        Prep.init();
        Prep.testing=true;
        if (mode==2) {
            Prep.reset(true);
            Contracts.run();
            Prep.finish(-2,0);
        }
        runCases(mode);
        Prep.pool.close();
        System.out.println("OVERWRITE22 "+mode);
    }
}

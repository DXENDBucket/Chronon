package research.deadlines;

import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import net.minecraft.nbt.CompoundTag;
import static research.deadlines.Contracts.*;

/** Regression cases independent of the timed six-window benchmark. */
public final class Overwrite {
    static final int N=2048;

    static void runCases(int mode) throws Exception {
        var dir=Files.createTempDirectory(Path.of("."),"overwrite23-");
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
            Prep.reset(mode);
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
            Prep.finish(-2-3*mode,2);
            Prep.reset(mode);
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
                if (mode!=0) require(Prep.offered.get()==1 && Prep.active.size()==1 &&
                    Prep.free.size()==Prep.LIMIT-1 && Prep.merged.get()==N-1,"slot bound");
                pending.close();
                get(block);
                get(check);
                get(sync);
                for (var r:results) get(r);
            }
            if (mode!=0) require(Prep.invalid.get()==1 && Prep.used.get()==0,"stale candidate");
        }
        try (var w=new Worker(dir)) {
            require(tag(101).equals(get(w.loadAsync(B)).orElseThrow()),"changed value lost");
            require(noise.equals(get(w.loadAsync(C)).orElseThrow()),"overflow lost");
            require(tag(999+N).equals(get(w.loadAsync(D)).orElseThrow()),"last write lost");
        }
        Prep.finish(-3-3*mode,N);
    }
}

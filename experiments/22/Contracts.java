package research.deadlines;

import java.io.IOException;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import net.minecraft.nbt.*;
import net.minecraft.nbt.visitors.CollectToTag;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.chunk.storage.*;

/** Drive the actual priority mailbox in a fresh region directory outside the world. */
public final class Contracts {
    static final ChunkPos A=new ChunkPos(0,0), B=new ChunkPos(1,0), C=new ChunkPos(2,0);
    static final ChunkPos D=new ChunkPos(3,0), E=new ChunkPos(4,0);

    static final class Worker extends IOWorker {
        Worker(Path dir) { super(new RegionStorageInfo("contracts",Level.OVERWORLD,"chunk"),dir,true); }
    }

    // A scan runs inside the mailbox. Holding it lets the caller enqueue foreground
    // operations before any background write, without sleep or timing assumptions.
    static final class Gate extends CollectToTag implements AutoCloseable {
        final CountDownLatch entered=new CountDownLatch(1), release=new CountDownLatch(1);

        @Override public StreamTagVisitor.ValueResult visitRootEntry(TagType<?> type) {
            entered.countDown();
            try {
                if (!release.await(15,TimeUnit.SECONDS)) throw new IllegalStateException("release timeout");
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(ex);
            }
            return super.visitRootEntry(type);
        }

        void waitForScan() throws InterruptedException {
            require(entered.await(10,TimeUnit.SECONDS),"scan timeout");
        }

        @Override public void close() { release.countDown(); }
    }

    static CompoundTag tag(int value) {
        var nbt=new CompoundTag();
        nbt.putInt("value",value);
        return nbt;
    }

    static <T> T get(CompletableFuture<T> result) throws Exception {
        return result.get(15,TimeUnit.SECONDS);
    }

    static void require(boolean ok,String name) {
        if (!ok) throw new AssertionError("IOWorker contract "+name);
    }

    static void expectIO(CompletableFuture<Void> future) throws Exception {
        try {
            get(future);
            throw new AssertionError("expected failed write");
        } catch (ExecutionException failure) {
            require(failure.getCause() instanceof IOException,"failure cause "+failure.getCause());
        }
    }

    public static void run() throws Exception {
        var folder=Files.createTempDirectory(Path.of("."),"contracts22-");
        var large=tag(10);
        byte[] bytes=new byte[300*1024];
        new Random(22).nextBytes(bytes);
        large.putByteArray("payload",bytes);
        try (var w=new Worker(folder)) {
            get(w.store(A,tag(1)));
            get(w.store(B,tag(2)));
            get(w.synchronize(true));
            try (var first=new Gate(); var pending=new Gate()) {
                var scan=w.scanChunk(A,first);
                first.waitForScan();
                var old=w.loadAsync(A);
                var a=w.store(A,tag(3));
                var intermediate=w.loadAsync(A);
                var erase=w.store(A,null);
                var absent=w.loadAsync(A);
                var latest=w.store(A,tag(4));
                var copy=w.loadAsync(A);
                var b=w.store(B,tag(5));
                var deleted=w.store(B,null);
                var gone=w.loadAsync(B);
                var emptyScan=new CollectToTag();
                var visit=w.scanChunk(B,emptyScan);
                var c=w.store(C,tag(6));
                var duplicate=w.store(C,tag(6));
                var cancel=w.store(D,tag(9));
                var submitted=w.loadAsync(D);
                var barrier=w.synchronize(true);
                var seen=w.scanChunk(A,pending);
                first.close();
                pending.waitForScan();
                get(scan);
                get(visit);
                require(tag(1).equals(first.getResult()) && tag(1).equals(get(old).orElseThrow()),"old read");
                require(tag(3).equals(get(intermediate).orElseThrow()),"pending read");
                require(get(absent).isEmpty() && get(gone).isEmpty() && emptyScan.getResult()==null,"delete");
                var detached=get(copy).orElseThrow();
                require(tag(4).equals(detached),"last value");
                detached.putInt("value",999);
                var writes=List.of(a,erase,latest,b,deleted,c,duplicate);
                require(!barrier.isDone() && writes.stream().noneMatch(CompletableFuture::isDone),"early completion");
                require(tag(9).equals(get(submitted).orElseThrow()) && cancel.cancel(false),"cancel pending");
                pending.close();
                get(seen);
                require(tag(4).equals(pending.getResult()),"pending scan and detached copy");
                get(barrier);
                require(cancel.isCancelled() && tag(9).equals(get(w.loadAsync(D)).orElseThrow()),"cancel observation");
                for (var future:writes) {
                    require(future.isDone(),"flush order");
                    get(future);
                }
            }
            require(tag(4).equals(get(w.loadAsync(A)).orElseThrow()) && get(w.loadAsync(B)).isEmpty(),"flush state");
            // Invalid region path causes a real I/O exception without touching any world file.
            Files.createDirectory(folder.resolve("r.1.0.mca"));
            try (var gate=new Gate()) {
                var scan=w.scanChunk(A,gate);
                gate.waitForScan();
                var bad=w.store(new ChunkPos(32,0),tag(7));
                var barrier=w.synchronize(true);
                gate.close();
                get(scan);
                expectIO(bad);
                expectIO(barrier);
            }
            get(w.store(A,tag(8)));
            get(w.store(E,large));
            var changed=tag(21);
            try (var first=new Gate(); var pending=new Gate()) {
                var scan=w.scanChunk(A,first);
                first.waitForScan();
                var updates=new ArrayList<CompletableFuture<Void>>();
                updates.add(w.store(C,changed));
                for (int i=0;i<55;i++) updates.add(w.store(new ChunkPos(i%30,2+i/30),tag(i)));
                var noise=tag(42);
                noise.putByteArray("payload",Arrays.copyOf(bytes,65536));
                updates.add(w.store(new ChunkPos(5,0),noise));
                var seen=w.scanChunk(A,pending);
                first.close();
                pending.waitForScan();
                changed.putInt("value",6);
                pending.close();
                get(scan);
                get(seen);
                for (var update:updates) get(update);
                for (int i=0;i<55;i++)
                    require(tag(i).equals(get(w.loadAsync(new ChunkPos(i%30,2+i/30))).orElseThrow()),"capacity");
                require(noise.equals(get(w.loadAsync(new ChunkPos(5,0))).orElseThrow()),"noise");
                get(w.store(new ChunkPos(5,0),noise));
                require(noise.equals(get(w.loadAsync(new ChunkPos(5,0))).orElseThrow()),"overflow");
            }
            get(w.synchronize(false));
        }
        try (var w=new Worker(folder)) {
            require(tag(8).equals(get(w.loadAsync(A)).orElseThrow()),"recovery");
            require(get(w.loadAsync(B)).isEmpty(),"persisted deletion");
            require(tag(6).equals(get(w.loadAsync(C)).orElseThrow()),"duplicate");
            require(tag(9).equals(get(w.loadAsync(D)).orElseThrow()),"persisted cancelled handle");
            require(large.equals(get(w.loadAsync(E)).orElseThrow()),"large payload");
        }
        Files.writeString(Path.of("contracts.txt"),
            "pending read, overwrite, delete, scan, copy, duplicate, cancel, flush, write error, flush error, recovery, 300 KiB, reopen OK\n");
    }
}

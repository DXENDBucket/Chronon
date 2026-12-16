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
public final class Guard43 {
    static final ChunkPos A=new ChunkPos(0,0), B=new ChunkPos(1,0), C=new ChunkPos(2,0);
    static final ChunkPos D=new ChunkPos(3,0), E=new ChunkPos(4,0);

    static final class Worker extends IOWorker {
        Worker(Path dir) { super(new RegionStorageInfo("contracts",Level.OVERWORLD,"entities"),dir,true); }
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

    static CompletableFuture<Void> issue(Worker worker,ChunkPos p,int value,Save15.Write request) {
        var tag=tag(value);
        request.tag=tag;
        Cache43.session.note(request,p);
        Save15.tags.put(tag,request);
        return worker.store(p,tag).whenComplete((ok,error)->{
            request.failed=error!=null;
            request.done=Save15.now();
        });
    }
    static void write(Worker worker,ChunkPos pos,int n,int expected) throws Exception {
        var request=new Save15.Write();
        get(issue(worker,pos,n,request));
        require(request.action==expected,"action "+request.action+" expected "+expected);
        require(get(worker.loadAsync(pos)).orElseThrow().equals(tag(n)),"readback");
    }

    static void run() throws Exception {
        for (int arm=1;arm<=2;arm++) {
            var folder=Files.createTempDirectory(Path.of("."),"guard43-");
            var session=new Cache43(folder.resolve("r.0.0.mca"),arm);
            Cache43.session=session;
            try (var worker=new Worker(folder)) {
                write(worker,A,1,1);
                var hit=new Save15.Write();
                get(issue(worker,A,1,hit));
                require(hit.action==2 || arm==2 && hit.action==3,"hit");
                get(worker.store(A,null));
                require(session.entries[0]==null && get(worker.loadAsync(A)).isEmpty(),"clear");
                write(worker,B,1,1);
                get(worker.store(B,null));
                write(worker,A,1,1);
                // Hold the mailbox while an old and a newer update supersede one another.
                try (var first=new Gate(); var last=new Gate()) {
                    var scan=worker.scanChunk(A,first);
                    first.waitForScan();
                    var stale=new Save15.Write();
                    var prior=issue(worker,A,2,stale);
                    var intermediate=worker.loadAsync(A);
                    var latest=new Save15.Write();
                    var next=issue(worker,A,1,latest);
                    var sync=worker.synchronize(true);
                    var pending=worker.scanChunk(A,last);
                    first.close();
                    last.waitForScan();
                    get(scan);
                    require(get(intermediate).orElseThrow().equals(tag(2)),"intermediate");
                    require(!prior.isDone() && !next.isDone() && !sync.isDone(),"early completion");
                    last.close();
                    get(pending);
                    get(sync);
                    get(prior);
                    get(next);
                    require(latest.overlap && stale.enter==0 && latest.action==1,"overlap fallback");
                }
                require(get(worker.loadAsync(A)).orElseThrow().equals(tag(1)),"latest");
                // A writer outside the candidate still goes through RegionFile.write.
                get(worker.store(A,tag(8)));
                require(session.entries[0]==null,"untracked mutation");
                write(worker,A,1,1);
                var external=folder.resolve("c.0.0.mcc");
                Files.createFile(external);
                var clean=new Save15.Write();
                get(issue(worker,A,1,clean));
                require(clean.action>=2 && !Files.exists(external),"cleanup");
                Files.createFile(Files.createDirectory(external).resolve("marker"));
                var bad=new Save15.Write();
                expectIO(issue(worker,A,1,bad));
                require(bad.failed && bad.action>=2 && session.broken && session.entries[0]==null,"failed cleanup");
                Files.delete(external.resolve("marker"));
                Files.delete(external);
                write(worker,A,9,0);
                get(worker.synchronize(true));
            }
            Cache43.session=new Cache43(folder.resolve("r.0.0.mca"),arm);
            try (var worker=new Worker(folder)) {
                require(get(worker.loadAsync(A)).orElseThrow().equals(tag(9)),"restart");
                write(worker,A,9,1);
                get(worker.synchronize(true));
            }
            require(Cache43.session.file==null,"close");
            Cache43.session=null;
            Save15.tags.clear();
        }
        System.out.println("GUARD43_OK 2");
    }
}

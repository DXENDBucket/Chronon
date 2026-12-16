import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import net.minecraft.nbt.*;
import net.minecraft.nbt.visitors.CollectToTag;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.storage.*;

/** Controlled mailbox observations, separate from timing. Same scan gates as Contracts (22). */
final class Mailbox38 extends IOWorker {
    static final ChunkPos FENCE=new ChunkPos(0,0);
    Mailbox38(Path folder) { super(new RegionStorageInfo("probe",null,"chunk"),folder,true); }

    static class Gate extends CollectToTag implements AutoCloseable {
        final CountDownLatch ready=new CountDownLatch(1),go=new CountDownLatch(1);
        public StreamTagVisitor.ValueResult visitRootEntry(TagType<?> type) {
            ready.countDown();
            try {
                if (!go.await(20,TimeUnit.SECONDS)) throw new AssertionError("gate timeout");
            } catch (InterruptedException e) { throw new AssertionError(e); }
            return super.visitRootEntry(type);
        }
        void waitHere() throws Exception {
            if (!ready.await(20,TimeUnit.SECONDS)) throw new AssertionError("scan timeout");
        }
        public void close() { go.countDown(); }
    }

    static ChunkPos pos(int key) { return new ChunkPos(key%32,1+key/32); }

    static CompoundTag tag(int value) {
        var tag=new CompoundTag();
        tag.putInt("version",value);
        return tag;
    }

    static <T> T get(CompletableFuture<T> f) throws Exception { return f.get(30,TimeUnit.SECONDS); }

    static void run(Path root,int distinct,int every,StringBuilder rows) throws Exception {
        var folder=Files.createTempDirectory(root,"mailbox");
        var field=IOWorker.class.getDeclaredField("pendingWrites");
        field.setAccessible(true);
        var latest=new HashMap<ChunkPos,Integer>();
        try (var w=new Mailbox38(folder)) {
            get(w.store(FENCE,tag(0)));
            for (int start=0;start<12;start+=every) {
                try (var before=new Gate(); var after=new Gate()) {
                    var block=w.scanChunk(FENCE,before);
                    before.waitHere();
                    var writes=new ArrayList<CompletableFuture<Void>>();
                    var keys=new HashSet<ChunkPos>();
                    for (int i=start*40;i<(start+every)*40;i++) {
                        var key=pos(i%distinct);
                        keys.add(key);
                        latest.put(key,i);
                        writes.add(w.store(key,tag(i)));
                    }
                    var sample=w.scanChunk(FENCE,after);
                    before.close();
                    after.waitHere();
                    var pending=(Map<?,?>)field.get(w);
                    int count=pending.size();
                    if (!pending.keySet().equals(keys) || writes.stream().anyMatch(CompletableFuture::isDone))
                        throw new AssertionError("unexpected pending set");
                    after.close();
                    get(block);
                    get(sample);
                    for (var f:writes) get(f);
                    get(w.synchronize(true));
                    for (var key:keys)
                        if (!get(w.loadAsync(key)).orElseThrow().equals(tag(latest.get(key))))
                            throw new AssertionError("stale read");
                    rows.append(distinct+","+every+","+start+","+writes.size()+","+count+","+keys.size()+"\n");
                }
            }
        }
        try (var w=new Mailbox38(folder)) {
            for (var key:latest.keySet())
                if (!get(w.loadAsync(key)).orElseThrow().equals(tag(latest.get(key))))
                    throw new AssertionError("reopen");
        }
    }

    public static void main(String[] args) throws Exception {
        var rows=new StringBuilder("distinct,every,start,submitted,pending,checked\n");
        for (int distinct:new int[]{480,360,240,120,80,40})
            for (int every:new int[]{1,6,12}) run(Path.of(args[0]),distinct,every,rows);
        Files.writeString(Path.of(args[1]),rows,StandardOpenOption.CREATE_NEW);
        net.minecraft.Util.shutdownExecutors();
        System.out.println("MAILBOX_OK 18");
    }
}

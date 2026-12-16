package research.deadlines;

import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.atomic.AtomicInteger;
import com.mojang.serialization.Codec;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.level.Level;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.attachment.AttachmentType;
import net.neoforged.neoforge.common.IOUtilities;
import net.neoforged.neoforge.registries.*;
import static research.deadlines.Save15.*;

@Mod("chronon_deadline_lab")
public final class Levels46 {
    static final AttachmentType<AtomicInteger> TYPE=AttachmentType.builder(()->new AtomicInteger())
            .serialize(Codec.INT.xmap(AtomicInteger::new,AtomicInteger::get)).build();

    public Levels46(IEventBus bus) { bus.addListener(this::register); }

    private void register(RegisterEvent event) {
        event.register(NeoForgeRegistries.Keys.ATTACHMENT_TYPES,
                ResourceLocation.fromNamespaceAndPath("chronon_deadline_lab","count"),()->TYPE);
    }

    static final class Sample {
        int id,tick,dim,value;
        long submitted,started,copied,compared,bytes;
        volatile long returned;
        boolean pending,same;
        Sample prior;
        byte[] data;
    }
    static AtomicInteger counter;
    static final List<Sample> samples=new ArrayList<>();
    static final Sample[] previous=new Sample[3];
    static final ThreadLocal<Sample> worker=new ThreadLocal<>();
    static int saving;

    static void prepare(MinecraftServer server,int tick) {
        if (counter==null) {
            check(!server.overworld().hasData(TYPE) && !server.getLevel(Level.NETHER).hasData(TYPE)
                    && !server.getLevel(Level.END).hasData(TYPE),"seed attachment");
            counter=server.overworld().getData(TYPE);
            server.getLevel(Level.NETHER).getData(TYPE).set(17);
        }
        check(server.overworld().getData(TYPE)==counter,"replaced object");
        int row=tick<FIRST?0:(tick-FIRST)%25;
        // Change in place every three requests. At row 12 the original value is restored.
        counter.set(11+(row/3)%2);
        saving=tick;
    }

    static void verify(MinecraftServer server) {
        check(server.overworld().hasData(TYPE) && server.overworld().getData(TYPE).get()==11 &&
              server.getLevel(Level.NETHER).hasData(TYPE) && server.getLevel(Level.NETHER).getData(TYPE).get()==17 &&
              !server.getLevel(Level.END).hasData(TYPE),"attachment restart");
        System.out.println("LEVEL46_RELOADED");
    }

    public static void enqueue(File file,Runnable job) {
        if (saving==0 || !file.getName().equals("neoforge_data_attachments.dat")) {
            IOUtilities.withIOWorker(job);
            return;
        }
        int d=switch(file.toPath().getParent().getParent().getFileName().toString()) {
            case "world" -> 0;
            case "DIM-1" -> 1;
            case "DIM1" -> 2;
            default -> throw new AssertionError("dimension");
        };
        Sample s=new Sample();
        s.id=samples.size();
        s.tick=saving;
        s.dim=d;
        s.value=d==0?counter.get():d==1?17:-1;
        s.prior=previous[d];
        previous[d]=s;
        samples.add(s);
        s.submitted=now();
        s.pending=s.prior!=null && s.prior.returned==0;
        IOUtilities.withIOWorker(()->{
            s.started=now();
            worker.set(s);
            try { job.run(); }
            finally { worker.remove(); }
        });
    }

    static final class Mirror extends OutputStream {
        final OutputStream sink;
        final ByteArrayOutputStream copy=new ByteArrayOutputStream(128);
        Mirror(OutputStream sink) { this.sink=sink; }
        public void write(int c) throws IOException { sink.write(c); copy.write(c); }
        public void write(byte[] src,int p,int n) throws IOException { sink.write(src,p,n); copy.write(src,p,n); }
        public void flush() throws IOException { sink.flush(); }
        public void close() throws IOException { sink.close(); }
    }

    public static void observe(IOUtilities.WriteCallback callback,OutputStream sink) throws IOException {
        Sample s=worker.get();
        if (s==null) {
            callback.write(sink);
            return;
        }
        check(s.data==null,"multiple writes");
        var mirror=new Mirror(sink);
        callback.write(mirror);
        Sample p=s.prior;
        check(p==null || p.returned>0,"prior not confirmed");
        long allocated=bean.getCurrentThreadAllocatedBytes();
        long a=now();
        s.data=mirror.copy.toByteArray();
        long b=now();
        s.same=p!=null && Arrays.equals(s.data,p.data);
        long c=now();
        s.bytes=bean.getCurrentThreadAllocatedBytes()-allocated;
        s.copied=b-a;
        s.compared=c-b;
    }

    public static void returned() {
        Sample s=worker.get();
        if (s==null) return;
        check(s.returned==0 && s.data!=null,"bad commit");
        s.returned=now();
    }

    static void finish() throws IOException {
        saving=0;
        if (!Boolean.getBoolean("chronon.capture")) return;
        check(samples.size()==726,"submission count");
        for (Sample s:samples) check(s.returned>0,"unconfirmed at checkpoint");
        var text=new StringBuilder("id,tick,dim,value,prev,pending,submitted,started,returned,copy_ns,compare_ns,alloc_B,same,size,encoded\n");
        for (Sample s:samples) {
            row(text,s.id,s.tick,s.dim,s.value,s.prior==null?-1:s.prior.id,s.pending?1:0,s.submitted,
                s.started,s.returned,s.copied,s.compared,s.bytes,s.same?1:0,s.data.length);
            text.setCharAt(text.length()-1,',');
            text.append(Base64.getEncoder().encodeToString(s.data)).append('\n');
        }
        Files.writeString(Path.of("attachments.csv"),text);
        System.out.println("LEVEL46_OK "+samples.size());
    }
}

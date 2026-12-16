package research.deadlines;

import java.io.IOException;
import java.nio.file.*;
import jdk.jfr.*;
import jdk.jfr.consumer.*;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.level.chunk.LevelChunk;

/** Separate diagnostic. No edits, no queue hooks. Keep raw JFR inside the disposable server. */
public final class Save15 {
    @Name("chronon.Barrier")
    @StackTrace(false)
    public static final class Barrier extends Event {
        public int tick, dirty;
    }
    static Recording rec;
    static final LevelChunk[] chunks=new LevelChunk[Barrels.N];

    public static void head(MinecraftServer server) {
        int t=server.getTickCount()+1;
        var level=server.overworld();
        if (t==1) {
            Barrels.load(level,false);
            Barrels.verify(level,0);
            for (int i=0;i<chunks.length;i++) {
                var p=Barrels.position(i);
                chunks[i]=level.getChunk(p.x,p.z);
            }
            rec=new Recording();
            rec.enable(Barrier.class).withoutStackTrace().withoutThreshold();
            for (var name:new String[]{"FileWrite","FileForce","GCPhasePause","DataLoss"})
                rec.enable("jdk."+name).withoutStackTrace().withoutThreshold();
            rec.start();
        }
        if (t==40 || t>=80 && t<104) {
            var e=new Barrier();
            e.tick=t;
            for (var c:chunks) if (c.isUnsaved()) e.dirty++;
            e.begin();
            if (!server.saveEverything(true,true,true)) throw new AssertionError("flush");
            e.commit();
        }
    }

    public static void tail(MinecraftServer server) throws IOException {
        if (server.getTickCount()!=103) return;
        Barrels.verify(server.overworld(),0);
        var path=Path.of("quiet.jfr");
        rec.stop();
        rec.dump(path);
        rec.close();
        try (var file=new RecordingFile(path);var out=Files.newBufferedWriter(Path.of("quiet.csv"))) {
            out.write("event,start,duration,target,tick,dirty\n");
            while (file.hasMoreEvents()) {
                var e=file.readEvent();
                var name=e.getEventType().getName();
                String target="-";
                int tick=0,dirty=0;
                switch (name) {
                    case "chronon.Barrier" -> {
                        tick=e.getInt("tick");
                        dirty=e.getInt("dirty");
                    }
                    case "jdk.FileForce", "jdk.FileWrite" -> {
                        String p=e.getString("path");
                        if (p==null) continue;
                        var base=Path.of(p).getFileName().toString();
                        if (base.equals("r.6.6.mca")) target="fixture";
                        else if (base.endsWith(".mca")) target="region";
                        else if (base.matches("level[0-9]+\\.dat")) target="level";
                        else continue;
                    }
                    case "jdk.GCPhasePause" -> {}
                    case "jdk.DataLoss" -> throw new AssertionError("JFR loss");
                    default -> { continue; }
                }
                var time=e.getStartTime();
                long ns=time.getEpochSecond()*1_000_000_000L+time.getNano();
                out.write(name+","+ns+","+e.getDuration().toNanos()+","+target+","+tick+","+dirty+"\n");
            }
        }
        System.out.println("QUIET_40 512");
        server.halt(false);
    }
}

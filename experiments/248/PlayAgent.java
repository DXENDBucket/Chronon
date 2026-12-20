package chronon.live;

import java.io.*;
import java.lang.instrument.Instrumentation;
import java.nio.file.*;
import static java.nio.file.StandardOpenOption.CREATE_NEW;

/** Loaded on a disposable server only. Reuse the exact #246 hooks, sample once at normal exit. */
public final class PlayAgent {
    public static void premain(String arg, Instrumentation vm) {
        Path target=Path.of(arg);
        System.setProperty("handoff246","true");
        System.setProperty("probe246","true");
        Handoff.setup(vm);
        Runtime.getRuntime().addShutdownHook(new Thread(()->{
            var s=new StringBuilder();
            s.append(Handoff.on).append(',').append(Handoff.audit).append(',').append(Handoff.disabled)
             .append(',').append(Handoff.sites.get()).append(',').append(Handoff.count);
            for(long v:Handoff.stats)s.append(',').append(v);
            try{Files.writeString(target,s.append('\n'),CREATE_NEW);}
            catch(IOException e){throw new UncheckedIOException(e);}
        }));
    }
}

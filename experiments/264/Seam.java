package chronon.live;

import java.io.File;
import java.lang.instrument.Instrumentation;

final class Visit {
    static final long zero=System.nanoTime();
    static volatile int tick; // wall-time diagnostic, no experiment tick window
}

public final class Seam {
    public static void premain(String kind,Instrumentation vm){
        Scans.premain(vm);
        Blank.install(vm,kind,new File("proof.csv"));
    }
}

package chronon.live;

import java.lang.instrument.Instrumentation;
import java.net.URLClassLoader;
import java.nio.file.Path;

public final class TrialAgent {
    public static void premain(String args,Instrumentation vm) {
        vm.addTransformer(new Bridge());
    }
    public static void main(String[] args) throws Exception {
        // Keep the test's unnamed package in its own loader. The signed host stays in the parent.
        var root=Path.of(".").toUri().toURL();
        try(var test=new URLClassLoader(new java.net.URL[]{root})){
            test.loadClass("Replay").getMethod("main",String[].class).invoke(null,(Object)args);
        }
    }
}

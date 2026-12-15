package research.deadlines;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

/** One server tick drives one group. All controllers consume the same unsorted writes. */
final class DeadlineRun {
    static final int N=100_000, SPARSE=100, DENSE=10_000;
    static final int PRE=128, RUN=512, TAIL=70, LENGTH=PRE+RUN+TAIL;
    static final Switching.Policy[] PATHS={Switching.Policy.SCAN,Switching.Policy.EAGER,Switching.Policy.MIRROR};
    static final Switching.Frame[] FRAMES=Switching.inputs(N,DENSE);
    static final Switching.Frame EMPTY=new Switching.Frame(0,0);
    static final int[] changes=new int[DENSE+20];
    final Switching[] worlds=new Switching[PATHS.length];
    final String[] words;
    Switching w;
    int scene, count, path, step;
    int[] commands;
    boolean dense;

    DeadlineRun(boolean trace) throws IOException {
        words=Files.readAllLines(Path.of("words.txt")).toArray(String[]::new);
        for (int i=0;i<worlds.length;i++) worlds[i]=new Switching(PATHS[i],N,trace);
    }

    void begin(int scene,int count,int path) {
        this.scene=scene;
        this.count=count;
        this.path=path;
        w=worlds[path];
        if (w.clock!=null && w.clock.pendingCount()!=0) throw new AssertionError("unfinished group");
        Arrays.fill(w.value,0);
        w.event=false;
        // Reuse the same command objects for all ticks. Dense-only commands are outside
        // the 20-command prelude. For a sparse tick the first 100 must also be touches.
        commands=new int[DENSE];
        for (int i=0;i<DENSE;i++) commands[i]=(7919*i+1237)%DENSE<count ? 8 : 0;
        step=0;
    }

    Switching.Frame prepare() {
        int t=step-PRE;
        dense=t>=0 && t<RUN && words[scene].charAt(t)=='D';
        if (t>=RUN) return EMPTY;
        Switching.Frame f=FRAMES[step%128];
        if (dense) System.arraycopy(commands,0,f.commands,20,DENSE);
        else if (t>=0) Arrays.fill(f.commands,20,20+SPARSE,0);
        return f;
    }

    int writes() {
        return step<PRE ? 20 : step>=PRE+RUN ? 0 : 20+(dense?DENSE:SPARSE);
    }

    void apply(Switching.Frame f) {
        int k=writes();
        boolean sparse=step<PRE ? false : k==0 ? w.event : k<=270;
        if (w.policy!=Switching.Policy.MIRROR || sparse) {
            w.step(f,k,sparse);
            return;
        }
        // Same scan as Switching.step. Detect all deadline-changing commands during
        // the write pass instead of getting an already partitioned batch for free.
        w.calls=w.completed=w.cancelled=w.maintenance=0;
        w.hash=1;
        w.migration=0;
        w.event=false;
        int size=0;
        for (int j=0;j<k;j++) {
            int id=f.ids[j], cmd=f.commands[j];
            w.input[id]=cmd+1;
            if (cmd!=0) changes[size++]=id;
        }
        for (int id=0;id<N;id++) if (w.input[id]!=0 || w.due[id]==w.tick) w.execute(id);
        w.batch.changed(changes,0,size);
        w.maintenance=w.clock.step();
        w.tick++;
    }

    void close() {
        for (Switching world:worlds) if (world.clock!=null) world.clock.close();
    }
}

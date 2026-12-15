import java.util.Arrays;
import java.util.Random;
import static dev.chronon.api.schedule.TickScheduler.SLEEP;

/** Independent specification using explicit per-tick writes and absolute deadlines. */
public final class Check {
    static void queue(Switching w, int pending, long next) {
        if (w.clock==null) return;
        if (!w.event && w.policy!=Switching.Policy.MIRROR) {
            pending=0;
            next=SLEEP;
        }
        if (w.clock.now()!=w.tick || w.clock.registeredCount()!=w.due.length
                || w.clock.pendingCount()!=pending || w.clock.nextDeadline()!=next)
            throw new AssertionError("queue "+w.policy+" "+w.tick);
    }

    public static void main(String[] args) {
        int n=257, ticks=10000;
        Random random=new Random(20261217);
        Switching[] paths=Arrays.stream(Switching.Policy.values()).map(p -> new Switching(p,n,true))
                .toArray(Switching[]::new);
        long[] due=new long[n];
        Arrays.fill(due,SLEEP);
        int[] value=new int[n], cmd=new int[n], expected=new int[n];
        int total=0, ties=0, cancels=0, replaces=0;
        for (int t=0;t<ticks;t++) {
            boolean sparse=t%35<10 || (t%35>=20 && random.nextBoolean());
            int count=sparse ? random.nextInt(8) : 100+random.nextInt(100);
            var f=new Switching.Frame(count,count);
            Arrays.fill(cmd,-1);
            for (int j=0;j<count;j++) {
                int id=random.nextInt(n);
                int c=switch (random.nextInt(5)) {
                    case 0 -> Switching.CANCEL;
                    case 1 -> 0;
                    case 2 -> 1;
                    case 3 -> 8;
                    default -> 70;
                };
                f.ids[j]=id;
                f.commands[j]=cmd[id]=c; // last write at this observation boundary
            }
            int size=0, finished=0, cancelled=0, pending=0;
            long next=SLEEP;
            for (int i=0;i<n;i++) {
                boolean expires=due[i]==t;
                if (cmd[i]!=-1 || expires) expected[size++]=i;
                if (cmd[i]==Switching.CANCEL) {
                    if (expires) ties++;
                    if (due[i]!=SLEEP) cancelled++;
                    due[i]=SLEEP;
                } else {
                    if (expires) {
                        due[i]=SLEEP;
                        value[i]+=256;
                        finished++;
                    }
                    if (cmd[i]>=0) value[i]++;
                    if (cmd[i]>0) {
                        if (due[i]!=SLEEP) replaces++;
                        due[i]=(long)t+cmd[i];
                    }
                }
                if (due[i]!=SLEEP) pending++;
                next=Math.min(next,due[i]);
            }
            total+=size;
            cancels+=cancelled;
            for (Switching w:paths) {
                w.step(f,count,sparse);
                if (w.calls!=size || w.completed!=finished || w.cancelled!=cancelled ||
                        !Arrays.equals(w.trace,0,size,expected,0,size) ||
                        !Arrays.equals(w.due,due) || !Arrays.equals(w.value,value))
                    throw new AssertionError(w.policy+" t="+t);
                queue(w,pending,next);
            }
        }
        if (ties==0 || replaces==0) throw new AssertionError("coverage");
        System.out.println("ticks="+ticks+" paths="+paths.length+" orderedCallsPerPath="+total
                +" cancellations="+cancels+" dueNowCancellations="+ties+" replacements="+replaces);
    }
}

package research.deadlines;

import java.io.PrintWriter;
import java.util.Arrays;
import static dev.chronon.api.schedule.TickScheduler.SLEEP;

/** Independent command semantics. No timer index and no hard-coded queue-size assumption. */
public final class Oracle {
    public static void main(String[] args) throws Exception {
        DeadlineRun[] paths={new DeadlineRun(true),new DeadlineRun(true),new DeadlineRun(true)};
        int n=DeadlineRun.N;
        int[] value=new int[n], trace=new int[n], input=new int[n];
        long[] due=new long[n];
        var out=new PrintWriter(System.out);
        out.println("scene,count,step,writes,renewals,starts,done,cancelled,calls,pending,next,hash,state");
        for (int scene=0;scene<paths[0].words.length;scene++) for (String a:args) {
            int count=Integer.parseInt(a);
            Arrays.fill(value,0);
            Arrays.fill(due,SLEEP);
            // Align expected absolute times with reused worlds, not with server time.
            long start=paths[0].worlds[0].tick;
            for (int i=0;i<3;i++) paths[i].begin(scene,count,i);
            for (int step=0;step<DeadlineRun.LENGTH;step++) {
                long now=start+step;
                var frame=paths[0].prepare();
                int writes=paths[0].writes();
                Arrays.fill(input,-1);
                int extra=0;
                for (int j=0;j<writes;j++) {
                    int id=frame.ids[j];
                    if (input[id]!=-1) throw new AssertionError("duplicate");
                    input[id]=frame.commands[j];
                    if (j>=20 && input[id]>0) extra++;
                }
                if (extra!=(paths[0].dense ? count : 0)) throw new AssertionError("input");
                int pending=0,calls=0,renewals=0,starts=0,done=0,cancelled=0;
                long next=SLEEP,hash=1;
                for (int i=0;i<n;i++) {
                    int cmd=input[i];
                    if (cmd!=-1 || due[i]==now) {
                        trace[calls++]=i;
                        hash=31*hash+i;
                    }
                    if (cmd==Switching.CANCEL) {
                        if (due[i]!=SLEEP) cancelled++;
                        due[i]=SLEEP;
                    } else {
                        if (due[i]==now) {
                            value[i]+=256;
                            done++;
                            due[i]=SLEEP;
                        }
                        if (cmd>=0) value[i]++;
                        if (cmd>0) {
                            if (due[i]==SLEEP) starts++;
                            else renewals++;
                            due[i]=now+cmd;
                        }
                    }
                    if (due[i]!=SLEEP) {
                        pending++;
                        next=Math.min(next,due[i]);
                    }
                }
                for (DeadlineRun p:paths) {
                    p.apply(p.prepare());
                    Switching w=p.w;
                    if (w.tick!=now+1 || w.completed!=done || w.cancelled!=cancelled || w.calls!=calls ||
                            w.hash!=hash || !Arrays.equals(trace,0,calls,w.trace,0,calls) ||
                            !Arrays.equals(due,w.due) || !Arrays.equals(value,w.value))
                        throw new AssertionError("state or order "+scene+" "+count+" "+step+" "+w.policy);
                    Check.queue(w,pending,next);
                    p.step++;
                }
                boolean end=step==DeadlineRun.LENGTH-1;
                if (end && pending!=0) throw new AssertionError("drain");
                out.println(scene+","+count+","+step+","+writes+","+renewals+","+starts+","+done+","
                        +cancelled+","+calls+","+pending+","+(next==SLEEP?-1:next-now-1)+","+hash+","
                        +(end ? Arrays.hashCode(value) : 0));
            }
        }
        out.flush();
        if (out.checkError()) throw new AssertionError("oracle output");
        for (var p:paths) p.close();
    }
}

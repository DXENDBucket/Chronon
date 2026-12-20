package chronon.live;

import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import java.util.Arrays;
import static chronon.live.Engine.*;
import static com.mojang.brigadier.arguments.IntegerArgumentType.getInteger;

/** Derived, read-only observations. Invalidate port samples on layout and route changes.
 * No command calls a provider, mutates stock, scans copper or loads a chunk. */
final class Insight {
    static final class Motor {
        private final long[] at=new long[Layout.MAX];
        private final String[] reason=new String[Layout.MAX];
        Motor() { Arrays.fill(at,-1); }

        void set(long time,int i,String value) {
            at[i]=time;
            reason[i]=value;
        }
        String stage(long time,int i) {
            return at[i]==time?reason[i]:"IDLE";
        }
        // Called after the last draw and before port transfers, using actual outcomes.
        void result(long time,int i,int finished,int mill,int kiln,int kind,int held,int mode) {
            set(time,i,finished>0 || mill>=0 || kiln>=0?"WORK":
                held!=0 || kind!=0?"ENERGY":mode==3?"PAUSE":"FILTER");
        }
    }

    private final Engine engine;
    final Activity activity;
    private final Motor motor=new Motor();
    private final long[] joined=new long[Layout.MAX],wave=new long[Layout.MAX];
    private final int[] input=new int[Layout.MAX],output=new int[Layout.MAX];
    private final String[] state=new String[Layout.MAX],stage=new String[Layout.MAX];
    private final Layout.Dock[] binding=new Layout.Dock[Layout.MAX];
    private final Depot.Rule[] rules=new Depot.Rule[Layout.MAX];
    private long revision;

    Insight(Engine e) {
        engine=e;
        activity=new Activity(e.game.dimension());
        e.b.motor=motor;
        for(int i=0;i<binding.length;i++) if(e.layout.dock(i)!=null) attach(i,e.layout.dock(i));
        activity.start();
    }
    void attach(int p,Layout.Dock dock) {
        activity.watch(dock);
        joined[p]=activity.joined();
    }
    void detach(int p,Layout.Dock dock) {
        activity.drop(dock);
        binding[p]=null;
        rules[p]=null;
    }
    void record(long time,int p,String verdict,int in,int out) {
        var d=engine.layout.dock(p);
        binding[p]=d;
        rules[p]=engine.depot.rule(p);
        wave[p]=time;
        input[p]=in;
        output[p]=out;
        state[p]=verdict;
        stage[p]=motor.stage(time,d.line());
    }

    private int inspect(Object source,int p,int request) {
        long start=System.nanoTime();
        var d=engine.layout.dock(p);
        boolean bound=d!=null;
        boolean reported=bound && d==binding[p] && engine.depot.rule(p)==rules[p];
        int flags=bound?activity.flags(d,joined[p]):0;
        boolean loaded=bound && engine.game.centerLoaded(engine.ports[p]);
        String message="inspect="+p+" req="+request+" rev="+(++revision)+" tick="+engine.game.time()+
            " wave="+(reported?wave[p]:-1)+" line="+(bound?d.line():-1)+
            " state="+(reported?state[p]:bound?"PENDING":"UNBOUND")+
            " in="+(reported?input[p]:-2)+" out="+(reported?output[p]:-2)+
            " chunk="+(bound?d.x()>>4:0)+","+(bound?d.z()>>4:0)+
            " seen="+(bound?activity.seen(joined[p]):-1)+" loaded="+(loaded?1:0)+
            " sim="+(flags&1)+" spawn="+((flags>>1)&1)+" sync="+((flags>>2)&1)+
            " stage="+(reported?stage[p]:"PENDING");
        return engine.answer(source,message+" ns="+(System.nanoTime()-start));
    }
    void commands(LiteralArgumentBuilder<Object> root) {
        root.then(literal("inspect").then(index().then(number("request",1,Integer.MAX_VALUE).executes(c->
            inspect(c.getSource(),getInteger(c,"index"),getInteger(c,"request"))))));
    }
}

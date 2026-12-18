package chronon.live;

import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.arguments.IntegerArgumentType;
import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.builder.RequiredArgumentBuilder;
import java.util.Locale;
import static com.mojang.brigadier.arguments.IntegerArgumentType.getInteger;

/** Per-server synchronous plan. The controller never advances the game clock. */
final class Engine {
    private final Registry.Rules plan;
    private final Adapter game;
    private final boolean scan=Boolean.getBoolean("chronon.scan");
    private final int disturbances=Integer.getInteger("chronon.qa.holds",0);
    private final boolean trace=Boolean.getBoolean("chronon.trace");
    private CommandDispatcher<Object> dispatcher;
    private Batch batch;
    private long last=-1,physical,cancelled,retired;
    private int levels=-1;
    long advanceNs,storageNs,delta,worldNs,driverNs,hostNs;
    int outlet,phase;
    int held=-1;

    Engine(Object server,Registry.Rules rules) throws ReflectiveOperationException {
        game=new Adapter(server);
        plan=rules;
        retired=game.retired();
        batch=game.saved(scan);
        bind();
        System.out.println("LIVE ready "+status());
    }

    private static LiteralArgumentBuilder<Object> literal(String s) {
        return LiteralArgumentBuilder.literal(s);
    }
    private static RequiredArgumentBuilder<Object,Integer> number(String s,int min,int max) {
        return RequiredArgumentBuilder.argument(s,IntegerArgumentType.integer(min,max));
    }
    private int answer(Object source,String s) {
        System.out.println("LIVE reply "+s);
        game.reply(source,"[Chronon] "+s);
        return 1;
    }
    private String status() {
        String system=String.format(Locale.ROOT,"physical=%d veto=%d players=%d mspt=%.3f",
                                    physical,cancelled,game.players(),Agent.meanMs());
        return batch==null?system+" idle":system+" mode="+batch.mode()+" lines="+batch.n+
            " stacks="+batch.stacks+" time="+batch.time()+" selected="+batch.selected()+
            " changed="+batch.changed()+" made="+batch.made()+" sent="+batch.sent()+" ready="+batch.available()+
            " retired="+retired+" complete="+batch.complete();
    }
    private void publish() { game.save(batch.image(),retired); }
    private int show(Object source,int id) {
        if (batch==null || id>=batch.n) return answer(source,"No such native line");
        return answer(source,"line="+id+" age="+batch.age(id)+" "+batch.balance(id));
    }
    private int begin(Object source,int lines,int stacks,boolean retire,int spacing) {
        if (batch!=null) {
            if (!batch.complete()) return answer(source,"Active batch retained");
            if (batch.sent()!=batch.made() && !retire)
                return answer(source,"Unclaimed stock retained. Console only: chronon retire <lines> <stacks>");
            retired=Math.addExact(retired,batch.made()-batch.sent());
        }
        var mask=new java.util.BitSet();
        if (spacing!=0) for(int i=0;i<lines/10;i++) mask.set(i*spacing);
        batch=new Batch(lines,stacks,scan,mask);
        publish();
        return answer(source,status());
    }
    private void bind() {
        var current=game.dispatcher();
        if (current==dispatcher) return;
        dispatcher=current;
        if (current.getRoot().getChild("chronon")!=null) throw new IllegalStateException("command conflict");
        var cmd=literal("chronon").executes(ctx->answer(ctx.getSource(),status()));
        cmd.then(literal("demo").executes(ctx->begin(ctx.getSource(),1000000,2,false,0)));
        for (String name:new String[]{"cluster","scatter"})
            cmd.then(literal(name).executes(ctx->begin(ctx.getSource(),1000000,2,false,name.equals("cluster")?1:10)));
        cmd.then(literal("line").then(number("id",0,Batch.LIMIT-1).executes(
                ctx->show(ctx.getSource(),getInteger(ctx,"id")))));
        cmd.then(literal("watch").then(number("id",0,Batch.LIMIT-1).executes(ctx->{
            int id=getInteger(ctx,"id");
            if (batch!=null && id<batch.n) {
                batch.select(id);
                publish();
            }
            return show(ctx.getSource(),id);
        })));
        for (String op:new String[]{"start","retire"}) cmd.then(literal(op).requires(game::admin).then(number("lines",1,Batch.LIMIT).then(
                number("stacks",1,24).executes(ctx->{
            return begin(ctx.getSource(),getInteger(ctx,"lines"),getInteger(ctx,"stacks"),op.equals("retire"),0);
        }))));
        current.register(cmd);
    }

    void tick() {
        game.check();
        bind();
        advanceNs=storageNs=delta=driverNs=worldNs=0;
        phase=outlet=0;
        held=-1;
        long now=game.time();
        if (now==last) return;
        if (last>=0 && now!=last+1) throw new IllegalStateException("simulation jump "+last+" "+now);
        last=now;
        long started=System.nanoTime();
        boolean stop=false;
        for (int i=0;i<plan.cells().length;i++) {
            var c=plan.cells()[i];
            boolean veto=plan.gate().veto(i,game.hold(c));
            if (i==0) stop=veto;
            if (c.clock().due(now)) {
                int change=game.press(c,i,now,veto,plan.observer());
                if (change>0) physical++;
                else if (change<0) cancelled++;
            }
        }
        var port=plan.outlet();
        int signal=trace?game.signal(port):0;
        if (trace && signal!=levels) {
            System.out.println("LIVE signal="+now+","+signal);
            levels=signal;
        }
        long a=System.nanoTime();
        worldNs=a-started;
        if (batch==null) return;
        boolean running=!batch.complete();
        if (running) {
            phase=1;
            if (batch.time()<disturbances) {
                if (!Agent.capture || disturbances>batch.n) throw new IllegalStateException("invalid QA setup");
                batch.select((int)batch.time());
                stop=true;
                driverNs=System.nanoTime()-a;
                a+=driverNs;
            }
            held=stop?batch.selected():-1;
            delta=batch.advance(stop);
            advanceNs=System.nanoTime()-a;
            a+=advanceNs;
        }
        if (port.clock().due(now) && batch.available()>0) {
            int before=batch.sent();
            outlet=game.offer(port,batch,plan.gate().veto(2,game.hold(port)));
            plan.observer().after(2,now,before,batch.sent(),outlet<0);
            if (trace) System.out.println("LIVE port="+now+","+batch.selected()+","+outlet+","+
                batch.made()+","+batch.sent()+","+batch.available());
        }
        long b=System.nanoTime();
        worldNs+=b-a;
        if (running || outlet==1) {
            publish();
            storageNs=System.nanoTime()-b;
        }
        if (running && batch.complete()) System.out.println("LIVE complete "+status());
    }
    void sample(long start,long cpu,long allocated) {
        Agent.record(game.queued(),this,batch,start,cpu,allocated);
    }
}

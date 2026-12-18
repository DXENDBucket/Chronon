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
    private final boolean scalar=Boolean.getBoolean("chronon.scalar");
    private final boolean trace=Boolean.getBoolean("chronon.trace");
    private CommandDispatcher<Object> dispatcher;
    private Fleet fleet;
    private long last=-1,physical,cancelled,archived;
    private int levels=-1;
    long advanceNs,storageNs,delta;
    int held=-1;

    Engine(Object server,Registry.Rules rules) throws ReflectiveOperationException {
        game=new Adapter(server);
        plan=rules;
        archived=game.archived();
        int[] saved=game.saved();
        if (saved!=null) fleet=Fleet.restore(saved,scalar);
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
        return fleet==null?system+" idle":system+" mode="+fleet.mode()+" lines="+fleet.n+
            " stacks="+fleet.stacks+" phase="+fleet.common()+"/"+fleet.end+" selected="+fleet.selected()+
            " exceptions="+fleet.exceptions()+" produced="+fleet.products()+" archived="+archived+" complete="+fleet.complete();
    }
    private int show(Object source,int id) {
        if (fleet==null || id>=fleet.n) return answer(source,"No such native line");
        return answer(source,"line="+id+" age="+fleet.elapsed(id)+" "+fleet.state(id));
    }

    private int begin(Object source,int lines,int stacks) {
        if (fleet!=null && !fleet.complete()) return answer(source,"Active batch retained");
        long carried=fleet==null?archived:Math.addExact(archived,fleet.products());
        var fresh=new Fleet(lines,stacks,scalar);
        game.save(fresh.snapshot(),carried);
        archived=carried;
        fleet=fresh;
        return answer(source,status());
    }

    private void bind() {
        var current=game.dispatcher();
        if (current==dispatcher) return;
        dispatcher=current;
        if (current.getRoot().getChild("chronon")!=null) throw new IllegalStateException("command conflict");
        var cmd=literal("chronon").executes(ctx->answer(ctx.getSource(),status()));
        cmd.then(literal("demo").executes(ctx->begin(ctx.getSource(),311296,2)));
        cmd.then(literal("line").then(number("id",0,Fleet.LIMIT-1).executes(
                ctx->show(ctx.getSource(),getInteger(ctx,"id")))));
        cmd.then(literal("watch").then(number("id",0,Fleet.LIMIT-1).executes(ctx->{
            int id=getInteger(ctx,"id");
            if (fleet!=null && id<fleet.n) {
                fleet.select(id);
                game.save(fleet.snapshot(),archived);
            }
            return show(ctx.getSource(),id);
        })));
        cmd.then(literal("start").requires(game::admin).then(number("lines",1,Fleet.LIMIT).then(
                number("stacks",1,24).executes(ctx->{
            return begin(ctx.getSource(),getInteger(ctx,"lines"),getInteger(ctx,"stacks"));
        }))));
        current.register(cmd);
    }

    void tick() {
        game.check();
        bind();
        advanceNs=storageNs=delta=0;
        held=-1;
        long now=game.time();
        if (now==last) return;
        if (last>=0 && now!=last+1) throw new IllegalStateException("simulation jump "+last+" "+now);
        last=now;
        boolean stop=false;
        int signals=0;
        for (int i=0;i<plan.cells().length;i++) {
            var c=plan.cells()[i];
            boolean veto=plan.gate().veto(i,game.hold(c));
            if (i==0) stop=veto;
            if (c.clock().due(now)) {
                int change=game.press(c,i,now,veto,plan.observer());
                if (change>0) physical++;
                else if (change<0) cancelled++;
            }
            if (trace) signals=signals*32+game.signal(c)+1;
        }
        if (trace && signals!=levels) {
            System.out.println("LIVE signals="+now+","+(signals/32-1)+","+(signals%32-1));
            levels=signals;
        }
        if (fleet!=null && !fleet.complete()) {
            held=stop?fleet.selected():-1;
            long start=System.nanoTime();
            delta=fleet.advance(stop);
            long changed=System.nanoTime();
            game.save(fleet.snapshot(),archived);
            advanceNs=changed-start;
            storageNs=System.nanoTime()-changed;
            if (fleet.complete()) System.out.println("LIVE complete "+status());
        }
    }
    void sample(long start,long cpu,long allocated) {
        Agent.record(game.queued(),fleet,held,delta,advanceNs,storageNs,start,cpu,allocated);
    }
}

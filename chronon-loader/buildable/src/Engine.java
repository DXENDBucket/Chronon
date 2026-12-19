package chronon.live;

import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.builder.*;
import com.mojang.brigadier.arguments.IntegerArgumentType;
import static com.mojang.brigadier.arguments.IntegerArgumentType.getInteger;
import java.util.Arrays;

final class Engine {
    private final Adapter game;
    private final Registry.Rules plan;
    private final Adapter.Port[] ports=new Adapter.Port[Layout.MAX];
    private final Layout layout;
    private final Ledger b;
    private final boolean trace=Boolean.getBoolean("chronon.trace");
    private final int[] levels=new int[Layout.MAX];
    private CommandDispatcher<Object> dispatcher;
    private long last=-1;

    Engine(Object server,Registry.Rules rules) throws ReflectiveOperationException {
        game=new Adapter(server,rules.recipes());
        plan=rules;
        var save=game.load(plan.cells());
        b=save.ledger();
        layout=save.layout();
        for(int i=0;i<ports.length;i++) {
            if(layout.dock(i)!=null) ports[i]=game.bind(layout.dock(i));
        }
        Arrays.fill(levels,-1);
        bind();
        System.out.println("LIVE ready "+status());
    }

    private String status() {
        return "ports="+layout.count()+" "+b.counters()+" active="+b.active()+" records="+b.records()+
            " players="+game.players()+" mode="+(game.fast?"empty":"scan")+" meanUs="+Math.round(1000*Agent.meanMs());
    }
    private String line(int id) {
        return "line="+id+" coal,rawStone,rawSlate,kiln,mill,bricks,slateBricks="+b.state(id);
    }
    private int panel(Object source) {
        game.reply(source,"[Chronon] "+status());
        for(int i=0;i<ports.length;i++) {
            if(ports[i]==null) continue;
            var d=layout.dock(i);
            String state=game.state(ports[i]);
            int signal=state.equals("CHUNK")?-1:game.signal(ports[i]);
            game.reply(source,"#"+i+" @ "+d.position()+" -> "+d.line()+" "+state+" "+b.state(d.line())+
                    "  comparator="+signal);
        }
        game.reply(source,"Coal / raw stone / raw slate / kiln / mill / bricks / slate bricks");
        return 1;
    }
    private int answer(Object source,String s) {
        System.out.println("LIVE reply "+s);
        game.reply(source,"[Chronon] "+s);
        return 1;
    }
    private int reject(Object source,int index,String reason) {
        answer(source,"rejected="+index+" reason="+reason);
        return 0;
    }
    private int attach(Object source,int p,int x,int y,int z) {
        var d=new Layout.Dock(x,y,z,p);
        if(!layout.available(p,d)) return reject(source,p,"CONFLICT");
        var port=game.bind(d);
        String state=game.state(port);
        if(!state.equals("OPEN") && !state.equals("POWER")) return reject(source,p,state);
        layout.attach(p,d);
        ports[p]=port;
        levels[p]=-1;
        game.publish(b,layout);
        return answer(source,"bound="+p+" at="+d.position()+" line="+p);
    }
    private int detach(Object source,int p) {
        if(ports[p]==null) return reject(source,p,"UNBOUND");
        int id=layout.dock(p).line();
        layout.detach(p);
        ports[p]=null;
        game.publish(b,layout);
        return answer(source,"unbound="+p+" retained="+id);
    }
    private static LiteralArgumentBuilder<Object> literal(String name) {
        return LiteralArgumentBuilder.literal(name);
    }
    private static RequiredArgumentBuilder<Object,Integer> number(String name,int min,int max) {
        return RequiredArgumentBuilder.argument(name,IntegerArgumentType.integer(min,max));
    }
    private static RequiredArgumentBuilder<Object,Integer> index() { return number("index",0,Layout.MAX-1); }
    private void bind() {
        var current=game.dispatcher();
        if(current==dispatcher) return;
        dispatcher=current;
        if(current.getRoot().getChild("chronon")!=null) throw new IllegalStateException("command conflict");
        var root=literal("chronon").executes(c->answer(c.getSource(),status()));
        root.then(literal("panel").executes(c->panel(c.getSource())));
        root.then(literal("help").executes(c->answer(c.getSource(),
            "West barrel + gold block + east barrel. /chronon bind <0..63> <x> <y> <z> (gold block). "+
            "/chronon route <port> <line> | unbind <port> | panel. Feed cobble or cobbled deepslate + coal.")));
        root.then(literal("bind").then(index().then(number("x",-Layout.EDGE,Layout.EDGE)
            .then(number("y",-64,319).then(number("z",-Layout.EDGE,Layout.EDGE)
            .executes(c->attach(c.getSource(),getInteger(c,"index"),getInteger(c,"x"),getInteger(c,"y"),
                    getInteger(c,"z"))))))));
        root.then(literal("unbind").then(index().executes(c->detach(c.getSource(),getInteger(c,"index")))));
        root.then(literal("line").then(number("id",0,Ledger.LIMIT-1).executes(c->
                answer(c.getSource(),line(getInteger(c,"id"))))));
        root.then(literal("port").then(index().executes(c->{
            int p=getInteger(c,"index");
            if(ports[p]==null) return reject(c.getSource(),p,"UNBOUND");
            var d=layout.dock(p);
            return answer(c.getSource(),"port="+p+" "+line(d.line())+" at="+d.position()+" "+game.state(ports[p]));
        })));
        root.then(literal("route").then(index().then(number("id",0,Ledger.LIMIT-1).executes(c->{
            int p=getInteger(c,"index"),id=getInteger(c,"id");
            if(ports[p]==null) return reject(c.getSource(),p,"UNBOUND");
            layout.route(p,id);
            game.publish(b,layout);
            return answer(c.getSource(),"port="+p+" "+line(id));
        }))));
        current.register(root);
    }

    void tick() {
        game.check();
        bind();
        long time=game.time();
        if(time==last) return;
        if(last>=0 && time!=last+1) throw new IllegalStateException("clock gap");
        last=time;
        if(trace) {
            for(int i=0;i<ports.length;i++) {
                if(ports[i]==null) continue;
                int signal=game.signal(ports[i]);
                if(signal!=levels[i]) {
                    System.out.println("LIVE signal="+time+","+i+","+signal);
                    levels[i]=signal;
                }
            }
        }
        if(time%8!=0) return;
        int advanced=b.advance();
        boolean dirty=advanced!=0;
        for(int i=0;i<ports.length;i++) {
            var port=ports[i];
            if(port==null) continue;
            int id=layout.dock(i).line();
            int before=b.held(id);
            String state=game.state(port);
            int out=-2,in=-2;
            if(state.equals("OPEN") || state.equals("POWER")) {
                if(plan.gate().veto(i,state.equals("POWER"))) in=out=-1;
                else {
                    out=game.give(port,b,id);
                    in=game.take(port,b,id);
                    if(out>0 || in>0) dirty=true;
                }
            }
            plan.observer().after(i,time,id,before,out>0?1:out,in>0?1:in,b.held(id));
            if(trace) System.out.println("LIVE move="+time+","+i+","+id+","+before+","+out+","+in+","+
                    b.state(id)+","+advanced+","+state);
        }
        if(dirty) game.publish(b,layout);
    }
}

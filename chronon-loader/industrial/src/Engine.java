package chronon.live;

import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.builder.*;
import com.mojang.brigadier.arguments.IntegerArgumentType;
import static com.mojang.brigadier.arguments.IntegerArgumentType.getInteger;
import java.util.*;

final class Engine {
    final Adapter game;
    final Registry.Rules plan;
    final Adapter.Port[] ports;
    final Ledger b;
    final boolean trace=Boolean.getBoolean("chronon.trace");
    long last=-1;
    private CommandDispatcher<Object> dispatcher;
    final int[] levels;

    Engine(Object server,Registry.Rules rules) throws ReflectiveOperationException {
        game=new Adapter(server,rules.recipes());
        plan=rules;
        var cells=plan.cells();
        ports=new Adapter.Port[cells.length];
        for(int i=0;i<ports.length;i++) {
            ports[i]=game.bind(cells[i].x(),cells[i].y(),cells[i].z());
        }
        levels=new int[ports.length];
        Arrays.fill(levels,-1);
        b=game.load();
        bind();
        System.out.println("LIVE ready "+status());
    }

    String status() {
        return "ports="+ports.length+" "+b.counters()+" active="+b.active()+" records="+b.records()+
            " players="+game.players()+" mode="+(game.fast?"empty":"scan")+" meanUs="+Math.round(1000*Agent.meanMs());
    }
    String line(int id) {
        return "line="+id+" coal,rawStone,rawSlate,kiln,mill,bricks,slateBricks="+b.state(id);
    }
    private int panel(Object source) {
        game.reply(source,"[Chronon] "+status());
        for(int i=0;i<ports.length;i++) {
            boolean held=game.hold(ports[i]);
            int id=b.routes[i];
            game.reply(source,"#"+i+" -> "+id+(held?" HOLD ":" OPEN ")+b.state(id)+
                    "  comparator="+game.signal(ports[i]));
        }
        game.reply(source,"Coal / raw stone / raw slate / kiln / mill / bricks / slate bricks");
        return 1;
    }
    private int answer(Object source,String s) {
        System.out.println("LIVE reply "+s);
        game.reply(source,"[Chronon] "+s);
        return 1;
    }
    private static LiteralArgumentBuilder<Object> literal(String name) {
        return LiteralArgumentBuilder.literal(name);
    }
    private static RequiredArgumentBuilder<Object,Integer> number(String name,int max) {
        return RequiredArgumentBuilder.argument(name,IntegerArgumentType.integer(0,max));
    }
    private void bind() {
        var current=game.dispatcher();
        if(current==dispatcher) return;
        dispatcher=current;
        if(current.getRoot().getChild("chronon")!=null) throw new IllegalStateException("command conflict");
        var root=literal("chronon").executes(c->answer(c.getSource(),status()));
        root.then(literal("panel").executes(c->panel(c.getSource())));
        {
            root.then(literal("line").then(number("id",Ledger.LIMIT-1).executes(c->
                answer(c.getSource(),line(getInteger(c,"id"))))));
            root.then(literal("port").then(number("index",ports.length-1).executes(c->{
                int p=getInteger(c,"index");
                return answer(c.getSource(),"port="+p+" "+line(b.routes[p]));
            })));
            root.then(literal("route").then(number("index",ports.length-1).then(number("id",Ledger.LIMIT-1).executes(c->{
                int p=getInteger(c,"index"),id=getInteger(c,"id");
                b.route(p,id);
                game.publish(b);
                return answer(c.getSource(),"port="+p+" "+line(id));
            }))));
        }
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
            int id=b.routes[i];
            int before=b.held(id);
            int out=-1,in=-1;
            if(!plan.gate().veto(i,game.hold(port))) {
                out=game.give(port,b,id);
                in=game.take(port,b,id);
                if(out>0 || in>0) dirty=true;
            }
            plan.observer().after(i,time,id,before,out>0?1:out,in>0?1:in,b.held(id));
            if(trace) System.out.println("LIVE move="+time+","+i+","+id+","+before+","+out+","+in+","+
                    b.state(id)+","+advanced);
        }
        if(dirty) game.publish(b);
    }
}

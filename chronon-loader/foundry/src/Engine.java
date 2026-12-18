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
    Ledger b;
    final boolean trace=Boolean.getBoolean("chronon.trace");
    final Trial trial;
    long last=-1;
    private CommandDispatcher<Object> dispatcher;
    final int[] levels;
    long driver,clock,world,publish,hash;
    int step=-1,active,inserted,sent,taken,denied,checks;

    Engine(Object server,Registry.Rules rules) throws ReflectiveOperationException {
        game=new Adapter(server);
        plan=rules;
        trial=Agent.capture && Boolean.getBoolean("chronon.qa.trial")?new Trial():null;
        var cells=plan.cells();
        ports=new Adapter.Port[trial==null?cells.length:Trial.SIZE];
        for(int i=0;i<ports.length;i++) {
            if (trial!=null) ports[i]=game.bind(2+4*(i%4),i/64,(i/4)%16);
            else ports[i]=game.bind(cells[i].x(),cells[i].y(),cells[i].z());
        }
        levels=new int[ports.length];
        Arrays.fill(levels,-1);
        if (trial!=null) b=trial.ledger();
        else b=game.load(ports.length);
        bind();
        System.out.println("LIVE ready "+status());
    }

    String status() {
        return "ports="+ports.length+" input="+b.admitted+" output="+b.delivered+" pending="+b.work()+
            " stored="+b.outstanding()+" records="+b.records()+" players="+game.players()+
            " mode="+(game.fast?"empty":"scan")+" meanUs="+Math.round(1000*Agent.meanMs());
    }
    String line(int id) {
        return "line="+id+" pending="+b.waiting(id)+" ready="+b.ready(id);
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
        if(trial!=null) {
            root.then(literal("trial").requires(game::admin).executes(c->{
                if(step!=-1) throw new IllegalStateException("one trial only");
                step=0;
                return 1;
            }));
        } else {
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
        driver=clock=world=publish=hash=0;
        active=inserted=sent=taken=denied=checks=0;
        game.reads=game.shortcuts=0;
        game.check();
        bind();
        long time=game.time();
        if(time==last) return;
        if(last>=0 && time!=last+1) throw new IllegalStateException("clock gap");
        last=time;
        boolean due=time%plan.period()==0;
        if(trial!=null) {
            if(step<0 || step==0 && !due) return;
            if(step==Trial.END) {
                trial.finish(this);
                step=-2;
                return;
            }
            step++;
            active=Trial.width(step);
            if(active==0) return;
        } else active=ports.length;
        if(trace) {
            for(int i=0;i<active;i++) {
                int signal=game.signal(ports[i]);
                if(signal!=levels[i]) {
                    System.out.println("LIVE signal="+time+","+i+","+signal);
                    levels[i]=signal;
                }
            }
        }
        if(!due) return;
        long a=System.nanoTime();
        if(trial!=null) {
            trial.write(this);
            driver=System.nanoTime()-a;
            a+=driver;
        }
        boolean dirty=b.startWave();
        clock=System.nanoTime()-a;
        a+=clock;
        for(int i=0;i<active;i++) {
            var port=ports[i];
            int id=b.routes[i];
            int before=b.ready(id)+b.waiting(id);
            int out=-1,in=-1;
            if(plan.gate().veto(i,game.hold(port))) denied++;
            else {
                out=game.give(port,b,id);
                in=game.take(port,b,id);
                if(out==1) sent++;
                if(in==1) taken++;
            }
            int left=b.ready(id),work=b.waiting(id);
            plan.observer().after(i,time,id,before,out,in,left+work);
            hash=hash*1000003L+31L*(31L*(31L*id+out)+in)+left*2+work;
            checks++;
            if(trial!=null && out==1) trial.stones[i]++;
            if(trace) System.out.println("LIVE move="+time+","+i+","+id+","+before+","+out+","+in+","+left+","+work);
        }
        world=System.nanoTime()-a;
        a+=world;
        if(dirty || sent+taken!=0) {
            game.publish(b);
            publish=System.nanoTime()-a;
        }
    }
}

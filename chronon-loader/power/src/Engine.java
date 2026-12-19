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
    private final Depot depot;
    private final Trunks trunks=new Trunks();
    private int cancelled,blocked,offline,taken,sent;
    private final boolean trace=Boolean.getBoolean("chronon.trace");
    private final int[] levels=new int[Layout.MAX];
    private CommandDispatcher<Object> dispatcher;
    private long last=-1;

    Engine(Object server,Registry.Rules rules) throws ReflectiveOperationException {
        game=new Adapter(server,rules.recipes(),rules.trunk());
        plan=rules;
        var save=game.load(plan.cells());
        b=save.ledger();
        layout=save.layout();
        depot=save.depot();
        for(int i=0;i<ports.length;i++) {
            if(layout.dock(i)!=null) ports[i]=game.bind(layout.dock(i));
        }
        Arrays.fill(levels,-1);
        bind();
        System.out.println("LIVE ready "+status());
    }

    private String status() {
        return "ports="+layout.count()+" "+b.counters()+" active="+b.active()+" records="+b.records()+
            " players="+game.players()+" mode="+(game.fast?"empty":"scan")+" "+depot.counters()+" "+b.grid.counters()+" meanUs="+Math.round(1000*Agent.meanMs());
    }
    private String line(int id) {
        return "line="+id+" coal,rawStone,rawSlate,kiln,mill,bricks,slateBricks="+b.state(id);
    }
    private static String mode(int bits) {
        return bits==Layout.BOTH?"both":bits==Layout.IN?"in":"out";
    }
    private String link(int p,int id) {
        if(p==id) return "OPEN";
        if(trunks.overflow) return "LIMIT";
        if(!trunks.linked(p,id)) return "CUT";
        String target=game.state(ports[id]);
        return target.equals("OPEN") || target.equals("POWER")?"OPEN":"TARGET";
    }
    private String pipes() {
        return "groups="+trunks.components+" copper="+trunks.cells+" probes="+trunks.probes+
            " overflow="+trunks.overflow+" lastWave: in="+taken+" out="+sent+
            " veto="+cancelled+" blocked="+blocked+" offline="+offline;
    }
    private String network(int p,int owner) {
        String reach=link(p,owner);
        var r=depot.rule(p);
        if(r==null || (layout.dock(p).mode()&Layout.OUT)==0 || !reach.equals("OPEN") || owner==r.bank())
            return reach;
        return link(p,r.bank());
    }
    private String routing(int p) {
        var r=depot.rule(p);
        return r==null?"direct":r.label()+" ["+depot.balance(r.bank(),r.slot())+"]";
    }
    private String details(int index) {
        var d=layout.dock(index);
        String state=game.state(ports[index]);
        if(state.equals("OPEN")) state=network(index,d.line());
        int signal=state.equals("CHUNK")?-1:game.signal(ports[index]);
        return "#"+index+" @ "+d.position()+" -> "+d.line()+" "+mode(d.mode())+
            " net="+trunks.network(index)+" "+state+" "+b.state(d.line())+" cmp="+signal+" "+routing(index)+" "+b.grid.details(index);
    }
    private int panel(Object source,int page) {
        trunks.scan(layout,game);
        game.reply(source,"[Chronon] "+status());
        game.reply(source,pipes());
        int seen=0;
        for(int i=0;i<ports.length;i++) {
            if(ports[i]==null) continue;
            if(seen++/6==page-1) game.reply(source,details(i));
        }
        game.reply(source,"Page "+page+"/"+Math.max(1,(seen+5)/6)+
            " | fuel / cobble / slate / kiln / mill / stone bricks / slate bricks");
        return 1;
    }
    private int changeMode(Object source,int index,int bits) {
        if(ports[index]==null) return reject(source,index,"UNBOUND");
        layout.mode(index,bits);
        game.publish(b,layout,depot);
        return answer(source,"mode="+index+" "+mode(bits));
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
        game.publish(b,layout,depot);
        return answer(source,"bound="+p+" at="+d.position()+" line="+p);
    }
    private int detach(Object source,int p) {
        if(ports[p]==null) return reject(source,p,"UNBOUND");
        int id=layout.dock(p).line();
        layout.detach(p);
        depot.route(p,null);
        ports[p]=null;
        game.publish(b,layout,depot);
        return answer(source,"unbound="+p+" retained="+id);
    }
    private static LiteralArgumentBuilder<Object> literal(String name) {
        return LiteralArgumentBuilder.literal(name);
    }
    private static RequiredArgumentBuilder<Object,Integer> number(String name,int min,int max) {
        return RequiredArgumentBuilder.argument(name,IntegerArgumentType.integer(min,max));
    }
    private static RequiredArgumentBuilder<Object,Integer> index() { return number("index",0,Layout.MAX-1); }
    private int set(Object source,int p,Depot.Rule r) {
        if(ports[p]==null) return reject(source,p,"UNBOUND");
        depot.route(p,r);
        game.publish(b,layout,depot);
        return answer(source,"outlet="+p+" "+routing(p));
    }
    private static RequiredArgumentBuilder<Object,Integer> bank() { return number("bank",0,Layout.MAX-1); }
    private static RequiredArgumentBuilder<Object,Integer> slot() { return number("slot",0,Depot.LIMIT-1); }
    private void warehouse(LiteralArgumentBuilder<Object> root) {
        root.then(literal("direct").then(index().executes(c->set(c.getSource(),getInteger(c,"index"),null))));
        root.then(literal("stock").then(bank().then(slot().executes(c->{
            int id=getInteger(c,"bank"),key=getInteger(c,"slot");
            return answer(c.getSource(),"bank="+id+" slot="+key+" stone,slate,cap="+depot.balance(id,key));
        }))));
        root.then(literal("store").then(index().then(bank().then(slot().then(number("capacity",1,Depot.CAP)
            .executes(c->set(c.getSource(),getInteger(c,"index"),new Depot.Rule(getInteger(c,"bank"),
                getInteger(c,"slot"),getInteger(c,"capacity"),0))))))));
        var shipping=slot();
        for(int i=0;i<Depot.FILTER.length;i++) {
            int filter=i;
            shipping.then(literal(Depot.FILTER[i]).executes(c->set(c.getSource(),getInteger(c,"index"),
                new Depot.Rule(getInteger(c,"bank"),getInteger(c,"slot"),0,filter))));
        }
        root.then(literal("ship").then(index().then(bank().then(shipping))));
    }
    private int supply(Object source,int line,int primary,int backup) {
        b.grid.main[line]=primary;
        b.grid.backup[line]=backup;
        game.publish(b,layout,depot);
        return answer(source,b.grid.details(line));
    }
    private void electrical(LiteralArgumentBuilder<Object> root) {
        root.then(literal("grid").then(index().executes(c->answer(c.getSource(),
            b.grid.details(getInteger(c,"index"))))));
        root.then(literal("supply").then(index().then(number("main",0,Layout.MAX-1)
            .then(number("backup",0,Layout.MAX-1).executes(c->supply(c.getSource(),getInteger(c,"index"),
                getInteger(c,"main"),getInteger(c,"backup")))))));
        var options=index();
        for(int n=0;n<Power.MODES.length;n++) {
            int mode=n;
            options.then(literal(Power.MODES[n]).executes(c->{
                int id=getInteger(c,"index");
                b.grid.mode[id]=mode;
                game.publish(b,layout,depot);
                return answer(c.getSource(),b.grid.details(id));
            }));
        }
        root.then(literal("recipe").then(options));
    }
    private void bind() {
        var current=game.dispatcher();
        if(current==dispatcher) return;
        dispatcher=current;
        if(current.getRoot().getChild("chronon")!=null) throw new IllegalStateException("command conflict");
        var root=literal("chronon").executes(c->answer(c.getSource(),status()));
        root.then(literal("panel").executes(c->panel(c.getSource(),1))
            .then(number("page",1,(Layout.MAX+5)/6).executes(c->panel(c.getSource(),getInteger(c,"page")))));
        root.then(literal("pipes").executes(c->{
            trunks.scan(layout,game);
            return answer(c.getSource(),pipes());
        }));
        var modes=index();
        for(int bits:new int[]{Layout.IN,Layout.OUT,Layout.BOTH}) {
            modes.then(literal(mode(bits)).executes(c->changeMode(c.getSource(),getInteger(c,"index"),bits)));
        }
        root.then(literal("mode").then(modes));
        root.then(literal("help").executes(c->answer(c.getSource(),
            "West barrel + gold + east barrel. Waxed copper under gold. /chronon bind <0..1023> <x> <y> <z>. "+
            "/chronon route <port> <owner> | mode <port> in/out/both | unbind <port> | panel | pipes. "+
            "grid <id> | supply <id> <main> <backup> | recipe <id> auto/stone/slate/pause | "+
            "store <port> <bank> <slot> <cap> | ship <port> <bank> <slot> all/stone/slate | direct <port> | stock <bank> <slot>.")));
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
            trunks.scan(layout,game);
            return answer(c.getSource(),details(p));
        })));
        root.then(literal("route").then(index().then(number("id",0,Ledger.LIMIT-1).executes(c->{
            int p=getInteger(c,"index"),id=getInteger(c,"id");
            if(ports[p]==null) return reject(c.getSource(),p,"UNBOUND");
            layout.route(p,id);
            game.publish(b,layout,depot);
            return answer(c.getSource(),"port="+p+" "+line(id));
        }))));
        warehouse(root);
        electrical(root);
        current.register(root);
    }

    private int output(Adapter.Port port,int id,Depot.Rule r) {
        if(r==null) return game.give(port,b,id);
        if(!r.ship()) return depot.store(r,b,id);
        int kind=depot.pick(r,plan.selector());
        int result=game.release(port,kind);
        if(result>0) depot.delivered(r,result);
        return result;
    }
    private final byte[] open=new byte[Layout.MAX];
    long energyChecks;
    private boolean enabled(int id) {
        if(open[id]!=0) return open[id]==1;
        energyChecks++;
        boolean ok=ports[id]!=null && game.state(ports[id]).equals("OPEN");
        open[id]=(byte)(ok?1:-1);
        return ok;
    }
    private boolean energized(int id,int generator) {
        return (id==generator || trunks.linked(id,generator)) && enabled(generator);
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
        trunks.scan(layout,game);
        taken=sent=cancelled=blocked=offline=0;
        Arrays.fill(open,(byte)0);
        energyChecks=0;
        int advanced=b.advance(time,trace,this::energized,plan.source(),plan.recipe());
        boolean dirty=advanced!=0;
        for(int i=0;i<ports.length;i++) {
            var port=ports[i];
            if(port==null) continue;
            int id=layout.dock(i).line();
            var rule=depot.rule(i);
            boolean shipping=rule!=null && rule.ship();
            int before=b.held(id);
            int stock=shipping?depot.count(rule):0;
            String state=game.state(port);
            int out=-2,in=-2;
            if(state.equals("OPEN") || state.equals("POWER")) {
                if(plan.gate().veto(i,state.equals("POWER"))) {
                    in=out=-1;
                    cancelled++;
                } else {
                    state=network(i,id);
                    int requested=layout.dock(i).mode();
                    int allow=plan.trunk().link().permissions(requested,Depot.local(i,id,rule,requested),state.equals("OPEN"));
                    Ledger.require(allow==(state.equals("OPEN")?requested:0));
                    if(allow!=0) {
                        out=(allow&Layout.OUT)!=0?output(port,id,rule):0;
                        in=(allow&Layout.IN)!=0?game.take(port,b,id):0;
                        if(out>0) sent++;
                        if(in>0) taken++;
                        if(out==-3 || in==-3) blocked++;
                        if(out>0 || in>0) dirty=true;
                    }
                }
            }
            if(out==-2 || in==-2) offline++;
            // Observe the debited source together with the receiving line. A storage
            // deposit leaves the line, while an extraction leaves the addressed bin.
            plan.observer().after(i,time,id,before+stock,out>0?1:out,in>0?1:in,
                                  b.held(id)+(shipping?depot.count(rule):0));
            if(trace) System.out.println("LIVE move="+time+","+i+","+id+","+before+","+out+","+in+","+
                    b.state(id)+","+advanced+","+state);
            if(trace && rule!=null) logDepot(time,i,rule);
        }
        if(trace) {
            System.out.println("LIVE power="+time+","+energyChecks+","+b.grid.burned+","+b.grid.lit+","+b.grid.cut+","+b.grid.stored());
            logPipes(time);
        }
        if(dirty) game.publish(b,layout,depot);
    }
    private void logDepot(long t,int i,Depot.Rule r) {
        System.out.println("LIVE depot="+t+","+i+","+r.bank()+","+r.slot()+","+r.capacity()+","+r.filter()+","+
            depot.balance(r.bank(),r.slot())+","+depot.size()+","+depot.total(0)+","+depot.total(1)+","+
            depot.total(2)+","+depot.total(3));
    }
    private void logPipes(long time) {
        System.out.println("LIVE pipes="+time+","+trunks.components+","+trunks.cells+","+trunks.probes+
                           ","+(trunks.overflow?1:0)+","+taken+","+sent+","+cancelled+","+blocked+","+offline);
    }
}

package chronon.live;

import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.context.CommandContext;
import static com.mojang.brigadier.arguments.IntegerArgumentType.getInteger;
import static chronon.live.Engine.*;
import static chronon.live.Ledger.require;

/** A decision covers just one output attempt. Never cache inventory or block state. */
final class Dispatch {
    record Choice(int a,int b,int bank) {}
    static boolean dual(Depot.Rule r) { return r!=null && r.other()>=0; }

    static Choice choose(Depot depot,Depot.Rule r,boolean first,boolean second,Registry.Rules plan) {
        int a=first?depot.score(r):-1;
        int b=second?depot.score(r.at(r.other())):-1;
        int n=(r.ship()?plan.collector():plan.splitter()).pick(a,b);
        // Validate the provider result before any transfer, including tie order.
        if(n==0) require(a==-1 && b==-1);
        else if(n==1) require(a>=0 && (b<0 || (r.ship()?a>=b:a<=b)));
        else require(n==2 && b>=0 && (a<0 || (r.ship()?b>a:b<a)));
        return new Choice(a,b,n==0?-1:n==1?r.bank():r.other());
    }

    static Choice select(Engine e,int p,Depot.Rule r) {
        return choose(e.depot,r,e.link(p,r.bank()).equals("OPEN"),e.link(p,r.other()).equals("OPEN"),e.plan);
    }
    static int attempt(Engine e,long time,int p,int id,Depot.Rule r) {
        var choice=select(e,p,r);
        // A full destination or an empty source must never fall through to a direct outlet.
        int result=choice.bank()<0?(r.ship() || e.b.next(id)==0?0:-3)
            :e.output(e.ports[p],id,r.at(choice.bank()));
        if(e.trace) System.out.println("LIVE dispatch="+time+","+p+","+r.bank()+","+r.other()+","+
            r.slot()+","+r.capacity()+","+r.filter()+","+choice.a()+","+choice.b()+","+
            choice.bank()+","+result+","+e.depot.balance(r.bank(),r.slot())+","+
            e.depot.balance(r.other(),r.slot()));
        return result;
    }

    static String status(Engine e,int p) {
        var r=e.depot.rule(p);
        String prefix="dispatch="+p+" ";
        if(!dual(r)) return prefix+"off";
        var d=e.layout.dock(p);
        int next=(d.mode()&Layout.OUT)!=0 && e.game.state(e.ports[p]).equals("OPEN") &&
            e.link(p,d.line()).equals("OPEN") ? select(e,p,r).bank() : -1;
        return prefix+(r.ship()?"collect":"split")+" "+r.bank()+" "+r.other()+" "+r.slot()+" "+
            (r.ship()?Depot.FILTER[r.filter()]:r.capacity())+" a="+e.depot.balance(r.bank(),r.slot())+
            " b="+e.depot.balance(r.other(),r.slot())+" next="+next;
    }

    static int query(Engine e,Object source,int p) {
        if(e.ports[p]==null) return e.reject(source,p,"UNBOUND");
        e.trunks.scan(e.layout,e.game);
        return e.answer(source,status(e,p));
    }
    private static int configure(Engine e,CommandContext<Object> c,int cap,int filter) {
        int p=getInteger(c,"index"),a=getInteger(c,"bank"),b=getInteger(c,"second");
        if(a==b) return e.reject(c.getSource(),p,"SAME_BANK");
        return e.set(c.getSource(),p,new Depot.Rule(a,getInteger(c,"slot"),cap,filter,b));
    }
    static void commands(LiteralArgumentBuilder<Object> root,Engine e) {
        root.then(literal("dispatch").then(index().executes(c->query(e,c.getSource(),getInteger(c,"index")))));
        var store=slot().then(number("capacity",1,Depot.CAP)
            .executes(c->configure(e,c,getInteger(c,"capacity"),0)));
        var collect=slot();
        for(int i=0;i<Depot.FILTER.length;i++) {
            int filter=i;
            collect.then(literal(Depot.FILTER[i]).executes(c->configure(e,c,0,filter)));
        }
        root.then(literal("split").then(index().then(bank().then(number("second",0,Layout.MAX-1).then(store)))));
        root.then(literal("collect").then(index().then(bank().then(number("second",0,Layout.MAX-1).then(collect)))));
    }
}

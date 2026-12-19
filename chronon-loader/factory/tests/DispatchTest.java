package chronon.live;

import java.util.*;
import static chronon.live.Ledger.require;

/** Test the installed providers, not a duplicate of the two callbacks. */
public final class DispatchTest {
    static void graph() {
        var a=new Registry.Entry("a",Set.of(),"",null);
        var b=new Registry.Entry("b",Set.of("a"),"",null);
        var c=new Registry.Entry("a",Set.of("b"),"",null);
        require(Registry.sorted(List.of(b,a)).equals(List.of(a,b)));
        for(var invalid:List.of(List.of(b),List.of(a,a),List.of(b,c))) {
            try { Registry.sorted(invalid); throw new AssertionError("invalid graph accepted"); }
            catch(IllegalArgumentException expected) {}
        }
    }
    static void invalid(Depot d,Ledger l,Layout layout,int value) {
        var data=d.image();
        data[16]=value; // The second bank ID in the first row.
        data[data.length-1]=Ledger.checksum(data);
        try { Depot.restore(data,l,layout); throw new AssertionError("invalid bank accepted"); }
        catch(IllegalStateException expected) {}
    }
    static void edges(Registry.Rules plan) {
        var d=new Depot();
        var l=new Ledger();
        var pair=new Depot.Rule(0,7,2,0,4);
        var reduced=new Depot.Rule(0,7,1,0,4);
        var slate=new Depot.Rule(0,7,0,2,4);
        var stone=new Depot.Rule(0,7,0,1,4);
        require(Dispatch.choose(d,pair,true,true,plan).bank()==0);
        for(int k:new int[]{1,2}) {
            l.take(0,3);
            l.take(0,k);
            for(int wave=0;wave<3;wave++) l.advance(wave,false,(i,j)->true,plan.source(),plan.recipe());
            int target=k==1?0:4;
            require(Dispatch.choose(d,pair,true,true,plan).bank()==target);
            require(d.store(pair.at(target),l,0)==k);
            if(k==1) require(Dispatch.choose(d,reduced,true,true,plan).bank()==4);
        }
        require(Dispatch.choose(d,reduced,true,true,plan).bank()==-1);
        require(Dispatch.choose(d,stone,false,true,plan).bank()==-1);
        require(Dispatch.choose(d,slate,true,true,plan).bank()==4);
        require(Dispatch.choose(d,new Depot.Rule(4,7,0,0,0),true,true,plan).bank()==4);
        d.delivered(slate.at(4),2);
        require(Dispatch.choose(d,reduced,true,true,plan).bank()==4);
        require(Dispatch.choose(d,pair,false,false,plan).bank()==-1);
    }
    static void stream(Registry.Rules plan) {
        var layout=new Layout();
        for(int i=0;i<plan.cells().length;i++) {
            var c=plan.cells()[i];
            layout.attach(i,new Layout.Dock(c.x(),c.y(),c.z(),i));
        }
        var d=new Depot();
        var l=new Ledger();
        var rng=new Random(222);
        int[][] n=new int[5][3]; // capacity, stone, slate
        int[] sent=new int[3],put=new int[3];
        int blocked=0,stopped=0,cancelled=0;
        for(int wave=0;wave<4096;wave++) {
            for(int i=0;i<5;i++) {
                if(l.accepts(i,1) && l.accepts(i,3) && rng.nextBoolean()) {
                    l.take(i,1+rng.nextInt(2));
                    l.take(i,3);
                }
            }
            l.advance(wave,false,(p,q)->p==q,plan.source(),plan.recipe());
            for(int p=0;p<5;p++) {
                int a=rng.nextInt(5),b=(a+1+rng.nextInt(4))%5;
                boolean ship=rng.nextBoolean();
                int filter=ship?rng.nextInt(3):0,cap=ship?0:rng.nextInt(3)+1;
                var r=new Depot.Rule(a,Depot.LIMIT-1,cap,filter,b);
                d.route(p,r);
                boolean powered=rng.nextInt(9)==0;
                int before=l.held(p)+(ship?d.count(r):0);
                if(plan.gate().veto(p,powered)) {
                    require(powered);
                    plan.observer().after(p,wave,p,before,-1,-1,before);
                    cancelled++;
                    continue;
                }
                require(!powered);
                boolean first=rng.nextBoolean(),second=rng.nextBoolean();
                int target=-1,priority=-1;
                for(int id:new int[]{a,b}) {
                    if(id==a?!first:!second) continue;
                    int[] row=n[id];
                    int count=row[1]+row[2];
                    if(ship) {
                        int amount=filter==0?count:row[filter];
                        if(amount>0 && amount>priority) { target=id; priority=amount; }
                    } else if((row[0]==0 || row[0]==cap) && cap-count>priority && cap>count) {
                        target=id;
                        priority=cap-count;
                    }
                }
                var choice=Dispatch.choose(d,r,first,second,plan);
                require(choice.bank()==target);
                int out=0;
                if(target<0) stopped++;
                else {
                    var chosen=r.at(target);
                    var row=n[target];
                    if(ship) {
                        int kind=filter==0?(row[1]>0?1:2):filter;
                        require(d.pick(chosen,plan.selector())==kind);
                        if(rng.nextBoolean()) {
                            row[kind]--;
                            if(row[1]+row[2]==0) row[0]=0;
                            d.delivered(chosen,kind);
                            sent[kind]++;
                            out=1;
                        } else {
                            blocked++;
                            out=-3;
                        }
                    } else {
                        int kind=l.next(p);
                        require(d.store(chosen,l,p)==kind);
                        if(kind!=0) {
                            row[0]=cap;
                            row[kind]++;
                            put[kind]++;
                            out=1;
                        }
                    }
                }
                plan.observer().after(p,wave,p,before,out,0,l.held(p)+(ship?d.count(r):0));
            }
            if(wave==0) {
                for(int bad:new int[]{-2,Layout.MAX,d.rule(0).bank()}) invalid(d,l,layout,bad);
            }
            var image=d.image();
            l=Ledger.restore(l.image(),l.grid.image());
            d=Depot.restore(image,l,layout);
            require(Arrays.equals(d.image(),image));
            for(int i=0;i<5;i++) {
                int[] row=n[i];
                require(d.balance(i,Depot.LIMIT-1).equals(row[1]+","+row[2]+","+row[0]));
            }
            for(int k=1;k<=2;k++) require(d.total(k-1)==put[k] && d.total(k+1)==sent[k]);
        }
        require(blocked>0 && cancelled>0 && stopped>0 && sent[1]>0 && sent[2]>0);
        System.out.println("DISPATCH waves=4096 attempts=20480 blocked="+blocked+" veto="+cancelled+
            " noTarget="+stopped+" "+d.counters());
    }
    public static void main(String[] args) throws Exception {
        if(args.length!=0) { Registry.load(); return; }
        graph();
        var plan=Registry.load();
        require(plan.cells().length==5 && plan.cells()[4].equals(new Registry.Cell(23,-60,7)));
        edges(plan);
        stream(plan);
    }
}

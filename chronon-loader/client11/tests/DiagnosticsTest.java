import dev.chronon.client.Diagnostics;

public final class DiagnosticsTest {
    static int tests;
    static void check(boolean ok) {
        tests++;
        if(!ok) throw new AssertionError("diagnostics case "+tests);
    }
    static String sample(int port,int req,long rev) {
        return "[Chronon] inspect="+port+" req="+req+" rev="+rev+
            " tick=185 wave=184 line=2 state=OPEN in=1 out=0 chunk=-5,2 seen=184 loaded=1 sim=1 spawn=0 sync=0 stage=WORK ns=7584";
    }
    public static void main(String[] args) {
        var view=new Diagnostics();
        String a=sample(0,1,1);
        check(!view.receive(a));
        check(view.start(0).equals("inspect 0 1"));
        check(view.busy() && view.snapshot()==null);
        try { view.start(1); throw new AssertionError("concurrent"); } catch(IllegalArgumentException expected) {}
        for(String invalid:new String[]{null,"",a+" ",a.substring(1),sample(1,1,1),sample(0,2,1),sample(0,1,0),
                a.replace("rev=1","rev=9999999999999999999"),a.replace("req=1","req=2147483648"),
                a.replace("OPEN","OLD"),a.replace("WORK","OTHER"),a.replace("line=2","line=1024"),
                a.replace("wave=184","wave=186"),a.replace("seen=184","seen=186"),
                a.replace("seen=184","seen=-1"),a.replace("in=1","in=-4"),a.replace("out=0","out=3"),
                a.replace("spawn=0","spawn=2"),a.replace("loaded=1","loaded=2"),a.replace("ns=7584","ns=-1"),
                a.replace("OPEN","PENDING"),a.replace("OPEN","UNBOUND"),a.replace("line=2","line=-1")}) {
            check(!view.receive(invalid) && view.busy() && view.snapshot()==null);
        }
        check(view.receive(a));
        check(!view.receive(a) && !view.busy() && view.snapshot().x()==-5);
        check(view.start(0).equals("inspect 0 2") && view.snapshot()==null);
        view.cancel();
        check(!view.busy() && !view.receive(sample(0,2,2)));
        check(view.start(0).equals("inspect 0 3"));
        check(!view.receive(sample(0,2,20))); // delayed higher revision, wrong request
        check(!view.receive(sample(0,3,1)));  // right request, replayed revision
        check(view.receive(sample(0,3,4)));   // other players may consume revisions
        view.start(4);
        check(!view.receive(sample(4,4,3)));  // regression on another port
        check(view.receive(sample(4,4,5).replace("OPEN","POWER").replace("in=1 out=0","in=-1 out=-1")
            .replace("WORK","OFFLINE")));
        check(Diagnostics.suggest(view.snapshot()).contains("红石"));
        var fresh=new Diagnostics();
        check(fresh.start(4).equals("inspect 4 5"));
        check(!fresh.receive(sample(4,4,99)));
        String unbound="[Chronon] inspect=4 req=5 rev=1 tick=2 wave=-1 line=-1 state=UNBOUND in=-2 out=-2 "+
            "chunk=0,0 seen=-1 loaded=0 sim=0 spawn=0 sync=0 stage=PENDING ns=0";
        check(!fresh.receive(unbound.replace("loaded=0","loaded=1")));
        check(fresh.receive(unbound));
        check(fresh.snapshot().revision()==1);
        check(fresh.start(1023).equals("inspect 1023 6"));
        check(fresh.receive(sample(1023,6,Long.MAX_VALUE)));
        try { fresh.start(1024); throw new AssertionError("range"); } catch(IllegalArgumentException expected) {}
        System.out.println("Diagnostics checks="+tests);
    }
}

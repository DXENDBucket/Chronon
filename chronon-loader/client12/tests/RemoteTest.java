import dev.chronon.client.Remote;
import dev.chronon.client.Workshop;
import dev.chronon.client.WorkshopBudget;

public final class RemoteTest {
    static int tests;
    static void check(boolean ok) {
        tests++;
        if(!ok) throw new AssertionError("remote case "+tests);
    }
    static String sample(int port,int req,long rev) {
        return "[Chronon] observe="+port+" req="+req+" rev="+rev+
            " tick=183 wave=176 line=6 state=OPEN in=0 out=1 chunk=33,0 seen=182 loaded=1 sim=1 spawn=0 sync=0"+
            " stage=IDLE now=LIVE fresh=KNOWN updating=1 ready=160 stock=2,3 winner=6 bank=4 item=1 paid=176 ns=7054";
    }
    public static void main(String[] args) {
        var d=new Remote(true);
        String a=sample(6,1,2);
        check(!d.receive(a));
        check(d.start(6).equals("observe 6 1"));
        for(String m:new String[]{null,"",a+" ",a.replace("observe","inspect"),sample(4,1,1),sample(6,2,2),
                a.replace("LIVE","OFFLINE"),a.replace("ready=160","ready=161"),a.replace("ready=160","ready=184"),
                a.replace("loaded=1","loaded=0"),a.replace("stock=2","stock=8190"),
                a.replace("winner=6","winner=1024"),a.replace("bank=4","bank=7"),a.replace("item=1","item=-1"),
                a.replace("paid=176","paid=-1"),a.replace("paid=176","paid=184"),
                a.replace("KNOWN","UNKNOWNX"),a.replace("updating=1","updating=0.0"),
                a.replace("wave=176","wave=184"),a.replace("ns=7054","ns=9999999999999999999")})
            check(!d.receive(m) && d.busy() && d.status()==null && d.snapshot()==null);
        check(d.receive(a) && d.status().paid()==176 && d.snapshot().state().equals("OPEN"));
        check(!d.receive(a) && !d.busy());
        d.start(6);
        check(d.status()==null && !d.receive(sample(6,2,2)));
        d.cancel();
        check(!d.receive(sample(6,2,5)));
        d.start(6);
        String stale=sample(6,3,7).replace("loaded=1","loaded=0").replace("LIVE","OFFLINE")
            .replace("KNOWN","STALE").replace("ready=160","ready=-1");
        check(!d.receive(sample(6,2,99)) && d.receive(stale));
        check(d.status().advice(d.snapshot()).contains("靠近") && d.status().history().equals("记录过期"));
        d.start(6);
        check(!d.receive(sample(6,4,6)));
        check(d.receive(sample(6,4,9).replace("LIVE","WAIT").replace("ready=160","ready=-1")));
        check(d.status().availability().contains("准备"));
        var fresh=new Remote(true);
        check(fresh.start(6).equals("observe 6 5"));
        check(!fresh.receive(sample(6,4,10)));
        check(fresh.receive("[Chronon] observe=6 req=5 rev=1 tick=7 wave=-1 line=-1 state=UNBOUND in=-2 out=-2"+
            " chunk=0,0 seen=-1 loaded=0 sim=0 spawn=0 sync=0 stage=PENDING now=UNBOUND fresh=UNKNOWN"+
            " updating=0 ready=-1 stock=0,0 winner=-1 bank=-1 item=-1 paid=-1 ns=1"));
        check(fresh.status().delivery().contains("尚无"));
        var old=new Remote(false);
        check(old.start(6).equals("inspect 6 6"));
        check(old.receive(sample(6,6,1).split(" now=")[0].replace("observe","inspect")+" ns=11"));
        check(old.snapshot()!=null && old.status()==null);
        var ui=new Workshop(0,true);
        var budget=new WorkshopBudget();
        long t=9_000_000_000L;
        check(WorkshopBudget.cost(false,"refresh",ui)==3);
        check(WorkshopBudget.cost(true,"refresh",ui)==1);
        check(WorkshopBudget.cost(false,"stock",ui)==2);
        ui.edit(Workshop.B,0);
        check(WorkshopBudget.cost(false,"stock",ui)==1);
        check(WorkshopBudget.cost(false,"refresh",new Workshop(2,false))==2);
        check(budget.admit(t,3)==0 && budget.admit(t,3)==0);
        check(budget.admit(t,3)==2); // not even a partial K refresh
        check(budget.admit(t,1)==0 && budget.admit(t,1)==0); // D uses the same allowance
        check(budget.admit(t,WorkshopBudget.cost(false,"stone",ui))==2 && !ui.busy());
        for(int i=0;i<100;i++) check(budget.admit(t,1)==2); // rejected actions do not queue
        check(budget.admit(t+1_099_999_999L,1)==1);
        check(budget.admit(t+1_100_000_000L,1)==0);
        check(budget.admit(t+1_100_000_000L,3)==4);
        check(budget.admit(t+4_400_000_000L,3)==0);
        check(budget.admit(t+30_000_000_000L,3)==0);
        System.out.println("Remote checks="+tests);
    }
}

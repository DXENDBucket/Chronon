import dev.chronon.client.Workshop;
import static dev.chronon.client.Workshop.*;
import java.util.List;

public final class WorkshopTest {
    private static int cases;
    private static void check(boolean condition) {
        cases++;
        if(!condition) throw new AssertionError("case "+cases);
    }
    private static void rejects(Runnable run) {
        try { run.run(); }
        catch(IllegalArgumentException | IllegalStateException expected) { cases++; return; }
        throw new AssertionError("accepted");
    }
    private static final String TAG="[Chronon] ";
    private static final String GRID=TAG+"grid=0 recipe=auto charge=4/16 supply=3(8)/0(4)";
    private static final String LINE=TAG+"line=0 coal,rawStone,rawSlate,kiln,mill,bricks,slateBricks=1,2,3,1,2,4,5";
    private static final String ROUTE=TAG+"dispatch=0 split 0 4 7 8 a=2,3,8 b=0,0,0 next=4";
    public static void main(String[] args) {
        var w=new Workshop(0,true);
        check(!w.receive(GRID));
        check(w.begin("refresh").equals(List.of("grid 0","line 0","dispatch 0")));
        rejects(()->w.begin("stock"));
        rejects(()->w.edit(SLOT,2));
        for(String fake:new String[]{null,"","> "+GRID,GRID+"\n",GRID+"!",GRID.replace("grid=0","grid=1"),
            GRID.replace("3(8)","3(17)"),GRID.replace("3(8)","1024(8)"),GRID.replace("0(4)","0(3)"),
            LINE.replace("1,2,3","17,2,3"),LINE.replace("1,2,3","1,3,3"),LINE.replace("2,4,5","3,4,5"),
            ROUTE.replace("2,3,8","7,2,8"),ROUTE.replace("next=4","next=2"),ROUTE.replace("split","collect"),
            ROUTE.replace("7 8","7 0"),ROUTE.replace("0 4","0 0"),TAG+"dispatch=1 off"})
            check(!w.receive(fake));
        check(w.grid==null && w.line==null && w.route==null && w.left==null && w.right==null);
        check(w.receive(ROUTE) && w.route.next()==4 && w.left.slate()==3 && w.right.capacity()==0);
        check(w.receive(GRID) && !w.receive(GRID) && w.grid.first()==8 && w.get(MAIN)==3);
        check(w.receive(LINE) && w.line[6]==5 && !w.busy());
        check(w.command("supply").equals("supply 0 3 0"));
        check(w.begin("stone").equals(List.of("recipe 0 stone")));
        check(!w.receive(GRID) && w.receive(GRID.replace("auto","stone")));
        w.edit(MAIN,1023);
        w.begin("supply");
        check(!w.receive(GRID) && w.receive(GRID.replace("3(8)","1023(0)")));
        w.edit(SLOT,99_999_999);
        w.edit(CAP,4096);
        check(w.left==null && w.right==null);
        check(w.begin("split").equals(List.of("split 0 0 4 99999999 4096")));
        check(!w.receive(ROUTE) && !w.receive(TAG+"dispatch=0 off"));
        check(w.receive(TAG+"rejected=0 reason=UNBOUND") && !w.busy() && w.error.contains("UNBOUND"));
        w.edit(SLOT,7);
        w.cycle();
        check(w.begin("collect").equals(List.of("collect 0 0 4 7 stone")));
        check(w.receive(ROUTE.replace("split","collect").replace("7 8","7 stone").replace("next=4","next=-1")));
        check(w.route.next()==-1 && w.filter().equals("stone"));
        check(w.begin("stock").equals(List.of("stock 0 7","stock 4 7")));
        String cell=TAG+"bank=0 slot=7 stone,slate,cap=1,0,1";
        check(!w.receive(cell.replace("slot=7","slot=8")) && !w.receive(cell.replace("bank=0","bank=42")));
        check(w.receive(cell) && w.receive(cell.replace("bank=0","bank=4")) && !w.busy());
        check(w.begin("direct").equals(List.of("direct 0")) && w.receive(TAG+"outlet=0 direct") && w.route==null);
        w.edit(B,0);
        rejects(()->w.command("split"));
        rejects(()->w.command("collect"));
        rejects(()->w.command("stone\nother"));
        rejects(()->w.edit(MAIN,-1));
        rejects(()->w.edit(SLOT,100_000_000));
        rejects(()->w.edit(CAP,0));
        rejects(()->new Workshop(1024,true));
        check(w.begin("stock").size()==1 && w.receive(cell) && w.left.equals(w.right));
        w.begin("refresh");
        check(w.receive(TAG+"dispatch=0 off") && w.off);
        w.timeout();
        check(!w.receive(GRID) && !w.busy() && w.error!=null);
        var legacy=new Workshop(0,false);
        check(legacy.begin("refresh").equals(List.of("grid 0","line 0")));
        check(!legacy.receive(ROUTE) && legacy.receive(LINE) && legacy.receive(GRID));
        rejects(()->legacy.begin("split"));
        rejects(()->legacy.begin("collect"));
        System.out.println("Workshop protocol checks="+cases);
    }
}

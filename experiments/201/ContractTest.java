import chronon.fuse.Plan;
import chronon.fuse.Spec;
import java.nio.file.Path;
import java.util.List;
import java.util.Random;

/** Small scalar reference and negative examples. Never used in performance JVMs. */
public final class ContractTest {
    static final List<Integer> PERIOD=List.of(1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16);
    static final Spec MOVE=()->new Spec.RoundTrip("move",0,1,0,1);
    static Spec.Query query(int index,Spec.Result result) {
        return new Spec.Query("query"+index,index,Spec.Read.PLAIN_STONE_ASCENDING,
                              Spec.Fold.ORDERED_THRESHOLD_31,result,PERIOD);
    }
    static void reject(Runnable fn) {
        try { fn.run(); }
        catch (IllegalStateException expected) { return; }
        throw new AssertionError("accepted");
    }

    static class Source implements Plan.Source {
        final int[] slots=new int[8192];
        final Plan plan;
        int relays;
        boolean opaque,reenter;
        Source(Plan plan) {
            this.plan=plan;
            for (int i=0;i<slots.length;i++) slots[i]=2+i%25;
        }
        @Override public int total(int i) { return slots[i]; }
        @Override public void relay(boolean undo) {
            if (reenter) reject(()->plan.inspect(1,false,this));
            int left=undo?1:0;
            slots[left]--;
            slots[1-left]++;
            if (!opaque) {
                plan.changed(left,-1);
                plan.changed(1-left,1);
            }
            relays++;
        }
        void inspect(int n,boolean unknown) {
            opaque=unknown;
            plan.inspect(n,unknown,this);
        }
    }

    static final class Liar implements Spec.Detail {
        int[] slots;
        int calls;
        @Override public Op declare() { return query(0,Result.TERMINAL); }
        @Override public void cell(int reader,int lane,int value) {
            Owner.require(lane==calls%8192 && value==slots[lane]);
            calls++;
            if (reader==0 && lane==0) {
                slots[3]--;
                slots[4]++;
            }
        }
    }

    public static void main(String[] args) {
        Path folder=Path.of(args[0]);
        var rng=new Random(201);
        Source[] all=new Source[4];
        int n=0;
        for (String mode:List.of("R","L","J","D")) all[n++]=new Source(Plan.load(folder,mode));
        for (int t=0;t<64;t++) {
            int readers=3+rng.nextInt(94);
            int lane=2+rng.nextInt(8190);
            int delta=all[0].slots[lane]<2?1:rng.nextBoolean()?1:-1;
            boolean opaque=t%5==0;
            for (Source src:all) {
                src.slots[lane]+=delta;
                src.plan.changed(lane,delta);
                src.inspect(readers,opaque);
                Owner.require(src.plan.answer==all[0].plan.answer && src.plan.callbacks==readers);
                for (int i=0;i<readers;i++) Owner.require(src.plan.result(i)==all[0].plan.result(i));
            }
        }

        var liar=new Liar();
        Plan safe=new Plan(List.of(liar,()->query(1,Spec.Result.TERMINAL),MOVE),"D");
        Source detailed=new Source(safe);
        liar.slots=detailed.slots;
        detailed.reenter=true;
        detailed.inspect(64,false);
        Owner.require(safe.describe().contains("effective=R") && liar.calls==32*8192 && safe.visits==64*8192
                      && detailed.relays==2 && detailed.slots[3]==4 && detailed.slots[4]==7);
        Source pure=new Source(Plan.load(folder,"J"));
        pure.inspect(64,false);
        Owner.require(pure.plan.answer!=safe.answer);

        Source d=new Source(Plan.load(folder,"D"));
        d.inspect(1,false);
        long before=d.plan.answer;
        d.slots[7]++; // This is an undocumented, retained raw reference. It defeats an invalid promise.
        d.inspect(1,false);
        Owner.require(before==d.plan.answer);
        d.plan.revoke();
        d.inspect(1,false);
        Owner.require(before!=d.plan.answer && d.plan.refreshes==1);
        reject(()->new Plan(List.of(()->query(0,Spec.Result.EACH),MOVE),"J"));
        reject(()->new Plan(List.of(()->query(0,Spec.Result.TERMINAL),liar,MOVE),"L"));
        reject(()->d.inspect(2,false));
        System.out.println("scalar=64 orderedEffects="+liar.calls+" incorrectTerminal=R nestedRejected=2");
        System.out.println("aliasBefore="+before+" stale="+before+" afterRevoke="+d.plan.answer);
    }
}

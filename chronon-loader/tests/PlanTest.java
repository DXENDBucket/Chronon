package chronon.host;

import java.util.List;
import java.util.Set;
import static chronon.host.Engine.Entry;

public final class PlanTest {
    private static void reject(List<Entry> entries,String why) {
        try { Engine.order(entries); }
        catch (IllegalArgumentException e) {
            if (e.getMessage().contains(why)) return;
            throw e;
        }
        throw new AssertionError("not rejected "+why);
    }

    public static void main(String[] args) {
        var a=new Entry("alpha",Set.of(),null);
        var b=new Entry("beta",Set.of("relay"),null);
        var c=new Entry("relay",Set.of("alpha"),null);
        if (!Engine.order(List.of(b,c,a)).equals(List.of(a,c,b))) throw new AssertionError("plan");
        reject(List.of(a,a),"duplicate");
        reject(List.of(a,b),"requires");
        reject(List.of(new Entry("alpha",Set.of("beta"),null),c,b),"cyclic");
        System.out.println("Chronon plan OK");
    }
}

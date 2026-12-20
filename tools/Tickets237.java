import it.unimi.dsi.fastutil.longs.LongOpenHashSet;
import it.unimi.dsi.fastutil.longs.LongSets;
import it.unimi.dsi.fastutil.longs.LongConsumer;

import java.util.Arrays;

/** Same collection and construction order as ForcedChunksSavedData and ForceLoadCommand. */
public class Tickets237 {
    static void replay(boolean restored,boolean copy) {
        var set=restored?new LongOpenHashSet(new long[0]):new LongOpenHashSet();
        set.add(32);
        set.add(33);
        var view=LongSets.unmodifiable(set);
        LongConsumer delete=k->set.remove(k);
        if(copy) for(long key:view.toLongArray()) delete.accept(key);
        else view.forEach(delete);
        System.out.println("restored="+restored+" copy="+copy+" left="+Arrays.toString(set.toLongArray()));
        if(copy && !set.isEmpty()) throw new AssertionError();
        if(restored && !copy && !(set.size()==1 && set.contains(33))) throw new AssertionError();
    }
    public static void main(String[] args) {
        replay(false,false);
        replay(true,false);
        replay(true,true);
    }
}

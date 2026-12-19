package chronon.fuse;

import java.util.List;

/** Small typed instruction set. A terminal query is data, never a pledge about arbitrary Java. */
public interface Spec {
    enum Read { PLAIN_STONE_ASCENDING }
    enum Fold { ORDERED_THRESHOLD_31 }
    enum Result { TERMINAL, EACH }
    sealed interface Op permits Query,RoundTrip { String id(); }
    record Query(String id,int order,Read read,Fold fold,Result result,List<Integer> thresholds) implements Op {
        public Query { thresholds=List.copyOf(thresholds); }
    }
    // An ordered transfer of one item from output 0 to 1, and its inverse.
    record RoundTrip(String id,int from,int to,int afterReader,int restoreAfter) implements Op {}
    Op declare();

    /** A provider implementing this interface is always an ordered callback, even if it says otherwise. */
    interface Detail extends Spec {
        void cell(int reader,int lane,int value);
    }
}

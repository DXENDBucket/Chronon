package mods;

import chronon.fuse.Spec;
import java.util.List;

public final class Watch implements Spec {
    public Op declare() {
        return new Query("watch",2,Read.PLAIN_STONE_ASCENDING,Fold.ORDERED_THRESHOLD_31,
                         Result.TERMINAL,List.of(1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16));
    }
}

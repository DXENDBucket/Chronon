package mods;

import chronon.fuse.Spec;

public final class Transfer implements Spec {
    public Op declare() { return new RoundTrip("transfer",0,1,0,1); }
}

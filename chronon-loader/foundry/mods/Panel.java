package example;

import chronon.live.Module;

public final class Panel implements Module {
    public void install(Plan p) {
        p.observe((port,tick,id,before,sent,taken,after)->{
            if (after!=before+(taken==1?1:0)-(sent==1?1:0) || (sent==-1)!=(taken==-1))
                throw new IllegalStateException("port balance "+port);
        });
    }
}

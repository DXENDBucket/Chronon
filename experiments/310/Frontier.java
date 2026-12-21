package chronon.live;

/** The isolated route has one traveller. A change of listener invalidates the experiment. */
public final class Frontier {
    static final Prefix progress=new Prefix();
    static Object link;
    static void issued(Object channel,int id) {
        if(link==null){link=channel;progress.reset(channel);}
        if(channel!=link || Thread.currentThread()!=PlayerWait.main)throw new IllegalStateException("connection");
        progress.issue(channel,id);
        if(progress.unknown()<0)throw new IllegalStateException("position id");
    }
    public static void received(Object channel,int id){
        if(channel!=link || Thread.currentThread()!=PlayerWait.main)return;
        progress.receipt(channel,id);
        Visit.event("receipt",id,progress.count(),progress.frontier(),progress.unknown());
    }
    static void centre(){
        if(link==null || Thread.currentThread()!=PlayerWait.main)throw new IllegalStateException("no owner");
        progress.centre();
    }
    static void sample(int sender){
        Visit.event("frontier",sender,progress.count(),progress.frontier(),progress.unknown());
    }
}

package chronon.live;

/** Per-connection read-only upper bound. Only the experiment's monotone, non-wrapping ids. */
public final class Prefix {
    private final int[] through=new int[64];
    private Object owner;
    private int sent,issued,accepted,covered;
    private boolean failed;

    public void reset(Object channel) {
        if(channel==null || channel==owner)throw new IllegalArgumentException("new connection required");
        owner=channel;
        sent=issued=accepted=covered=0;
        failed=false;
    }
    public void centre(){sent++;}
    public void issue(Object channel,int id) {
        if(owner!=channel || id<=issued || id<=0 || (issued>0 && id!=issued+1)){failed=true;return;}
        if(issued==0)accepted=id-1;
        issued=id;
        through[id&63]=sent;
    }
    public void receipt(Object channel,int id) {
        if(channel!=owner || failed || id<=accepted || id>issued || issued-id>=64)return;
        accepted=id;
        covered=through[id&63];
    }
    public int unknown(){return failed?-1:sent-covered;}
    public int frontier(){return covered;}
    public int count(){return sent;}
}

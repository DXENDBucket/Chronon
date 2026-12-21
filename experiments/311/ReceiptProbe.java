package chronon.live;

/** Pure state, serialized by its connection owner. No access to movement or interaction state. */
public final class ReceiptProbe {
    private final Object channel;
    private int covered,pending;
    public ReceiptProbe(Object channel){
        if(channel==null)throw new IllegalArgumentException();
        this.channel=channel;
    }
    public int request(int sent,int raw){
        if(pending!=0 || sent<=Math.max(raw,covered) || sent>=0x1000000)return 0;
        return pending=sent;
    }
    public boolean reply(Object source,int id){
        if(source!=channel || pending==0 || id!=pending)return false;
        covered=pending;
        pending=0;
        return true;
    }
    public int covered(){return covered;}
    public int pending(){return pending;}
}

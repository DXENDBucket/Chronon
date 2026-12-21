package chronon.live;

/** The private test channel reserves tokens 0x63xxxxxx. Never send from a locked section. */
public final class Marker {
    static final int BASE=0x63000000;
    static ReceiptProbe state;
    static synchronized int prepare(Object listener,int sender){
        if(state==null)state=new ReceiptProbe(listener);
        int raw=Frontier.progress.frontier(),sent=Frontier.progress.count();
        int id=state.request(sent,raw);
        if(id>0)Visit.event("markSent",id,sender,raw,0);
        return id;
    }
    static void finish(int sender) {
        Object listener=Frontier.link;
        if(listener==null)return;
        int id=prepare(listener,sender);
        if(id==0)return;
        long start=System.nanoTime();
        try{
            Object packet=Class.forName("zr").getConstructor(int.class).newInstance(BASE+id);
            listener.getClass().getMethod("b",Class.forName("zg")).invoke(listener,packet);
        }catch(ReflectiveOperationException e){throw new IllegalStateException(e);}
        Visit.event("markCost",id,System.nanoTime()-start,0,0);
    }
    public static synchronized void reply(Object source,int token){
        if((token&0xff000000)!=BASE || state==null)return;
        int id=token-BASE;
        if(state.reply(source,id))Visit.event("markReply",id,0,0,0);
    }
    static synchronized void read(int sender){
        int known=state==null?0:state.covered();
        int raw=Frontier.progress.frontier();
        Visit.event("combined",sender,known,state==null?0:state.pending(),
                    Frontier.progress.count()-Math.max(raw,known));
    }
}

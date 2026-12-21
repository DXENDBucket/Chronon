package chronon.live;

public final class ReceiptProbeCheck {
    static void require(boolean ok){if(!ok)throw new AssertionError();}
    public static void main(String[] args){
        Object a=new Object(),b=new Object();
        ReceiptProbe p=new ReceiptProbe(a);
        require(p.request(3,3)==0);
        require(p.request(4,3)==4 && p.request(6,3)==0);
        require(!p.reply(b,4) && !p.reply(a,6) && !p.reply(a,0));
        require(p.covered()==0 && p.pending()==4);
        require(p.reply(a,4) && !p.reply(a,4));
        require(p.request(6,6)==0 && p.request(6,3)==6);
        require(!p.reply(a,4) && p.reply(a,6));
        require(p.covered()==6 && p.request(6,4)==0);
        ReceiptProbe next=new ReceiptProbe(b);
        require(next.request(6,0)==6 && !next.reply(a,6));
        for(int i=7;i<100000;i++)require(next.request(i,0)==0);
        require(next.covered()==0 && next.pending()==6);
        require(next.reply(b,6) && next.request(0x1000000,0)==0);
        System.out.println("superseded, duplicate, stale, reconnect, lost, exhausted token range");
    }
}

package chronon.live;

public final class PrefixCheck {
    static int cases;
    static void require(boolean ok){if(!ok)throw new AssertionError();}
    static void replay(int value,int depth) {
        Prefix p=new Prefix();
        Object link=new Object(),other=new Object();
        p.reset(link);
        int n=0,confirmed=0,k=0;
        int[] sent=new int[depth+1];
        for(int i=0;i<depth;i++,value/=6){
            int step=value%6;
            switch(step){
                case 0 -> { p.centre();n++; }
                case 1 -> { p.issue(link,5+(++k));sent[k]=n; }
                case 2,3 -> {
                    int id=step==2?k:k-1;
                    p.receipt(link,id+5);
                    if(id>0)confirmed=Math.max(confirmed,sent[id]);
                }
                case 4 -> p.receipt(link,k+6);
                case 5 -> p.receipt(other,k+5);
            }
            require(p.count()==n && p.frontier()==confirmed && p.unknown()==n-confirmed);
        }
        cases++;
    }
    public static void main(String[] args){
        for(int i=0;i<279936;i++)replay(i,7);
        Prefix p=new Prefix();
        Object old=new Object(),next=new Object();
        p.reset(old);
        p.centre();
        p.issue(old,1);
        p.reset(next);
        p.centre();p.issue(next,1);
        p.receipt(old,1);
        require(p.unknown()==1);
        for(int i=2;i<=65;i++){p.centre();p.issue(next,i);}
        p.receipt(next,1);
        require(p.unknown()==65);
        p.receipt(next,2);
        require(p.unknown()==63);
        p.receipt(next,65);p.centre();p.receipt(next,65);
        require(p.unknown()==1);
        p.issue(next,67);
        require(p.unknown()==-1);
        p.reset(new Object());
        p.issue(next,68);
        require(p.unknown()==-1);
        p.reset(old);
        p.issue(old,Integer.MAX_VALUE);p.issue(old,1);
        require(p.unknown()==-1);
        System.out.println(cases+" histories, wrong listener, duplicate, late, overwritten, missed and wrapped ids");
    }
}

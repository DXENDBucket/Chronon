package chronon.live;

import static chronon.live.Ledger.require;

/** Port IDs give the dispatch order. Disconnecting drops the binding only. */
final class Layout {
    static final int MAX=Ledger.LIMIT, EDGE=29_999_900, MAGIC=0x43480702;
    static final int IN=1, OUT=2, BOTH=3;
    record Dock(int x,int y,int z,int line,int mode) {
        Dock(int x,int y,int z,int line) { this(x,y,z,line,BOTH); }
        Dock {
            require(x>=-EDGE && x<=EDGE && z>=-EDGE && z<=EDGE && y>=-64 && y<=319);
            require(mode>=IN && mode<=BOTH);
            require(line>=0 && line<Ledger.LIMIT);
        }
        String position() { return x+","+y+","+z; }
    }
    private final Dock[] slots=new Dock[MAX];
    private int count;
    int count() { return count; }
    Dock dock(int p) { return slots[p]; }
    boolean available(int p,Dock d) {
        if(slots[p]!=null) return false;
        for(var q:slots) {
            if(q!=null && d.y==q.y && d.z==q.z && Math.abs(d.x-q.x)<=2) return false;
        }
        return true;
    }
    void attach(int p,Dock d) {
        require(d!=null && available(p,d));
        slots[p]=d;
        count++;
    }
    void detach(int p) {
        require(slots[p]!=null);
        slots[p]=null;
        count--;
    }
    void route(int p,int line) {
        var d=slots[p];
        require(d!=null);
        slots[p]=new Dock(d.x,d.y,d.z,line,d.mode);
    }
    void mode(int p,int mode) {
        var d=slots[p];
        require(d!=null);
        slots[p]=new Dock(d.x,d.y,d.z,d.line,mode);
    }
    int[] image() {
        int[] v=new int[3+count*6];
        v[0]=MAGIC;
        v[1]=count;
        int n=2;
        for(int i=0;i<MAX;i++) {
            var d=slots[i];
            if(d==null) continue;
            v[n++]=i; v[n++]=d.x; v[n++]=d.y; v[n++]=d.z; v[n++]=d.line; v[n++]=d.mode;
        }
        v[n]=Ledger.checksum(v);
        return v;
    }
    static Layout restore(int[] v) {
        require(v.length>=3 && v[0]==MAGIC && v[1]>=0 && v[1]<=MAX &&
                v.length==3+6*v[1] && v[v.length-1]==Ledger.checksum(v));
        var l=new Layout();
        int last=-1;
        for(int i=2;i<v.length-1;i+=6) {
            int p=v[i];
            require(p>last && p<MAX);
            l.attach(p,new Dock(v[i+1],v[i+2],v[i+3],v[i+4],v[i+5]));
            last=p;
        }
        return l;
    }
}

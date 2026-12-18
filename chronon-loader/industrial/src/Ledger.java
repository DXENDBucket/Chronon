package chronon.live;

import java.util.*;
import java.util.zip.CRC32C;

/**
 * Sparse factory. Every wave moves paid material across at most one edge.
 * Physical tokens: 1 cobblestone, 2 cobbled deepslate, 3 coal.
 * Kiln and mill slots retain the original material code until final dispatch.
 */
final class Ledger {
    static final int LIMIT=100_000_000, CAP=16, MAGIC=0x43480501;
    static final int COAL=3;
    final int[] routes={0,1,2,3};
    private final NavigableMap<Integer,Line> lines=new TreeMap<>();
    private final NavigableSet<Integer> due=new TreeSet<>();
    private final long[] totals=new long[5]; // in 1, in 2, coal, out 1, out 2
    static void require(boolean ok) {
        if (!ok) throw new IllegalStateException("invalid factory transaction");
    }

    private static final class Line {
        int coal,a,b,kiln,mill,x,y;
        int stone() { return a+x+(kiln==1?1:0)+(mill==1?1:0); }
        int slate() { return b+y+(kiln==2?1:0)+(mill==2?1:0); }
        int held() { return coal+stone()+slate(); }
        boolean active() { return kiln!=0 || mill!=0 || (coal>0 && a+b>0); }
        void advance() {
            if(mill==1) x++; else if(mill==2) y++;
            mill=kiln;
            kiln=0;
            if(coal>0 && a+b>0) {
                coal--;
                if(a>0) { kiln=1; a--; } else { kiln=2; b--; }
            }
        }
    }

    int records() { return lines.size(); }
    int active() { return due.size(); }
    String counters() { return "in="+totals[0]+","+totals[1]+","+totals[2]+" out="+totals[3]+","+totals[4]; }
    int held(int id) { var l=lines.get(id); return l==null?0:l.held(); }
    String state(int id) {
        var l=lines.get(id);
        return l==null?"0,0,0,0,0,0,0":l.coal+","+l.a+","+l.b+","+l.kiln+","+l.mill+","+l.x+","+l.y;
    }
    void route(int port,int id) {
        routes[Objects.checkIndex(port,routes.length)]=Objects.checkIndex(id,LIMIT);
    }
    int advance() {
        int changed=due.size();
        for(var it=due.iterator();it.hasNext();) {
            var l=lines.get(it.next());
            l.advance();
            if(!l.active()) it.remove();
        }
        return changed;
    }
    boolean accepts(int id,int kind) {
        require(kind>=1 && kind<=COAL && id>=0 && id<LIMIT);
        var l=lines.get(id);
        return totals[kind-1]<Long.MAX_VALUE && (l==null ||
            (kind==COAL?l.coal:l.stone()+l.slate())<CAP);
    }
    void take(int id,int kind) {
        require(accepts(id,kind));
        var l=lines.computeIfAbsent(id,k->new Line());
        if(kind==COAL) l.coal++;
        else if(kind==1) l.a++;
        else l.b++;
        totals[kind-1]++;
        if(l.active()) due.add(id);
    }
    int next(int id) {
        var l=lines.get(id);
        return l==null?0:l.x>0?1:l.y>0?2:0;
    }
    void give(int id,int kind) {
        require(kind!=0 && kind==next(id));
        var l=lines.get(id);
        if(kind==1) l.x--; else l.y--;
        totals[kind+2]=Math.incrementExact(totals[kind+2]);
        if(l.held()==0) lines.remove(id);
    }
    static int checksum(int[] v) {
        CRC32C crc=new CRC32C();
        for(int i=0;i<v.length-1;i++) {
            for(int bit=24;bit>=0;bit-=8) crc.update(v[i]>>>bit);
        }
        return (int)crc.getValue();
    }
    int[] image() {
        int[] v=new int[17+8*lines.size()];
        v[0]=MAGIC;
        v[1]=lines.size();
        int i=2;
        for(long n:totals) { v[i++]=(int)(n>>>32); v[i++]=(int)n; }
        for(int r:routes) v[i++]=r;
        for(var entry:lines.entrySet()) {
            var l=entry.getValue();
            v[i++]=entry.getKey(); v[i++]=l.coal; v[i++]=l.a; v[i++]=l.b;
            v[i++]=l.kiln; v[i++]=l.mill; v[i++]=l.x; v[i++]=l.y;
        }
        v[i]=checksum(v);
        return v;
    }
    static Ledger restore(int[] v) {
        require(v.length>=17 && v[0]==MAGIC && v[1]>=0 && v[1]<=LIMIT && v.length==17+8*v[1] &&
            v[v.length-1]==checksum(v));
        var b=new Ledger();
        int i=2;
        for(int k=0;k<b.totals.length;k++) {
            long total=((long)v[i++]<<32)|Integer.toUnsignedLong(v[i++]);
            require(total>=0);
            b.totals[k]=total;
        }
        for(int p=0;p<b.routes.length;p++) b.route(p,v[i++]);
        long stone=0,slate=0,coal=0;
        int last=-1;
        for(int k=0;k<v[1];k++) {
            int id=v[i++];
            require(id>last && id<LIMIT);
            last=id;
            for(int j=i;j<i+7;j++) require(v[j]>=0 && v[j]<=CAP);
            var l=new Line();
            l.coal=v[i++]; l.a=v[i++]; l.b=v[i++]; l.kiln=v[i++]; l.mill=v[i++]; l.x=v[i++]; l.y=v[i++];
            require(l.kiln<=2 && l.mill<=2 && l.held()>0 && l.stone()+l.slate()<=CAP);
            b.lines.put(id,l);
            if(l.active()) b.due.add(id);
            stone+=l.stone(); slate+=l.slate();
            coal+=l.held()-l.a-l.b;
        }
        require(b.totals[0]-b.totals[3]==stone && b.totals[1]-b.totals[4]==slate &&
            b.totals[2]>=b.totals[3] && b.totals[2]-b.totals[3]-b.totals[4]==coal);
        return b;
    }
}

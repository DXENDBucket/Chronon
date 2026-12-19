package chronon.live;

import java.util.*;
import java.util.zip.CRC32C;

/**
 * Sparse factory. Every wave moves paid material across at most one edge.
 * Physical tokens: 1 cobblestone, 2 cobbled deepslate, 3 coal.
 * Kiln and mill slots retain the original material code until final dispatch.
 */
final class Ledger {
    static final int LIMIT=1024, CAP=16, MAGIC=0x43480701;
    static final int COAL=3;
    private final NavigableMap<Integer,Line> lines=new TreeMap<>();
    final Power grid;
    Ledger() { this(new Power()); }
    private Ledger(Power power) { grid=power; }
    private final long[] totals=new long[5]; // in 1, in 2, coal, out 1, out 2
    static void require(boolean ok) {
        if (!ok) throw new IllegalStateException("invalid factory transaction");
    }

    private static final class Line {
        int coal,a,b,kiln,mill,x,y;
        int stone() { return a+x+(kiln==1?1:0)+(mill==1?1:0); }
        int slate() { return b+y+(kiln==2?1:0)+(mill==2?1:0); }
        int held() { return coal+stone()+slate(); }
        boolean active() { return kiln!=0 || mill!=0 || a+b>0 || coal>0; }
    }

    long completed(int kind) { return totals[kind+2]; }
    int records() { return lines.size(); }
    int active() {
        int n=0;
        for(var l:lines.values()) if(l.active()) n++;
        return n;
    }
    String counters() { return "in="+totals[0]+","+totals[1]+","+totals[2]+" out="+totals[3]+","+totals[4]; }
    int held(int id) { var l=lines.get(id); return l==null?0:l.held(); }
    String state(int id) {
        var l=lines.get(id);
        return l==null?"0,0,0,0,0,0,0":l.coal+","+l.a+","+l.b+","+l.kiln+","+l.mill+","+l.x+","+l.y;
    }
    // A single wave snapshots copper connectivity. Generate first, then allocate in line order.
    // Physical port callbacks run later and independently recheck their actual redstone.
    int advance(long time,boolean trace,Power.Links links,Module.Source source,Module.Recipe recipe) {
        int changes=0;
        for(var e:lines.entrySet()) {
            int i=e.getKey();
            var l=e.getValue();
            if(l.coal>0 && links.connected(i,i) && grid.generate(i)) {
                l.coal--;
                changes++;
                if(trace) System.out.println("LIVE burn="+time+","+i+","+l.coal+","+grid.charge[i]);
            }
        }
        for(var it=lines.entrySet().iterator();it.hasNext();) {
            var e=it.next();
            var l=e.getValue();
            if(l.held()==0) { it.remove(); continue; }
            int i=e.getKey();
            if(l.a+l.b+l.kiln+l.mill==0 || !links.connected(i,i)) continue;
            int finished=l.mill;
            if(l.mill==1) l.x++; else if(l.mill==2) l.y++;
            l.mill=0;
            int mill=-1,kiln=-1;
            if(l.kiln!=0 && (mill=grid.draw(i,1,links,source))>=0) {
                l.mill=l.kiln;
                l.kiln=0;
            }
            int kind=0;
            if(l.kiln==0 && l.a+l.b>0) {
                int mode=grid.mode[i];
                kind=recipe.pick(mode,l.a,l.b);
                require(kind==(l.a>0 && (mode==0 || mode==1)?1:l.b>0 && (mode==0 || mode==2)?2:0));
                if(kind!=0 && (kiln=grid.draw(i,3,links,source))>=0) {
                    l.kiln=kind;
                    if(kind==1) l.a--; else l.b--;
                }
            }
            if(finished!=0 || mill>=0 || kiln>=0) changes++;
            if(trace) System.out.println("LIVE motor="+time+","+i+","+finished+","+mill+","+kind+","+kiln+","+state(i));
        }
        return changes;
    }
    boolean accepts(int id,int kind) {
        require(kind>=1 && kind<=COAL && id>=0 && id<LIMIT);
        var l=lines.get(id);
        return totals[kind-1]<Long.MAX_VALUE/4 && (l==null ||
            (kind==COAL?l.coal:l.stone()+l.slate())<CAP);
    }
    void take(int id,int kind) {
        require(accepts(id,kind));
        var l=lines.computeIfAbsent(id,k->new Line());
        if(kind==COAL) l.coal++;
        else if(kind==1) l.a++;
        else l.b++;
        totals[kind-1]++;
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
        int[] v=new int[13+8*lines.size()];
        v[0]=MAGIC;
        v[1]=lines.size();
        int i=2;
        for(long n:totals) { v[i++]=(int)(n>>>32); v[i++]=(int)n; }
        for(var entry:lines.entrySet()) {
            var l=entry.getValue();
            v[i++]=entry.getKey(); v[i++]=l.coal; v[i++]=l.a; v[i++]=l.b;
            v[i++]=l.kiln; v[i++]=l.mill; v[i++]=l.x; v[i++]=l.y;
        }
        v[i]=checksum(v);
        return v;
    }
    static Ledger restore(int[] v,int[] power) {
        require(v.length>=13 && v[0]==MAGIC && v[1]>=0 && v[1]<=LIMIT && v.length==13+8*v[1] &&
            v[v.length-1]==checksum(v));
        var b=new Ledger(Power.restore(power));
        int i=2;
        for(int k=0;k<b.totals.length;k++) {
            long total=((long)v[i++]<<32)|Integer.toUnsignedLong(v[i++]);
            require(total>=0 && total<=Long.MAX_VALUE/4);
            b.totals[k]=total;
        }
        long stone=0,slate=0,coal=0,kilns=0,processed=0;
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
            stone+=l.stone(); slate+=l.slate();
            coal+=l.coal;
            kilns+=l.kiln==0?0:1;
            processed+=(l.mill==0?0:1)+l.x+l.y;
        }
        require(b.totals[0]-b.totals[3]==stone && b.totals[1]-b.totals[4]==slate &&
            b.totals[2]-b.grid.burned==coal && b.grid.lit-b.grid.cut==kilns &&
            b.grid.cut-b.totals[3]-b.totals[4]==processed);
        return b;
    }
}

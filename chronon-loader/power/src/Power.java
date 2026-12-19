package chronon.live;

import static chronon.live.Ledger.*;

/** Charged fuel has left inventory. A draw pays for one stage, never for an entire line. */
final class Power {
    static final int MAGIC=0x43480904, CAPACITY=16;
    static final String[] MODES={"auto","stone","slate","pause"};
    final int[] main=new int[LIMIT],backup=new int[LIMIT],mode=new int[LIMIT],charge=new int[LIMIT];
    long burned,lit,cut;
    interface Links { boolean connected(int from,int to); }

    Power() {
        for(int i=0;i<LIMIT;i++) main[i]=backup[i]=i;
    }
    String details(int i) {
        return "grid="+i+" recipe="+MODES[mode[i]]+" charge="+charge[i]+"/16 supply="+
            main[i]+"("+charge[main[i]]+")/"+backup[i]+"("+charge[backup[i]]+")";
    }
    long stored() { return 4*burned-3*lit-cut; }
    String counters() { return "fuelBurned="+burned+" kiln="+lit+" mill="+cut+" stored="+stored(); }
    boolean generate(int i) {
        if(charge[i]>CAPACITY-4) return false;
        charge[i]+=4;
        burned++;
        return true;
    }
    private int available(int i,int source,Links links) {
        return charge[source]>0 && links.connected(i,source)?charge[source]:0;
    }
    int draw(int i,int cost,Links links,Module.Source policy) {
        int a=available(i,main[i],links);
        int b=a>=cost || main[i]==backup[i]?0:available(i,backup[i],links);
        int pick=policy.pick(cost,a,b);
        require(pick==(a>=cost?1:b>=cost?2:0));
        if(pick==0) return -1;
        int source=pick==1?main[i]:backup[i];
        charge[source]-=cost;
        if(cost==3) lit++; else cut++;
        return source;
    }
    private boolean present(int i) {
        return main[i]!=i || backup[i]!=i || mode[i]!=0 || charge[i]!=0;
    }
    int[] image() {
        int n=0;
        for(int i=0;i<LIMIT;i++) if(present(i)) n++;
        int[] v=new int[9+5*n];
        v[0]=MAGIC;
        v[1]=n;
        int k=2;
        for(long count:new long[]{burned,lit,cut}) {
            v[k++]=(int)(count>>>32);
            v[k++]=(int)count;
        }
        for(int i=0;i<LIMIT;i++) if(present(i)) {
            v[k++]=i; v[k++]=main[i]; v[k++]=backup[i]; v[k++]=mode[i]; v[k++]=charge[i];
        }
        v[k]=checksum(v);
        return v;
    }
    private static long number(int[] v,int i) {
        long n=((long)v[i]<<32)|Integer.toUnsignedLong(v[i+1]);
        require(n>=0);
        return n;
    }
    static Power restore(int[] v) {
        require(v.length>=9 && v[0]==MAGIC && v[1]>=0 && v[1]<=LIMIT && v.length==9+5*v[1] &&
                v[v.length-1]==checksum(v));
        var p=new Power();
        p.burned=number(v,2);
        p.lit=number(v,4);
        p.cut=number(v,6);
        require(p.burned<=Long.MAX_VALUE/4 && p.lit<=Long.MAX_VALUE/3 && p.cut<=p.lit);
        int last=-1,sum=0;
        for(int k=8;k<v.length-1;) {
            int i=v[k++];
            require(i>last && i<LIMIT);
            last=i;
            int a=p.main[i]=v[k++],b=p.backup[i]=v[k++],m=p.mode[i]=v[k++],c=p.charge[i]=v[k++];
            require(a>=0 && a<LIMIT && b>=0 && b<LIMIT && m>=0 && m<MODES.length &&
                    c>=0 && c<=CAPACITY && p.present(i));
            sum+=c;
        }
        require(p.stored()==sum);
        return p;
    }
}

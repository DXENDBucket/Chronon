package chronon.live;

import java.util.Arrays;

/**
 * A snapshot of the face-connected waxed copper below registered cores.
 * Rebuilt before each wave. Probe one coordinate once even at junctions.
 * Never stores references into the game. Retains allocated buffers between scans.
 */
final class Trunks {
    interface Reader { boolean cable(int x,int y,int z); }

    static final int LIMIT=65_536;
    private long[] keys=new long[1024], pending=new long[256];
    private int[] color=new int[keys.length],stamp=new int[keys.length];
    private final int[] roots=new int[Layout.MAX];
    private int epoch,tail;
    int cells,probes,components;
    boolean overflow;

    int network(int port) { return overflow?0:roots[port]; }
    boolean linked(int a,int b) {
        return !overflow && roots[a]>0 && roots[a]==roots[b];
    }
    private static long pack(int x,int y,int z) {
        return ((long)x<<38)|((z & 0x3ffffffL)<<12)|(y&4095);
    }
    private int locate(long key) {
        long x=(key^(key>>>33))*0xff51afd7ed558ccdL;
        int mask=keys.length-1;
        int i=(int)(x^(x>>>33))&mask;
        while(stamp[i]==epoch && keys[i]!=key) i=(i+1)&mask;
        return i;
    }
    private void grow() {
        var oldKeys=keys;
        var oldColor=color;
        var oldStamp=stamp;
        keys=new long[oldKeys.length*2];
        color=new int[keys.length];
        stamp=new int[keys.length];
        for(int j=0;j<oldKeys.length;j++) {
            if(oldStamp[j]!=epoch) continue;
            int i=locate(oldKeys[j]);
            keys[i]=oldKeys[j];
            color[i]=oldColor[j];
            stamp[i]=epoch;
        }
    }
    private int visit(Reader reader,int x,int y,int z,int id) {
        if(overflow || y< -64 || y>319 || x< -30_000_000 || x>=30_000_000 ||
           z< -30_000_000 || z>=30_000_000) return 0;
        long key=pack(x,y,z);
        if(2*probes>=keys.length) grow();
        int i=locate(key);
        if(stamp[i]==epoch) return color[i];
        probes++;
        stamp[i]=epoch;
        keys[i]=key;
        color[i]=0;
        if(!reader.cable(x,y,z)) return 0;
        if(cells==LIMIT) {
            // No partial traversal may grant remote access.
            overflow=true;
            return 0;
        }
        cells++;
        if(tail==pending.length) pending=Arrays.copyOf(pending,tail*2);
        pending[tail++]=key;
        return color[i]=id;
    }
    void scan(Layout layout,Reader reader) {
        if(++epoch==0) {
            Arrays.fill(stamp,0);
            epoch=1;
        }
        cells=probes=components=0;
        overflow=false;
        Arrays.fill(roots,0);
        for(int i=0;i<Layout.MAX && !overflow;i++) {
            var d=layout.dock(i);
            if(d==null) continue;
            tail=0;
            roots[i]=visit(reader,d.x(),d.y()-1,d.z(),components+1);
            if(tail==0) continue;
            components++;
            for(int head=0;head<tail && !overflow;head++) {
                long key=pending[head];
                int x=(int)(key>>38),y=(int)(key<<52>>52),z=(int)(key<<26>>38);
                visit(reader,x-1,y,z,components);
                visit(reader,x+1,y,z,components);
                visit(reader,x,y-1,z,components);
                visit(reader,x,y+1,z,components);
                visit(reader,x,y,z-1,components);
                visit(reader,x,y,z+1,components);
            }
        }
    }
}

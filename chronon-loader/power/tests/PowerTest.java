package chronon.live;

import static chronon.live.Ledger.require;

public final class PowerTest {
    static void step(Ledger l,Power.Links links) {
        l.advance(0,false,links,(cost,a,b)->a>=cost?1:b>=cost?2:0,
            (mode,a,b)->a>0 && (mode==0 || mode==1)?1:b>0 && (mode==0 || mode==2)?2:0);
    }
    static void reject(Ledger l,int index,int value) {
        var grid=l.grid.image();
        grid[index]=value;
        grid[grid.length-1]=Ledger.checksum(grid);
        try { Ledger.restore(l.image(),grid); throw new AssertionError("corrupt power accepted"); }
        catch(IllegalStateException ok) {}
    }
    static void reference() {
        // Full-scan reference, including blocked loads and idle generators.
        var rng=new java.util.Random(216);
        var l=new Ledger();
        int n=8;
        int[][] jobs=new int[n][7];
        int[] charge=new int[n],net=new int[n];
        for(int wave=0;wave<4096;wave++) {
            for(int i=0;i<n;i++) {
                net[i]=rng.nextInt(4);
                l.grid.main[i]=rng.nextInt(n);
                l.grid.backup[i]=rng.nextInt(n);
                l.grid.mode[i]=rng.nextInt(4);
                var q=jobs[i];
                int k=rng.nextInt(4);
                if(k!=0) {
                    int held=q[1]+q[2]+(q[3]==0?0:1)+(q[4]==0?0:1)+q[5]+q[6];
                    boolean ok=(k==3?q[0]:held)<16;
                    require(ok==l.accepts(i,k));
                    if(ok) { l.take(i,k); q[k%3]++; }
                }
                if(net[i]>0 && q[0]>0 && charge[i]<=12) { q[0]--; charge[i]+=4; }
            }
            step(l,(i,j)->net[i]!=0 && net[i]==net[j]);
            for(int i=0;i<n;i++) {
                if(net[i]==0) continue;
                var q=jobs[i];
                if(q[4]!=0) q[4+q[4]]++;
                q[4]=0;
                for(int k:new int[]{1,3}) {
                    int target=0;
                    if(k==1) target=q[3];
                    else if(q[3]==0) {
                        for(int j=1;j<=2;j++) if(q[j]>0 && (l.grid.mode[i]==0 || l.grid.mode[i]==j)) {
                            target=j; break;
                        }
                    }
                    if(target==0) continue;
                    for(int j:new int[]{l.grid.main[i],l.grid.backup[i]}) if(net[i]==net[j] && charge[j]>=k) {
                        charge[j]-=k;
                        if(k==1) { q[4]=target; q[3]=0; }
                        else { q[target]--; q[3]=target; }
                        break;
                    }
                }
            }
            l=Ledger.restore(l.image(),l.grid.image());
            for(int i=0;i<n;i++) {
                var q=jobs[i];
                require(l.grid.charge[i]==charge[i]);
                require(l.state(i).equals(q[0]+","+q[1]+","+q[2]+","+q[3]+","+q[4]+","+q[5]+","+q[6]));
                int k=q[5]>0?1:q[6]>0?2:0;
                if(k!=0 && rng.nextBoolean()) { l.give(i,k); q[k+4]--; }
            }
        }
    }
    public static void main(String[] args) {
        reference();
        var l=new Ledger();
        l.take(0,1); l.take(1,3); l.take(2,3);
        l.grid.main[0]=1;
        l.grid.backup[0]=2;
        step(l,(a,b)->true);
        require(l.grid.charge[1]==1 && l.grid.charge[2]==4 && l.grid.lit==1 && l.grid.cut==0);
        l=Ledger.restore(l.image(),l.grid.image());
        step(l,(a,b)->a==b);
        require(l.grid.cut==0);
        step(l,(a,b)->b!=1);
        require(l.grid.charge[2]==3 && l.grid.cut==1 && l.next(0)==0);
        step(l,(a,b)->true);
        require(l.next(0)==1);
        reject(l,0,0);
        reject(l,1,0);
        reject(l,3,1);
        reject(l,5,0);
        reject(l,7,0);
        reject(l,8,-1);
        reject(l,9,1024);
        reject(l,10,-1);
        reject(l,11,4);
        reject(l,12,17);
        reject(l,13,0);
        reject(l,17,0);
        System.out.println("Power transitions=32768 reloads=4096 rejected=12");
    }
}

package chronon.live;

import java.util.*;
import static chronon.live.Ledger.require;

/** A full scan oracle. Absolute due waves, with no sparse index or advance queue. */
public final class LedgerTest {
    record Job(int type,int finish) {}
    static class Model {
        int coal,a,b,x,y;
        List<Job> jobs=new ArrayList<>();
        void step(int wave) {
            while(!jobs.isEmpty() && jobs.getFirst().finish()==wave) {
                if(jobs.removeFirst().type()==1) x++; else y++;
            }
            if(coal>0 && a+b>0) {
                coal--;
                if(a>0) { jobs.add(new Job(1,wave+2)); a--; }
                else { jobs.add(new Job(2,wave+2)); b--; }
            }
        }
        int stage(int end) {
            for(var j:jobs) if(j.finish()==end) return j.type();
            return 0;
        }
        String state(int t) {
            return coal+","+a+","+b+","+stage(t+2)+","+stage(t+1)+","+x+","+y;
        }
    }
    static void reject(int[] image,int index,int change,boolean crc) {
        int[] v=image.clone();
        v[index]=change;
        if(crc) v[v.length-1]=Ledger.checksum(v);
        try { Ledger.restore(v); throw new AssertionError("bad snapshot accepted"); }
        catch(IllegalStateException | IndexOutOfBoundsException expected) {}
    }
    static void layout() {
        var table=new Layout();
        for(int i=0;i<1024;i++) table.attach(i,new Layout.Dock(3*i-70,-60,300,i));
        table.route(33,Ledger.LIMIT-1);
        table.mode(33,Layout.OUT);
        require(!table.available(33,new Layout.Dock(50,319,200,5)));
        table.detach(32);
        require(!table.available(32,new Layout.Dock(27,-60,300,0)));
        var copy=Layout.restore(table.image());
        require(copy.dock(33).mode()==Layout.OUT && copy.dock(32)==null && copy.dock(33).line()==Ledger.LIMIT-1 && copy.count()==1023);
        copy.attach(32,new Layout.Dock(-Layout.EDGE,-64,-Layout.EDGE,0));
        require(Layout.restore(copy.image()).dock(32).x()==-Layout.EDGE);
        for(int pos:new int[]{0,1,2,3,4,5,6,7,8}) {
            var v=copy.image();
            v[pos]=Integer.MAX_VALUE;
            v[v.length-1]=Ledger.checksum(v);
            try { Layout.restore(v); throw new AssertionError("bad binding"); }
            catch(IllegalStateException expected) {}
        }
        var v=copy.image();
        v[8]=v[2];
        v[v.length-1]=Ledger.checksum(v);
        try { Layout.restore(v); throw new AssertionError("duplicate"); }
        catch(IllegalStateException expected) {}
        for(int i=0;i<1024;i++) copy.detach(i);
        require(Layout.restore(copy.image()).count()==0);
    }
    record Cell(int x,int y,int z) {
        Cell step(int axis,int sign) {
            return new Cell(x+(axis==0?sign:0),y+(axis==1?sign:0),z+(axis==2?sign:0));
        }
    }
    static void topology() {
        var pipes=new Trunks();
        var layout=new Layout();
        for(int i=0;i<8;i++) layout.attach(i,new Layout.Dock(i*4-16,-2,0,i));
        var rng=new Random(202);
        var cable=new HashSet<Cell>();
        for(int trial=0;trial<128;trial++) {
            cable.clear();
            for(int x=-17;x<=16;x++) for(int z=-3;z<=3;z++) for(int y=-4;y<=1;y++) {
                if(rng.nextInt(100)<trial%71) cable.add(new Cell(x,y,z));
            }
            for(int i=0;i<8;i++) cable.add(new Cell(i*4-16,-3,0));
            var visited=new HashSet<Cell>();
            pipes.scan(layout,(x,y,z)->{
                var pos=new Cell(x,y,z);
                require(visited.add(pos));
                return cable.contains(pos);
            });
            require(pipes.probes==visited.size() && !pipes.overflow);
            for(int p=0;p<8;p++) {
                var pending=new ArrayDeque<Cell>();
                var seen=new HashSet<Cell>();
                pending.add(new Cell(p*4-16,-3,0));
                while(!pending.isEmpty()) {
                    var here=pending.remove();
                    if(!cable.contains(here) || !seen.add(here)) continue;
                    for(int k=0;k<3;k++) {
                        pending.add(here.step(k,1));
                        pending.add(here.step(k,-1));
                    }
                }
                for(int q=0;q<8;q++) require(pipes.linked(p,q)==seen.contains(new Cell(q*4-16,-3,0)));
            }
        }
        pipes.scan(layout,(x,y,z)->z==0 && y==-3 && x<Trunks.LIMIT-16 && x>=-16);
        require(pipes.cells==Trunks.LIMIT && !pipes.overflow && pipes.linked(0,7));
        pipes.scan(layout,(x,y,z)->z==0 && y==-3 && x<=Trunks.LIMIT-16 && x>=-16);
        require(pipes.overflow && !pipes.linked(0,7));
        pipes.scan(layout,(x,y,z)->z==0 && y==-3 && x>=-16 && x<=12 && x!=0);
        require(!pipes.overflow && pipes.components==2 && !pipes.linked(0,7));
    }
    public static void main(String[] args) {
        topology();
        layout();
        var l=new Ledger();
        int id=Ledger.LIMIT-1;
        for(int k=0;k<16;k++) l.take(id,1);
        require(!l.accepts(id,2) && l.advance()==0);
        l.take(id,3);
        var cold=l.image();
        l.advance();
        require(l.next(id)==0);
        l.advance();
        require(l.next(id)==0);
        l.advance();
        require(l.next(id)==1 && l.active()==0);
        require(Ledger.restore(cold).active()==1);
        reject(cold,0,0,true);
        reject(cold,1,0,true);
        reject(cold,12,Ledger.LIMIT,true);
        reject(cold,12,-1,true);
        reject(cold,13,2,true);
        reject(cold,14,15,true);
        reject(cold,16,3,true);
        reject(cold,15,1,false);
        var rng=new Random(188);
        var model=new Model[32];
        for(int i=0;i<model.length;i++) model[i]=new Model();
        l=new Ledger();
        int n=0;
        for(int wave=0;wave<4096;wave++) {
            l.advance();
            for(var m:model) m.step(wave);
            for(int port=0;port<4;port++) {
                int owner=rng.nextInt(32);
                if(rng.nextInt(4)==0) continue;
                var m=model[owner];
                int kind=m.x>0?1:m.y>0?2:0;
                require(l.next(owner)==kind);
                if(kind!=0 && rng.nextBoolean()) {
                    l.give(owner,kind);
                    if(kind==1) m.x--; else m.y--;
                }
                int raw=rng.nextInt(3)+1;
                boolean accepts=(raw==3?m.coal:m.a+m.b+m.x+m.y+m.jobs.size())<16;
                require(l.accepts(owner,raw)==accepts);
                if(accepts) {
                    l.take(owner,raw);
                    if(raw==3) m.coal++; else if(raw==1) m.a++; else m.b++;
                }
            }
            var copy=Ledger.restore(l.image());
            require(Arrays.equals(copy.image(),l.image()));
            l=copy;
            for(int i=0;i<model.length;i++) {
                require(l.state(i).equals(model[i].state(wave)));
                n++;
            }
        }
        System.out.println("Network docks=1024 links=8192 reads="+n+" restarts=4096 rejected=8");
    }
}

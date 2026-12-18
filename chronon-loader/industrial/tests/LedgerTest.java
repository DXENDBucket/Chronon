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
    public static void main(String[] args) {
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
        reject(cold,16,-1,true);
        reject(cold,17,2,true);
        reject(cold,18,15,true);
        reject(cold,20,3,true);
        reject(cold,19,1,false);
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
                l.route(port,owner);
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
        System.out.println("Industrial reads="+n+" restarts=4096 rejected=8");
    }
}

package chronon.live;

import java.util.*;

/** Controlled single-thread state mutations with an independent ordered reference. */
public final class CheckNear {
    static final class P implements Near.Player {
        double x,z;
        boolean spectator;
        public double dt(){ return x; }
        public double dz(){ return z; }
        public boolean R_(){ return spectator; }
    }
    static void require(boolean ok) { if(!ok) throw new AssertionError(); }
    static int checks;
    static void check(Set<P> set,int x,int z) {
        boolean yes=false;
        for(P p:set) if(!p.spectator) {
            double a=x*16+8-p.x,b=z*16+8-p.z;
            if(a*a+b*b<128*128) { yes=true; break; }
        }
        require(Near.distance(set,x,z)==yes);
        checks++;
    }
    public static void main(String[] args) throws Exception {
        Near.step(0);
        Near.scope(1);
        var people=new LinkedHashSet<P>();
        var p=new P(); p.x=-120.;p.z=8.;
        people.add(p); Near.membership();
        check(people,-16,0);
        p.x=Math.nextDown(-120.);
        // Counterexample for a forgotten write. Retain the stale answer before notifying.
        require(!Near.distance(people,-16,0));
        Near.moved(p);
        check(people,-16,0);
        require(Near.distance(people,-16,0));
        p.spectator=true; Near.changed();
        check(people,-16,0);
        require(Near.query(people,0,0)==-1); // Unsupported player must return to the host.
        var rng=new Random(226);
        for(int i=0;i<512;i++) {
            if(i%13==0) { people.add(new P()); Near.membership(); }
            if(i%17==0 && people.size()>1) { people.remove(people.stream().skip(1).findFirst().orElseThrow()); Near.membership(); }
            for(var v:people) {
                if(rng.nextInt(7)==0) { v.spectator=!v.spectator; Near.changed(); }
                if(rng.nextInt(5)==0) {
                    v.x=rng.nextDouble()*400-200;v.z=rng.nextDouble()*400-200;
                    Near.moved(v);
                }
            }
            for(int j=0;j<256;j++) {
                int x=rng.nextInt(42)-21,z=rng.nextInt(42)-21;
                check(people,x,z);
                check(people,x,z);
                check(people,x+2048,z);
                check(people,x,z);
            }
        }
        Near.scope(1);
        require(Near.query(Set.of(),1,1)==-1);
        Near.scope(-1);
        Thread other=new Thread(Near::changed);other.start();other.join();
        require(Near.query(Set.of(),1,1)==-1);
        System.out.println("NEAR ordered checks="+checks+" mutation=true collision=true crossThread=true");
    }
}

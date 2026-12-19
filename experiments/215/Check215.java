import chronon.ticks.WaveQueue;
import java.lang.reflect.Field;
import java.util.*;

/** No agent in this JVM. Compare the actual Minecraft classes side-by-side. */
public final class Check215 {
    private static int cases;
    private static final String TYPE="minecraft:stone";

    static void equal(Object a,Object b) {
        if(!Objects.equals(a,b)) throw new AssertionError("case "+cases+" expected "+a+" actual "+b);
    }

    static eyo<String> wave(eyo<String> container) throws Exception {
        Field field=eyo.class.getDeclaredField("a");
        field.setAccessible(true);
        equal(field.get(container).getClass(),PriorityQueue.class);
        equal(container.b(),null);
        field.set(container,new WaveQueue<eyt<String>>(eyt.a));
        return container;
    }

    static jd pos(int i) { return new jd(i&15,(i>>8)+8,(i>>4)&15); }
    static eyt<String> tick(int i,long order) { return new eyt<>(TYPE,pos(i),20,order); }

    static void chunk(int n,int cut,int action) throws Exception {
        eyo<String> v=new eyo<>(), w=wave(new eyo<>());
        for(int i=0;i<n;i++) {
            var item=tick(i,i);
            v.a(item);
            w.a(item);
            // Same position and type, earlier deadline. The original entry wins.
            var again=new eyt<>(TYPE,pos(i),10,eyx.a,-1);
            v.a(again);
            w.a(again);
        }
        equal(w.a(),n);
        for(int i=0;i<cut;i++) {
            equal(v.c(),w.c());
            equal(w.a(pos(i),TYPE),false);
            equal(v.b(),w.b());
        }
        switch(action) {
            case 0 -> {
                // Exercise the real save, load and unpack methods, including
                // pending (not yet unpacked) tick identity and NBT list order.
                uh left=v.a(12,s->s),right=w.a(12,s->s);
                equal(left,right);
                dcd cp=new dcd(0,0);
                v=eyo.a(left,s->Optional.of(s.intern()),cp);
                w=wave(eyo.a(right,s->Optional.of(s.intern()),cp));
                equal(v.a(),w.a());
                equal(w.a(),n-cut);
                equal(v.a(pos(cut),TYPE),w.a(pos(cut),TYPE));
                v.a(1000);
                w.a(1000);
            }
            case 1 -> {
                List<jd> a=new ArrayList<>(),b=new ArrayList<>();
                v.a(t->{a.add(t.b());return (t.e()&3)==0;});
                w.a(t->{b.add(t.b());return (t.e()&3)==0;});
                equal(a,b);
                equal(v.d().toList(),w.d().toList());
            }
            case 2 -> {
                // Equal keys and reentry after a partial drain.
                for(int i=n;i<n+12;i++) {
                    var tie=tick(i,cut);
                    v.a(tie);
                    w.a(tie);
                }
            }
            case 3 -> {
                var a=v.d();
                var b=w.d();
                v.a(tick(n,-3));
                w.a(tick(n,-3));
                equal(a.toList(),b.toList());
            }
            case 4 -> {
                for(int i=0;i<6;i++) {
                    var value=new eyt<>(TYPE,pos(i+n),19-i,eyx.values()[i],i);
                    v.a(value);
                    w.a(value);
                }
            }
        }
        while(v.a()>0) equal(v.c(),w.c());
        equal(w.c(),null);
        equal(w.a(),0);
        for(int i=0;i<20;i++) w.a(tick(i,i));
        for(int i=0;i<20;i++) equal(tick(i,i),w.c());
        cases++;
    }

    static List<Object> level(boolean candidate,int seed) throws Exception {
        Random rng=new Random(seed);
        List<Object> events=new ArrayList<>();
        int[] gate={0};
        eyq<String> level=new eyq<>(chunk->gate[0]!=0 || chunk==0,()->bnc.a);
        dcd first=new dcd(0,0),second=new dcd(1,0);
        eyo<String> a=new eyo<>(),b=new eyo<>();
        if(candidate) {
            wave(a);
            wave(b);
        }
        level.a(first,a);
        level.a(second,b);
        for(int i=0;i<96;i++) {
            jd p=new jd((i&15)+(i%2)*16,8,i>>4);
            level.a(new eyt<>(TYPE,p,0,i));
        }
        long[] seq={96};
        for(int i=0;i<55;i++) {
            int time=i;
            if(i==2) level.a(second);
            if(i==4) level.a(second,b);
            if(i==5) gate[0]=1;
            int limit=i==0?3:rng.nextInt(16);
            level.a(time,limit,(p,type)->{
                events.add(p);
                events.add(time);
                events.add(level.b(p,type));
                events.add(level.b(pos(time),type));
                if((time&1)==0) level.a(new eyt<>(type,p,time,seq[0]++));
                if(time==6) level.a(new ejj(3,8,0,28,8,2));
            });
            if(i==8) level.a(new ejj(0,8,0,15,8,7),new kh(16,0,0));
            if(i>5) for(int j=0;j<8;j++) {
                jd p=new jd(rng.nextInt(32),8,rng.nextInt(16));
                level.a(new eyt<>(TYPE,p,time+rng.nextInt(4),eyx.values()[rng.nextInt(7)],rng.nextInt(5)));
                events.add(level.a(p,TYPE));
            }
            events.add(level.a());
            events.add(a.b());
            events.add(b.b());
        }
        events.add(a.a(55,s->s));
        events.add(b.a(55,s->s));
        level.a(99,65536,(p,type)->events.add(p));
        equal(level.a(),0);
        return events;
    }

    public static void main(String[] args) throws Exception {
        for(int n:new int[]{1,2,5,9,23,47,128}) for(int cut=0;cut<=n;cut++)
            for(int action=0;action<6;action++) chunk(n,cut,action);
        chunk(8193,4000,5);
        long replayed=WaveQueue.replayed,converted=WaveQueue.converted;
        if(replayed<=0 || converted<=0 || WaveQueue.completed<=0) throw new AssertionError("coverage");
        for(int seed=0;seed<64;seed++) {
            var a=level(false,seed);
            var b=level(true,seed);
            equal(a.size(),b.size());
            for(int i=0;i<a.size();i++) equal(a.get(i),b.get(i));
        }
        System.out.println("CHECK215 chunks="+cases+" levels=64 converted="+converted+" replayed="+replayed);
    }
}

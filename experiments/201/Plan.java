package chronon.fuse;

import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;

/** One plan per server thread. No retained game references. */
public final class Plan {
    public interface Source {
        int total(int lane);
        void relay(boolean undo);
    }
    private static final int SIZE=8192, LIMIT=16, MAX=8192;
    private static final long FACTOR=1_000_003L;
    private record Binding(Spec.Query query,Spec.Detail effect) {}
    private final Spec.RoundTrip move;
    private final String mode;
    private final int[] threshold,key;
    private final Spec.Detail[] effects;
    private final long[] memo;
    private final boolean[] valid;
    private final long[] weight,level;
    private final int[] live;
    private final long[] results=new long[MAX];
    private final Thread thread=Thread.currentThread();
    private final String contract;
    private long base;
    private boolean active,ready;
    public long answer,intermediate,visits,folds;
    public int callbacks,refreshes;

    private static void require(boolean condition,String message) {
        if (!condition) throw new IllegalStateException(message);
    }

    public static Plan load(Path dir,String mode) {
        try (var files=Files.list(dir)) {
            Path[] jars=files.filter(p->p.getFileName().toString().endsWith(".jar")).sorted().toArray(Path[]::new);
            URL[] urls=new URL[jars.length];
            for (int i=0;i<jars.length;i++) urls[i]=jars[i].toUri().toURL();
            try (var loader=new URLClassLoader(urls,Spec.class.getClassLoader())) {
                List<Spec> providers=new ArrayList<>();
                ServiceLoader.load(Spec.class,loader).forEach(providers::add);
                require(providers.size()==jars.length,"one provider per jar");
                return new Plan(providers,mode);
            }
        } catch (java.io.IOException e) { throw new IllegalStateException(e); }
    }

    public Plan(List<? extends Spec> modules,String requested) {
        require(Set.of("R","L","J","D").contains(requested),"unknown plan");
        Set<String> names=new HashSet<>();
        TreeMap<Integer,Binding> order=new TreeMap<>();
        Spec.RoundTrip transfer=null;
        boolean fallback=false;
        for (var provider:modules) {
            var op=provider.declare();
            require(op.id().matches("[a-z][a-z0-9_]*") && names.add(op.id()),"module id");
            if (op instanceof Spec.Query q) {
                require(q.read()==Spec.Read.PLAIN_STONE_ASCENDING && q.fold()==Spec.Fold.ORDERED_THRESHOLD_31,
                        "unsupported expression");
                require(q.thresholds().size()==LIMIT && q.thresholds().stream().allMatch(t->t>=1 && t<=LIMIT),
                        "thresholds");
                var effect=provider instanceof Spec.Detail d?d:null;
                require(q.result()==Spec.Result.TERMINAL || q.result()==Spec.Result.EACH && effect!=null,
                        "missing callback");
                if (effect!=null) fallback=true;
                require(order.put(q.order(),new Binding(q,effect))==null,"reader order collision");
            } else if (op instanceof Spec.RoundTrip x) {
                require(transfer==null && x.from()==0 && x.to()==1 && x.afterReader()==0 && x.restoreAfter()==1
                        && !(provider instanceof Spec.Detail),"unsupported transfer");
                transfer=x;
            }
        }
        require(transfer!=null && !order.isEmpty() && order.size()<=MAX/LIMIT,"incomplete plan");
        mode=fallback?"R":requested;
        move=transfer;
        int slots=order.size()*LIMIT;
        threshold=new int[slots];
        key=new int[slots];
        effects=new Spec.Detail[slots];
        StringBuilder text=new StringBuilder("requested="+requested+" effective="+mode+" slots="+slots+"\n");
        for (int k=0;k<order.size();k++) {
            Binding binding=order.get(k);
            require(binding!=null,"missing reader group");
            Spec.Query q=binding.query();
            text.append(q).append(" detail=").append(binding.effect()!=null).append('\n');
            for (int j=0;j<LIMIT;j++) {
                int index=k*LIMIT+j;
                threshold[index]=q.thresholds().get(j);
                key[index]=(mode.equals("L")?k*LIMIT:0)+threshold[index]-1;
                effects[index]=binding.effect();
            }
        }
        contract=text.append(move).append('\n').toString();
        int entries=mode.equals("L")?slots:LIMIT;
        memo=new long[entries];
        valid=new boolean[entries];
        if (mode.equals("D")) {
            weight=new long[SIZE];
            live=new int[SIZE];
            level=new long[LIMIT+1];
            long w=1;
            for (int i=SIZE-1;i>=0;i--) {
                weight[i]=w;
                w*=31;
            }
        } else {
            weight=level=null;
            live=null;
        }
    }

    public String describe() { return contract; }
    public long result(int reader) { return results[Objects.checkIndex(reader,callbacks)]; }
    private void check() { require(thread==Thread.currentThread(),"wrong thread"); }

    public void revoke() {
        check();
        ready=false;
        Arrays.fill(valid,false);
    }

    /** Report every confirmed single-unit output update, including the two sides of a relay. */
    public void changed(int lane,int delta) {
        check();
        require(lane>=0 && lane<SIZE && (delta==1 || delta==-1),"unsupported delta");
        if (!ready) return;
        int old=live[lane], next=old+delta;
        require(next>=0 && next<=27*64,"invalid stock");
        long w=weight[lane]*delta;
        base+=2*w;
        int crossing=Math.max(old,next);
        if (crossing<=LIMIT) level[crossing]+=w;
        live[lane]=next;
    }

    private void rebuild(Source src) {
        Arrays.fill(level,0);
        base=0;
        for (int i=0;i<SIZE;i++) {
            int value=src.total(i);
            require(value>=0 && value<=27*64,"invalid source");
            live[i]=value;
            base+=2L*value*weight[i];
            level[Math.min(value,LIMIT)]+=weight[i];
        }
        for (int t=LIMIT-1;t>0;t--) level[t]+=level[t+1];
        visits+=SIZE;
        refreshes++;
        ready=true;
    }

    private long scan(Source src,int reader,int op) {
        long digest=0;
        int t=threshold[op];
        var effect=effects[op];
        for (int i=0;i<SIZE;i++) {
            int value=src.total(i);
            if (effect!=null) effect.cell(reader,i,value);
            digest=digest*31+2L*value+(value>=t?1:0);
        }
        visits+=SIZE;
        folds++;
        return digest;
    }

    public void inspect(int fan,boolean opaque,Source source) {
        check();
        require(!active && (fan==1 || fan>=3 && fan<=MAX),"reentry or partial transfer");
        active=true;
        try {
            answer=intermediate=visits=folds=0;
            callbacks=refreshes=0;
            Arrays.fill(valid,false);
            for (int v=0;v<fan;v++) {
                if (v==move.afterReader()+1 || v==move.restoreAfter()+1) {
                    if (opaque) revoke();
                    source.relay(v==move.restoreAfter()+1);
                    Arrays.fill(valid,false);
                    if (opaque) revoke();
                }
                int op=v%threshold.length;
                long digest;
                if (mode.equals("D")) {
                    if (!ready) rebuild(source);
                    digest=base+level[threshold[op]];
                } else if (mode.equals("R")) {
                    digest=scan(source,v,op);
                } else {
                    int slot=key[op];
                    if (!valid[slot]) {
                        memo[slot]=scan(source,v,op);
                        valid[slot]=true;
                    }
                    digest=memo[slot];
                }
                results[v]=digest;
                callbacks++;
                if (v==1) intermediate=digest;
                answer=answer*FACTOR+digest+v;
            }
        } catch (RuntimeException | Error e) {
            revoke();
            throw e;
        } finally { active=false; }
    }
}

package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.*;
import java.util.concurrent.CompletableFuture;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** A survey of one consumer's real dispatch opportunities. All cuts disabled in 285. */
public final class Lap implements ClassFileTransformer {
    static final boolean detail=Boolean.getBoolean("detail285");
    static final String SELF="chronon/live/Lap", O="Ljava/lang/Object;", F="Ljava/util/concurrent/CompletableFuture;";
    static final IdentityHashMap<Object,Lap> states=new IdentityHashMap<>();
    static final ArrayDeque<Lap> stack=new ArrayDeque<>();
    static PrintWriter turns,tickets;
    static Thread main;
    static int sites,serial,time=-1;
    static Lap here;
    static boolean disabled;
    int open,world;
    int checked,held,issued,polls,refused,gen,waiting,removed,expired,saved,unload;
    int initial,queued,pending,forced,left,streak,need,won,marker,markRemoved,markDone,markN,markSaved;
    int refs;
    boolean inside,failed,plain;

    static PrintWriter file(String name,String header) {
        try {
            var out=new PrintWriter(new BufferedWriter(new FileWriter(name+".csv"),1<<20));
            out.println(header);
            return out;
        } catch(IOException e) {throw new UncheckedIOException(e);}
    }
    static void setup(Instrumentation vm) {
        turns=file("lap","step,world,initial,checked,held,issued,queued,pending,forced,polls,refused,gen,waiting,removed,expired,saved,unload,marked,width,post_ready,post_removed,post_saved,cut,remaining,staged,open,quota,disabled,sites");
        if(detail) {
            tickets=file("ticket","step,id,node,generation,latest,start,begin,attempts,stale,present,sync,async,remove,save,unload,end");
            Life.premain(vm);
        }
        vm.addTransformer(new Lap());
        Runtime.getRuntime().addShutdownHook(new Thread(()->{
            turns.close();if(detail)tickets.close();
        }));
    }
    static void tick(int next) {
        if(next==time)return;
        if(detail) {
            Ticket.flush();
            Life.next(next-1);
        }
        time=next;
    }
    public static void regular(Object m) {state(m).inside=true;}
    public static void finish() {for(var k:states.values())k.inside=false;}
    static Lap state(Object m) {
        if(main==null)main=Thread.currentThread();
        if(main!=Thread.currentThread())throw new IllegalStateException("owner");
        return states.computeIfAbsent(m,k->{Lap g=new Lap();g.world=states.size()+1;return g;});
    }
    Queue<?> queue;
    Map<?,?> map;
    public static void enter(Object m,Queue<?> q,Map<?,?> p) {
        Lap k=state(m);
        if(here!=null){disabled=true;stack.push(here);}
        here=k;k.queue=q;k.map=p;
        k.initial=k.open;
        k.checked=k.held=k.issued=k.polls=k.refused=k.gen=k.waiting=k.removed=k.expired=k.saved=k.unload=0;
        k.streak=k.need=k.won=k.marker=k.markRemoved=k.markDone=k.markN=k.markSaved=0;
        k.failed=false;
    }
    public static void exit() {
        var k=here;
        if(k.initial+k.issued-k.expired-k.removed!=k.open || k.open<0)disabled=true;
        if(time>0 || k.open!=0 || k.polls!=0 || k.issued!=0) {
            turns.println(time+","+k.world+","+k.initial+","+k.checked+","+k.held+","+k.issued+","+k.queued
                +","+k.pending+","+k.forced+","+k.polls+","+k.refused+","+k.gen+","+k.waiting+","+k.removed
                +","+k.expired+","+k.saved+","+k.unload+","+k.marker+","+k.markN+","
                +(k.marker==0?0:k.removed+k.expired-k.markDone)+","+(k.marker==0?0:k.removed-k.markRemoved)
                +","+(k.marker==0?0:k.saved-k.markSaved)+","+k.won+","+k.queue.size()+","+k.map.size()+","+k.open
                +","+k.left+","+(disabled?1:0)+","+sites);
        }
        here=stack.poll();
    }
    public static void examined(int value) {here.checked++;if(value!=0)here.held++;}
    public static void issue() {here.issued++;here.open++;}
    public static void initial(int n,Map<?,?> map) {
        here.queued=n;here.pending=map.size();here.forced=Math.max(0,n-2000);
    }
    public static void reference(int v) {if(here!=null && Thread.currentThread()==main)here.refs=v;}
    public static void decision(boolean yes) {
        var k=here;k.polls++;k.failed=!yes;k.plain=false;
        if(yes){k.streak=k.need=0;return;}
        k.refused++; if(k.refs>0)k.gen++;
        if(detail)Ticket.failure(k.refs);
    }
    public static void attached(CompletableFuture<?> f) {
        var k=here;
        k.plain=f.getClass()==CompletableFuture.class && f.isDone() && !f.isCompletedExceptionally();
        if(k.failed && !k.plain){k.waiting++;if(detail)Ticket.current.async++;}
    }
    public static void done(boolean removed) {
        if(removed)here.removed++;else here.expired++;
        here.open--;
        if(detail)Ticket.current.removed=removed?1:-1;
    }
    public static void save(boolean ok) {if(ok)here.saved++;if(detail)Ticket.current.save=ok?2:1;}
    public static void level() {here.unload++;if(detail)Ticket.current.unload=1;}
    public static void ran() {
        var k=here;
        if(!k.failed || !k.plain || k.refs<=0){k.streak=k.need=0;}
        else {k.streak++;}
        k.refs=-1;k.failed=false;k.plain=false;
    }
    public static boolean gate(boolean allow,int extra,Queue<?> q,Map<?,?> map) {
        Lap k=here;k.left=extra;
        if(!allow || extra>0 || !k.inside || time<=0 || time>1536 || disabled ||
           k.streak==0 || k.marker!=0 || k.open<1 || !map.isEmpty())return allow;
        if(k.need==0) {
            if(q.size()==k.open){k.need=k.open;k.streak=0;}
            return allow;
        }
        if(k.streak<k.need || k.open!=k.need || q.size()!=k.open)return allow;
        k.marker=k.polls;k.markN=k.open;k.markDone=k.removed+k.expired;
        k.markRemoved=k.removed;k.markSaved=k.saved;
        return allow; // survey only
    }

    // Diagnostic only. Keep the original Runnable and Future chain even on a rearm.
    static final class Ticket implements Runnable {
        static final Set<Ticket> live=new LinkedHashSet<>();
        static Ticket current;
        final Life.Node node;
        final int id=++serial,gen,start=time,begin;
        int polls,stale,present,sync,async,removed,save,unload;
        Runnable action;
        Ticket(Life.Node n) {
            node=n;gen=n.epoch;begin=n.open;live.add(this);
        }
        static void failure(int refs) {
            if(current.node.pending)current.present++;else current.stale++;
            if(refs==0)current.sync++;
        }
        void emit(boolean end) {
            if(!end && polls==0)return;
            tickets.println(time+","+id+","+node.id+","+gen+","+node.epoch+","+start+","+begin+","+polls+","
                +stale+","+present+","+sync+","+async+","+removed+","+save+","+unload+","+(end?1:0));
            polls=stale=present=sync=async=0;
        }
        static void flush(){for(var t:live)t.emit(false);}
        public void run() {
            Ticket parent=current;current=this;polls++;
            var work=action;action=null;
            try{work.run();}
            finally {
                if(removed!=0){emit(true);live.remove(this);}
                current=parent;
            }
        }
    }
    public static Runnable tag(Runnable action,Object holder) {
        var t=here.failed?Ticket.current:new Ticket(Life.ledger.get(holder));
        if(t.action!=null || !here.failed && t.node!=Life.ledger.get(holder))disabled=true;
        t.action=action;return t;
    }

    public byte[] transform(ClassLoader cl,String name,Class<?> type,ProtectionDomain pd,byte[] data) {
        if(!"aqb".equals(name) && !"apz".equals(name))return null;
        var r=new ClassReader(data);
        var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w) {
            public MethodVisitor visitMethod(int flags,String n,String d,String sig,String[] ex) {
                var base=super.visitMethod(flags,n,d,sig,ex);
                int which=switch(name+"."+n+d){
                    case "aqb.a(Ljava/util/function/BooleanSupplier;)V" -> 1;
                    case "aqb.b(Ljava/util/function/BooleanSupplier;)V" -> 2;
                    case "aqb.a(JLapz;)V" -> 3;
                    case "aqb.a(Lapz;J)V" -> 4;
                    case "apz.h()Z" -> 5;
                    default -> 0;
                };
                if(which==0)return base;
                return new MethodVisitor(ASM8,base) {
                    int tests;
                    void call(String n,String d){mv.visitMethodInsn(INVOKESTATIC,SELF,n,d,false);sites++;}
                    void load(int i){mv.visitVarInsn(ALOAD,i);}
                    void map(){load(0);mv.visitFieldInsn(GETFIELD,"aqb","q","Lit/unimi/dsi/fastutil/longs/Long2ObjectLinkedOpenHashMap;");}
                    void args(){load(0);mv.visitFieldInsn(GETFIELD,"aqb","N","Ljava/util/Queue;");map();}
                    public void visitCode(){
                        super.visitCode();
                        if(which==1){load(0);call("regular","("+O+")V");}
                        if(which==2){load(0);args();call("enter","("+O+"Ljava/util/Queue;Ljava/util/Map;)V");}
                    }
                    public void visitInsn(int op) {
                        if(op==RETURN && which==1)call("finish","()V");
                        if(op==RETURN && which==2)call("exit","()V");
                        super.visitInsn(op);
                    }
                    public void visitInvokeDynamicInsn(String n,String d,Handle bsm,Object... params) {
                        super.visitInvokeDynamicInsn(n,d,bsm,params);
                        if(detail && which==3 && d.endsWith(")Ljava/lang/Runnable;")){
                            load(3);call("tag","(Ljava/lang/Runnable;"+O+")Ljava/lang/Runnable;");
                        }
                    }
                    void copy(String n,String d){mv.visitInsn(DUP);call(n,d);}
                    public void visitMethodInsn(int op,String owner,String m,String d,boolean face) {
                        if(which==2 && owner.equals("aqb") && d.equals("(JLapz;)V"))call("issue","()V");
                        super.visitMethodInsn(op,owner,m,d,face);
                        if(which==2) {
                            if(owner.equals("java/util/function/BooleanSupplier") && ++tests==2){
                                mv.visitVarInsn(ILOAD,5);args();
                                call("gate","(ZILjava/util/Queue;Ljava/util/Map;)Z");
                            }
                            if(owner.equals("apz") && m.equals("o"))copy("examined","(I)V");
                            if(owner.equals("java/util/Queue") && m.equals("size")){
                                mv.visitInsn(DUP);map();call("initial","(ILjava/util/Map;)V");
                            }
                            if(owner.equals("java/lang/Runnable") && m.equals("run"))call("ran","()V");
                        }
                        if(which==3 && m.equals("g") && d.equals("()"+F))copy("attached","("+F+")V");
                        if(which==4) {
                            if(owner.equals("apz") && m.equals("h"))copy("decision","(Z)V");
                            if(m.equals("remove") && d.equals("(J"+O+")Z"))copy("done","(Z)V");
                            if(d.equals("(Lduy;)Z"))copy("save","(Z)V");
                            if(owner.equals("aqu") && d.equals("(Ldvi;)V"))call("level","()V");
                        }
                        if(which==5 && m.equals("o") && d.equals("()I"))copy("reference","(I)V");
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

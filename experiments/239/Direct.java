package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.*;
import java.util.concurrent.*;
import java.util.function.*;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Restricted to the exact vanilla 1.21.1 fire-and-forget queue registration site. */
public final class Direct implements ClassFileTransformer {
    static final boolean active=Boolean.getBoolean("direct239"), audit=Boolean.getBoolean("audit239");
    static final String SELF="chronon/live/Direct", CF="Ljava/util/concurrent/CompletableFuture;";
    static final String POST="(Ljava/lang/Runnable;Ljava/util/concurrent/Executor;)";
    static int sites,step,tail;
    static long start,bytes;
    static final StringBuilder times=new StringBuilder();

    static void premain(Instrumentation jvm) {
        if(audit || active) jvm.addTransformer(new Direct());
        if(audit) Tag.open();
    }
    static void measured(int index) {
        if(index!=768) return;
        int expected=audit?6:active?2:0;
        if(sites!=expected) throw new IllegalStateException("hooks "+sites);
        System.out.println("DIRECT measured "+active+" "+audit+" "+sites);
    }
    static long allocation() { return Probe.bean.getThreadAllocatedBytes(Thread.currentThread().threadId()); }
    static void after(int index) {
        if(index!=768 || tail>384) return;
        long now=System.nanoTime(),a=allocation();
        if(tail>0) times.append(tail).append(',').append(now-start).append(',').append(a-bytes).append('\n');
        start=now;bytes=a;
        if(++tail!=385)return;
        try(var out=new PrintWriter("tail239.csv","UTF-8")) {
            out.println("tail,span,alloc");
            out.print(times);
            if(out.checkError()) throw new IOException();
        } catch(IOException e) {throw new UncheckedIOException(e);}
        System.out.println("DIRECT tail 384");
    }

    // None of the dependent stages escapes this call site. The submitted object is never recycled.
    record Work(Runnable job,BiConsumer<? super Void,? super Throwable> listener) implements Runnable {
        void finish(Throwable x) {
            try {listener.accept(null,x==null || x instanceof CompletionException?x:new CompletionException(x));}
            catch(Throwable ignored) { /* vanilla records this in the unobserved stage */ }
        }
        public void run() {
            try {job.run();}
            catch(Throwable x) {finish(x);return;}
            finish(null);
        }
    }
    static boolean plain(CompletableFuture<?> f) {
        return f.getClass()==CompletableFuture.class && f.isDone() && !f.isCompletedExceptionally();
    }
    public static void post(CompletableFuture<?> f,Runnable job,Executor q,
                            BiConsumer<? super Void,? super Throwable> listener,Object holder,long pos) {
        if(audit) job=Tag.wrap(job,holder,pos,plain(f));
        if(active && plain(f)) {
            var w=new Work(job,listener);
            try {q.execute(w);} catch(Throwable x) {w.finish(x);}
        } else f.thenRunAsync(job,q).whenComplete(listener);
    }

    // Separate diagnostic JVMs only. Preserve the first ticket identity across any number of failures.
    public static final class Tag implements Runnable {
        static PrintWriter trace;
        static final IdentityHashMap<Object,Slot> outstanding=new IdentityHashMap<>();
        static int next;
        static long dispatch,normal,other;
        static boolean retry;
        static Thread main;
        static Tag current;
        static final class Slot {int last,open;}
        final Slot slot;
        final Object holder;
        final Runnable action;
        final long pos;
        final int id;
        int polls,removed,effect;
        Tag(Object holder,long pos,Runnable action) {
            this.holder=holder; this.pos=pos; this.action=action;
            slot=outstanding.computeIfAbsent(holder,k->new Slot());
            id=slot.last=++next;
            slot.open++;
            emit(0);
        }
        void emit(int kind) {
            trace.println(step+","+dispatch+","+kind+","+id+","+slot.last+","+slot.open+","+pos+","+polls+","+removed+","+effect);
        }
        static void open() {
            try {trace=new PrintWriter(new BufferedWriter(new FileWriter("tags239.csv"),1<<20));}
            catch(IOException ex) {throw new UncheckedIOException(ex);}
            trace.println("step,dispatch,event,id,last,open,pos,polls,removed,effect");
            Runtime.getRuntime().addShutdownHook(new Thread(()->{
                trace.println(step+","+dispatch+",2,"+next+","+outstanding.size()+",0,0,"+normal+","+other+",0");
                trace.close();
            }));
        }
        static Tag wrap(Runnable action,Object holder,long pos,boolean done) {
            if(main==null) main=Thread.currentThread();
            if(Thread.currentThread()!=main) throw new IllegalStateException("thread");
            if(done) normal++; else other++;
            if(!retry) return new Tag(holder,pos,action);
            retry=false;
            if(current.holder!=holder || current.pos!=pos) throw new IllegalStateException("wrong ticket");
            return current;
        }
        public static void retry() {retry=true;}
        public static void remove(boolean ok) {current.removed=ok?1:-1;}
        public static void save(boolean ok) {current.effect=ok?2:1;}
        public static void unload() {current.effect+=4;}
        public void run() {
            if(Thread.currentThread()!=main) throw new IllegalStateException("dispatch");
            Tag previous=current;
            current=this; dispatch++; polls++;
            try {action.run();}
            finally {
                if(removed!=0) {
                    emit(1);
                    if(--slot.open==0) outstanding.remove(holder);
                }
                current=previous;
            }
        }
    }

    public byte[] transform(ClassLoader cl,String name,Class<?> type,ProtectionDomain pd,byte[] data) {
        if(!"aqb".equals(name)) return null;
        ClassReader reader=new ClassReader(data);
        var writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        reader.accept(new ClassVisitor(ASM8,writer) {
            public MethodVisitor visitMethod(int flags,String n,String d,String sig,String[] ex) {
                var base=super.visitMethod(flags,n,d,sig,ex);
                boolean arm=n.equals("a") && d.equals("(JLapz;)V");
                if(!arm && !(audit && n.equals("a") && d.equals("(Lapz;J)V"))) return base;
                return new MethodVisitor(ASM8,base) {
                    int phase;
                    void tag(String n,String desc) {
                        mv.visitMethodInsn(INVOKESTATIC,SELF+"$Tag",n,desc,false); sites++;
                    }
                    public void visitMethodInsn(int op,String owner,String n,String d,boolean face) {
                        if(arm && n.equals("thenRunAsync") && d.equals(POST+CF)) {
                            phase=1; sites++; return; // leave f, original runnable and original executor
                        }
                        if(arm && phase==1 && n.equals("whenComplete") &&
                                d.equals("(Ljava/util/function/BiConsumer;)"+CF)) {
                            mv.visitVarInsn(ALOAD,3); mv.visitVarInsn(LLOAD,1);
                            mv.visitMethodInsn(INVOKESTATIC,SELF,"post","("+CF+POST.substring(1,POST.length()-1)
                                +"Ljava/util/function/BiConsumer;Ljava/lang/Object;J)V",false);
                            phase=2; sites++;return;
                        }
                        if(!arm && d.equals("(JLapz;)V")) tag("retry","()V");
                        super.visitMethodInsn(op,owner,n,d,face);
                        if(!arm && n.equals("remove") && d.equals("(JLjava/lang/Object;)Z")) {
                            mv.visitInsn(DUP);tag("remove","(Z)V");
                        }
                        if(!arm && d.equals("(Lduy;)Z")) {mv.visitInsn(DUP);tag("save","(Z)V");}
                        if(!arm && d.equals("(Ldvi;)V") && owner.equals("aqu")) tag("unload","()V");
                    }
                    public void visitInsn(int op) {
                        if(phase==2 && op==POP) {phase=3;return;}
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        return writer.toByteArray();
    }
}

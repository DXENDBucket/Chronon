package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Observe the actual two predicates at the vanilla callback. No new getGenerationRefCount calls. */
public final class Retry implements ClassFileTransformer {
    private static final String SELF="chronon/live/Retry";
    private static final int N=32768;
    private static final Object[] holders=new Object[N];
    private static final int[] repeats=new int[N],used=new int[N];
    private static final StringBuilder csv=new StringBuilder();
    private static final AtomicInteger hooks=new AtomicInteger();
    private static Thread owner;
    private static boolean reading,active;
    private static Object pending;
    private static int ref=-1,reason,tail;
    private static int first,gen,sync,done,waiting,exceptional,eligible,removed,size,max,genDone,syncDone,maxRefs;
    private static long start;
    public static void premain(Instrumentation jvm) { jvm.addTransformer(new Retry()); }

    static void step(int index) {
        if(owner==null) owner=Thread.currentThread();
        if(Thread.currentThread()!=owner || reading || pending!=null) throw new IllegalStateException("poll scope");
        long now=System.nanoTime();
        if(index==0) csv.setLength(0);
        else {
            if(hooks.get()!=4 || gen+sync!=done+waiting+exceptional || genDone+syncDone!=done)
                throw new IllegalStateException("broken event counts "+hooks);
            if(index==768 && !active) throw new IllegalStateException("index");
            csv.append(index).append(',').append(first).append(',').append(gen).append(',').append(sync)
               .append(',').append(done).append(',').append(waiting).append(',').append(exceptional)
               .append(',').append(eligible).append(',').append(removed).append(',').append(size)
               .append(',').append(max).append(',').append(genDone).append(',').append(syncDone)
               .append(',').append(maxRefs).append(',').append(now-start).append('\n');
            if(index==768) System.out.println("RETRY measured 768");
        }
        start=now;
        for(int i=0;i<size;i++) holders[used[i]]=null;
        first=gen=sync=done=waiting=exceptional=eligible=removed=size=max=genDone=syncDone=maxRefs=0;
        active=true;
    }

    static void after(int index) {
        // Called at every tick epilogue. Loop.step stops recording immediately after row 768.
        if(index!=768 || !active) return;
        step(768+(++tail));
        if(tail<128) return;
        active=false;
        try(var out=new PrintWriter("retry234.csv","UTF-8")) {
            out.println("step,initial,generation,sync,normal,waiting,exceptional,eligible,removed,distinct,peak,gen_done,sync_done,max_refs,span");
            out.print(csv);
            if(out.checkError()) throw new IOException();
        } catch(IOException e) { throw new UncheckedIOException(e); }
        System.out.println("RETRY tail 128");
    }

    public static void before() {
        if(!active || Thread.currentThread()!=owner) return;
        if(reading || pending!=null) throw new IllegalStateException("nested");
        ref=-1; reading=true;
    }
    public static void refs(int value) {
        if(reading && Thread.currentThread()==owner) ref=value;
    }
    public static void decision(boolean yes,Object holder) {
        if(!active || Thread.currentThread()!=owner) return;
        if(!reading || ref<0 || yes && ref!=0) throw new IllegalStateException("reference");
        reading=false;
        if(yes) { eligible++; return; }
        pending=holder; reason=ref;
        if(ref==0) sync++;
        else { gen++; maxRefs=Math.max(maxRefs,ref); }
        int slot=(System.identityHashCode(holder)*0x9e3779b9)>>>17;
        while(holders[slot]!=null && holders[slot]!=holder) slot=(slot+1)&(N-1);
        if(holders[slot]==null) {
            if(size==N-1) throw new IllegalStateException("capacity");
            holders[slot]=holder; used[size++]=slot; repeats[slot]=0;
        }
        max=Math.max(max,++repeats[slot]);
    }
    public static void arm(CompletableFuture<?> f,Object holder) {
        if(!active || Thread.currentThread()!=owner) return;
        if(pending==null) { first++; return; }
        if(holder!=pending) throw new IllegalStateException("different holder");
        pending=null;
        if(!f.isDone()) waiting++;
        else if(f.isCompletedExceptionally()) exceptional++;
        else {
            done++;
            if(reason==0) syncDone++; else genDone++;
        }
    }
    public static void removed(boolean ok) {
        if(active && Thread.currentThread()==owner && ok) removed++;
    }

    @Override public byte[] transform(ClassLoader loader,String cls,Class<?> type,ProtectionDomain domain,byte[] bytes) {
        if(!"aqb".equals(cls) && !"apz".equals(cls)) return null;
        var reader=new ClassReader(bytes);
        var writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        reader.accept(new ClassVisitor(ASM8,writer) {
            public MethodVisitor visitMethod(int flags,String method,String desc,String sig,String[] exceptions) {
                var out=super.visitMethod(flags,method,desc,sig,exceptions);
                String k=cls+"."+method+desc;
                boolean callback=k.equals("aqb.a(Lapz;J)V"),schedule=k.equals("aqb.a(JLapz;)V"),ready=k.equals("apz.h()Z");
                if(!callback && !schedule && !ready) return out;
                return new MethodVisitor(ASM8,out) {
                    void probe(String n,String d) {
                        mv.visitMethodInsn(INVOKESTATIC,SELF,n,d,false);
                        hooks.incrementAndGet();
                    }
                    public void visitMethodInsn(int op,String owner,String n,String d,boolean face) {
                        boolean decision=callback && owner.equals("apz") && n.equals("h") && d.equals("()Z");
                        if(decision) mv.visitMethodInsn(INVOKESTATIC,SELF,"before","()V",false);
                        super.visitMethodInsn(op,owner,n,d,face);
                        if(decision) {
                            mv.visitInsn(DUP); mv.visitVarInsn(ALOAD,1); probe("decision","(ZLjava/lang/Object;)V");
                        }
                        if(ready && n.equals("o") && d.equals("()I")) { mv.visitInsn(DUP); probe("refs","(I)V"); }
                        if(schedule && n.equals("g") && d.equals("()Ljava/util/concurrent/CompletableFuture;")) {
                            mv.visitInsn(DUP); mv.visitVarInsn(ALOAD,3);
                            probe("arm","(Ljava/util/concurrent/CompletableFuture;Ljava/lang/Object;)V");
                        }
                        if(callback && n.equals("remove") && d.equals("(JLjava/lang/Object;)Z")) {
                            mv.visitInsn(DUP); probe("removed","(Z)V");
                        }
                    }
                };
            }
        },0);
        return writer.toByteArray();
    }
}

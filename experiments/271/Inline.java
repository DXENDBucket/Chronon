package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** A caller-run trampoline for the one self-resubmitting sorter mailbox of each ChunkMap. */
public final class Inline implements Executor, ClassFileTransformer {
    static final String SELF="chronon/live/Inline";
    static final boolean enabled=Boolean.getBoolean("inline271");
    static final AtomicInteger bound=new AtomicInteger();
    static final LongAdder runs=new LongAdder(), chains=new LongAdder(), onMain=new LongAdder(),
        failures=new LongAdder(), reentry=new LongAdder(), mainTime=new LongAdder();
    static final LongAccumulator max=new LongAccumulator(Long::max,0);
    static final class Turn {
        Runnable owner;
        boolean again;
    }
    static final ThreadLocal<Turn> current=ThreadLocal.withInitial(Turn::new);
    final Executor fallback;
    final Thread creator;

    Inline(Executor fallback) {
        this.fallback=fallback;
        creator=Thread.currentThread();
    }

    public void execute(Runnable command) {
        Turn turn=current.get();
        if(turn.owner!=null) {
            // bpk.i won a new CAS in bpk.run's finally, after releasing the previous turn.
            if(command!=turn.owner || turn.again) {
                reentry.increment();
                throw new IllegalStateException("unexpected nested sorter");
            }
            turn.again=true;
            return;
        }
        boolean main=Thread.currentThread()==creator;
        long begin=main?System.nanoTime():0;
        int steps=0;
        turn.owner=command;
        try {
            do {
                turn.again=false;
                ++steps;
                command.run();
            } while(turn.again);
        } catch(Throwable ex) {
            // The mailbox retries RejectedExecutionException. Never tell it that an executed turn was rejected.
            failures.increment();
            boolean next=turn.again;
            turn.again=false;
            turn.owner=null;
            if(next) {
                try {fallback.execute(command);}
                catch(Throwable error){ex.addSuppressed(error);}
            }
            if(ex instanceof Error err)throw err;
            throw new IllegalStateException("sort operation failed",ex);
        } finally {
            turn.owner=null;
            turn.again=false;
            if(main){mainTime.add(System.nanoTime()-begin);onMain.add(steps);}
            chains.increment();runs.add(steps);max.accumulate(steps);
        }
    }

    public static Executor bind(Executor original) {
        bound.incrementAndGet();
        return enabled?new Inline(original):original;
    }

    public static void outside() {
        if(current.get().owner!=null) {
            reentry.increment();
            throw new IllegalStateException("world work inside sorter");
        }
    }

    static void setup(Instrumentation vm) {
        vm.addTransformer(new Inline(null));
        Runtime.getRuntime().addShutdownHook(new Thread(()->{
            try(var w=new PrintWriter("inline.csv","UTF-8")) {
                w.println("active,maps,chains,runs,longest,creator,creator_ns,failed,nested");
                w.println((enabled?1:0)+","+bound+","+chains+","+runs+","+max+","+onMain+","+mainTime+
                          ","+failures+","+reentry);
                if(w.checkError())throw new IOException("inline output");
            }catch(IOException e){throw new UncheckedIOException(e);}
        }));
    }

    public byte[] transform(ClassLoader cl,String name,Class<?> type,ProtectionDomain pd,byte[] data) {
        if(!"aqb".equals(name) && !"aqe".equals(name))return null;
        ClassReader reader=new ClassReader(data);
        var writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        reader.accept(new ClassVisitor(ASM8,writer) {
            public MethodVisitor visitMethod(int flags,String n,String d,String sign,String[] ex){
                var base=super.visitMethod(flags,n,d,sign,ex);
                return new MethodVisitor(ASM8,base) {
                    public void visitCode() {
                        super.visitCode();
                        if(name.equals("aqe") && (n+d).equals("b(Ljava/lang/Runnable;Lbpj;)V"))
                            mv.visitMethodInsn(INVOKESTATIC,SELF,"outside","()V",false);
                    }
                    public void visitMethodInsn(int op,String owner,String method,String desc,boolean face) {
                        if(name.equals("aqb") && n.equals("<init>") && owner.equals("aqe") &&
                           method.equals("<init>") && desc.equals("(Ljava/util/List;Ljava/util/concurrent/Executor;I)V")) {
                            // ... port list, executor, limit. Leave both the original list and limit intact.
                            mv.visitInsn(SWAP);
                            mv.visitMethodInsn(INVOKESTATIC,SELF,"bind",
                                "(Ljava/util/concurrent/Executor;)Ljava/util/concurrent/Executor;",false);
                            mv.visitInsn(SWAP);
                        }
                        super.visitMethodInsn(op,owner,method,desc,face);
                    }
                };
            }
        },0);
        return writer.toByteArray();
    }
}

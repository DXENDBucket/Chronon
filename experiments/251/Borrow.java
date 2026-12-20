package chronon.live;

import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.Queue;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.atomic.AtomicInteger;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** One producer-owned mailbox turn, never a direct invocation of a world task. */
public final class Borrow implements ClassFileTransformer {
    static final String SELF="chronon/live/Borrow";
    static final AtomicInteger sites=new AtomicInteger();
    // Only the bound server can touch these fields. A worker always follows the old path.
    static Object box,message;
    static boolean inside,veto,taken;
    static int choice;
    static long opened,began,ended;
    static void setup(Instrumentation jvm) {
        if(Handoff.audit || Handoff.on)jvm.addTransformer(new Borrow());
    }
    static void check(boolean ok) {
        if(!ok){Handoff.disabled=true;throw new IllegalStateException("mailbox ownership");}
    }
    static void boundary() {
        check(!inside && box==null && sites.get()==(Handoff.audit || Handoff.on?5:0));
    }
    public static void open(Object mailbox,Object item,Object port) {
        if(Thread.currentThread()!=Handoff.owner)return;
        var r=Handoff.wanted;
        if(r==null || r.target!=port || !Handoff.outer || Handoff.loop==null)return;
        check(box==null && !inside);
        box=mailbox;message=item;
        opened=System.nanoTime();began=ended=0;
        choice=opened<Handoff.normal?1:Handoff.extra-opened<Handoff.MARGIN?2:3;
    }
    public static void close() {
        if(Thread.currentThread()!=Handoff.owner || box==null)return;
        check(!inside);
        box=message=null;
    }
    public static void execute(Executor pool,Runnable task) {
        if(Thread.currentThread()!=Handoff.owner || task!=box || inside || choice!=3) {
            pool.execute(task);
            return;
        }
        // bpk.i already owns the original consumer bit. Nested rescheduling uses the pool.
        began=System.nanoTime();
        var r=Handoff.wanted;
        if(Handoff.extra-began<Handoff.MARGIN || r==null || r.done || !Handoff.on) {
            choice=4;
            pool.execute(task);
            ended=System.nanoTime();
            return;
        }
        choice=5;
        inside=true;veto=taken=false;
        try {
            task.run();
            check(!taken || r.done);
            choice=taken?6:veto?7:8;
        } catch(RejectedExecutionException e) {
            // Don't let the enclosing submission retry a turn that already released its bit.
            Handoff.disabled=true;
            throw new IllegalStateException(e);
        } finally {
            inside=false;
            ended=System.nanoTime();
            check(ended<Handoff.extra);
        }
    }
    public static Object poll(Queue<?> lane) {
        if(Thread.currentThread()!=Handoff.owner || !inside || taken)return lane.poll();
        if(veto)return null;
        // Single consumer. Empty peek is this lane's empty observation, never revisit it.
        Object head=lane.peek();
        if(head==null)return null;
        if(head!=message) {
            veto=true;
            return null;
        }
        Object item=lane.poll();
        check(item==message);
        taken=true;
        return item;
    }
    public static void world() {
        if(Thread.currentThread()==Handoff.owner)check(!inside);
    }

    public byte[] transform(ClassLoader loader,String name,Class<?> c,ProtectionDomain pd,byte[] data) {
        if(!"aqe".equals(name) && !"bpk".equals(name) && !"bpm$a".equals(name))return null;
        var reader=new ClassReader(data);
        var writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        reader.accept(new ClassVisitor(ASM8,writer) {
            public MethodVisitor visitMethod(int access,String n,String d,String sig,String[] ex) {
                var base=super.visitMethod(access,n,d,sig,ex);
                String m=name+"."+n+d;
                return new MethodVisitor(ASM8,base) {
                    boolean first=true;
                    void call(String key,String desc) {
                        mv.visitMethodInsn(INVOKESTATIC,SELF,key,desc,false);
                        sites.incrementAndGet();
                    }
                    public void visitCode() {
                        super.visitCode();
                        if(m.equals("aqe.b(Ljava/lang/Runnable;Lbpj;)V"))call("world","()V");
                    }
                    public void visitMethodInsn(int op,String owner,String key,String desc,boolean face) {
                        if(m.equals("bpk.i()V") && owner.equals("java/util/concurrent/Executor") &&
                                key.equals("execute") && first) {
                            first=false;
                            call("execute","(Ljava/util/concurrent/Executor;Ljava/lang/Runnable;)V");
                            return;
                        }
                        if(m.equals("bpm$a.d()Ljava/lang/Runnable;") &&
                                owner.equals("java/util/Queue") && key.equals("poll")) {
                            call("poll","(Ljava/util/Queue;)Ljava/lang/Object;");
                            return;
                        }
                        boolean submit=m.equals("aqe.a(Laqd;Lbpj;)V") && owner.equals("bpk") &&
                            key.equals("a") && desc.equals("(Ljava/lang/Object;)V");
                        if(submit) {
                            mv.visitInsn(DUP2);mv.visitVarInsn(ALOAD,2);
                            call("open","(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)V");
                        }
                        super.visitMethodInsn(op,owner,key,desc,face);
                        if(submit)call("close","()V");
                    }
                };
            }
        },0);
        return writer.toByteArray();
    }
}

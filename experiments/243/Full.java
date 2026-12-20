package chronon.live;

import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.*;
import static chronon.live.Life.*;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Observe existing AsyncSupply instances by identity. No changes to the executor or callbacks. */
public final class Full implements ClassFileTransformer {
    static final IdentityHashMap<Object,Entry> queue=new IdentityHashMap<>();
    static final ThreadLocal<ArrayDeque<Entry>> stack=ThreadLocal.withInitial(ArrayDeque::new);
    static final String SELF="chronon/live/Full";
    static int next;
    static int channels;
    record Entry(int id,Node n) {}
    public static void submit(Object runnable,Object node) {
        synchronized(Life.class) {
            var e=new Entry(++next,(Node)node);
            if(queue.put(runnable,e)!=null) throw new IllegalStateException("duplicate full");
            log(e,0);
        }
    }
    static void log(Entry e,int phase) {
        row("full",e.n,e.id,phase,Thread.currentThread()==ProbeThread.main?1:0);
    }
    static final class ProbeThread { static volatile Thread main; }
    static void tick() {ProbeThread.main=Thread.currentThread();}
    public static void run(Object runnable,int phase) {
        synchronized(Life.class) {
            Entry e=phase==5?queue.remove(runnable):queue.get(runnable);
            if(e==null) return;
            if(phase==2) stack.get().push(e);
            if(phase==5 && stack.get().pop()!=e) throw new IllegalStateException("full scope");
            log(e,phase);
        }
    }
    public static void supplier(int phase) {
        synchronized(Life.class) {log(stack.get().element(),phase);}
    }
    public static void wrote(int bytes,int kind) {
        synchronized(Life.class) {row("channel",null,kind,bytes,channels);}
    }
    public byte[] transform(ClassLoader cl,String name,Class<?> type,ProtectionDomain pd,byte[] data) {
        if(!"dwb".equals(name) && !"aqe".equals(name) && !"dwp".equals(name)) return null;
        ClassReader reader=new ClassReader(data);
        var writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        reader.accept(new ClassVisitor(ASM8,writer) {
            public MethodVisitor visitMethod(int flags,String n,String d,String sig,String[] ex) {
                var base=super.visitMethod(flags,n,d,sig,ex);
                if(name.equals("dwp")) return new MethodVisitor(ASM8,base) {
                    public void visitMethodInsn(int op,String owner,String method,String desc,boolean face) {
                        super.visitMethodInsn(op,owner,method,desc,face);
                        if(owner.equals("java/nio/channels/FileChannel") && method.equals("write") && desc.endsWith(")I")) {
                            int kind=d.startsWith("(Ldcd;")?1:d.startsWith("(Ljava/nio/file/Path;")?2:n.equals("e")?3:4;
                            mv.visitInsn(DUP);mv.visitInsn(ICONST_0+kind);
                            mv.visitMethodInsn(INVOKESTATIC,SELF,"wrote","(II)V",false);
                            channels++;
                        }
                    }
                };
                int entry=switch(name+"."+n+d) {
                    case "dwb.a(Ldwe;Ldcd;Laqn;Ljava/lang/Runnable;)V" -> 0;
                    case "aqe.a(Ljava/lang/Runnable;Lbpj;)Ljava/lang/Runnable;" -> 1;
                    case "aqe.b(Ljava/lang/Runnable;Lbpj;)V" -> 2;
                    case "dwb.a(Lduy;Ldwe;Laqn;)Lduy;" -> 3;
                    default -> -1;
                };
                if(entry<0) return base;
                return new MethodVisitor(ASM8,base) {
                    void call(String method,String desc) {
                        mv.visitMethodInsn(INVOKESTATIC,SELF,method,desc,false);sites.incrementAndGet();
                    }
                    void mark(int phase) {
                        if(phase==0) {
                            mv.visitVarInsn(ALOAD,3);mv.visitVarInsn(ALOAD,2);
                            mv.visitFieldInsn(GETFIELD,"aqn","chronon236",OBJ);
                            call("submit","("+OBJ+OBJ+")V");
                        } else if(phase==3 || phase==4) {
                            mv.visitInsn(ICONST_0+phase);call("supplier","(I)V");
                        } else {
                            mv.visitVarInsn(ALOAD,0);mv.visitInsn(ICONST_0+phase);
                            call("run","("+OBJ+"I)V");
                        }
                    }
                    public void visitCode() {super.visitCode();mark(entry);}
                    public void visitInsn(int op) {
                        if(entry==3 && op==ARETURN) mark(4);
                        if(entry==2 && op==RETURN) mark(5);
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        return writer.toByteArray();
    }
}

package chronon.live;

import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.io.*;
import java.util.*;
import java.util.concurrent.atomic.LongAdder;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Only the private, detached list in the original priority-change method. */
public final class Move implements ClassFileTransformer {
    static final boolean enabled=Boolean.getBoolean("move325");
    static final LongAdder moved=new LongAdder(), copied=new LongAdder();
    static int sites;
    static void setup(Instrumentation vm) {
        vm.addTransformer(new Move());
        Runtime.getRuntime().addShutdownHook(new Thread(()->{
            try (var out=new PrintWriter("move325.csv")) {
                out.println("changed,sites,moved,copied");
                out.println((enabled?1:0)+","+sites+","+moved.sum()+","+copied.sum());
            } catch(IOException e) {throw new UncheckedIOException(e);}
        }));
    }
    public static <T> boolean append(List<T> target,Collection<T> detached) {
        if(enabled && target==null) {
            moved.increment();
            return true;
        }
        copied.increment();
        return target.addAll(detached);
    }
    public byte[] transform(ClassLoader loader,String name,Class<?> cls,ProtectionDomain pd,byte[] data) {
        if(!"aqd".equals(name))return null;
        var r=new ClassReader(data);
        var wr=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,wr) {
            public MethodVisitor visitMethod(int f,String n,String d,String sig,String[] errors) {
                var base=super.visitMethod(f,n,d,sig,errors);
                if(!n.equals("a") || !d.equals("(ILdcd;I)V"))return base;
                return new MethodVisitor(ASM8,base) {
                    public void visitMethodInsn(int op,String owner,String key,String desc,boolean face) {
                        if(owner.equals("it/unimi/dsi/fastutil/longs/Long2ObjectLinkedOpenHashMap")
                            && key.equals("computeIfAbsent") && desc.equals("(JLit/unimi/dsi/fastutil/longs/Long2ObjectFunction;)Ljava/lang/Object;")) {
                            sites++;
                            if(enabled) {
                                mv.visitInsn(POP);
                                mv.visitVarInsn(ALOAD,5);
                                super.visitMethodInsn(INVOKEVIRTUAL,owner,"putIfAbsent","(JLjava/lang/Object;)Ljava/lang/Object;",false);
                                return;
                            }
                        }
                        if(owner.equals("java/util/List") && key.equals("addAll") && desc.equals("(Ljava/util/Collection;)Z")) {
                            sites++;
                            mv.visitMethodInsn(INVOKESTATIC,"chronon/live/Move","append","(Ljava/util/List;Ljava/util/Collection;)Z",false);
                            return;
                        }
                        super.visitMethodInsn(op,owner,key,desc,face);
                    }
                };
            }
        },0);
        if(sites!=2)throw new IllegalStateException("priority method changed");
        return wr.toByteArray();
    }
}

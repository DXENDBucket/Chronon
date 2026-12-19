package chronon.ticks;

import java.lang.instrument.*;
import java.security.ProtectionDomain;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Optional, Mojang 1.21.1 only. Nothing is scheduled outside the existing global LevelTicks order. */
public final class Scheduling implements ClassFileTransformer {
    private static final String HEAP="java/util/PriorityQueue";
    private static final String WAVE="chronon/ticks/WaveQueue";
    private static volatile boolean applied;

    public static void install(Instrumentation jvm) {
        if(Boolean.getBoolean("chronon.wave")) jvm.addTransformer(new Scheduling());
    }
    public static void verify() {
        if(Boolean.getBoolean("chronon.wave") && !applied)
            throw new IllegalStateException("missing LevelChunkTicks replacement");
    }

    public byte[] transform(ClassLoader l,String owner,Class<?> c,ProtectionDomain d,byte[] bytes) {
        if(!"eyo".equals(owner)) return null;
        ClassReader in=new ClassReader(bytes);
        ClassWriter out=new ClassWriter(in,0);
        int[] changed=new int[2];
        in.accept(new ClassVisitor(ASM8,out) {
            public MethodVisitor visitMethod(int flags,String name,String desc,String sig,String[] exceptions) {
                var mv=super.visitMethod(flags,name,desc,sig,exceptions);
                if(!name.equals("<init>")) return mv;
                return new MethodVisitor(ASM8,mv) {
                    public void visitTypeInsn(int op,String type) {
                        if(op==NEW && HEAP.equals(type)) {
                            changed[0]++;
                            type=WAVE;
                        }
                        super.visitTypeInsn(op,type);
                    }
                    public void visitMethodInsn(int op,String type,String key,String arg,boolean itf) {
                        if(op==INVOKESPECIAL && HEAP.equals(type) && key.equals("<init>") &&
                           arg.equals("(Ljava/util/Comparator;)V")) {
                            changed[1]++;
                            type=WAVE;
                        }
                        super.visitMethodInsn(op,type,key,arg,itf);
                    }
                };
            }
        },0);
        if(changed[0]!=2 || changed[1]!=2) return new byte[0];
        byte[] code=out.toByteArray();
        applied=true;
        System.out.println("LIVE wave constructors=2");
        return code;
    }
}

package chronon.ticks;

import java.lang.instrument.*;
import java.security.ProtectionDomain;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Names for the pinned Mojang 1.21.1 jar. The lab checks all hook sites. */
public final class Agent215 implements ClassFileTransformer {
    private static final String HEAP="java/util/PriorityQueue", WAVE="chronon/ticks/WaveQueue";
    private static final String SERVER="net/minecraft/server/MinecraftServer";
    public static void premain(String args,Instrumentation inst) {
        inst.addTransformer(new Agent215());
    }

    public byte[] transform(ClassLoader loader,String owner,Class<?> prior,ProtectionDomain domain,byte[] bytes) {
        boolean swap="eyo".equals(owner) && Boolean.getBoolean("wave");
        if(!swap && !SERVER.equals(owner) && !"aqu".equals(owner) && !"eyq".equals(owner)) return null;
        ClassReader r=new ClassReader(bytes);
        ClassWriter w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w) {
            public MethodVisitor visitMethod(int flags,String name,String desc,String sig,String[] thrown) {
                var parent=super.visitMethod(flags,name,desc,sig,thrown);
                if(swap && name.equals("<init>")) return new MethodVisitor(ASM8,parent) {
                    public void visitTypeInsn(int op,String type) {
                        super.visitTypeInsn(op,op==NEW && HEAP.equals(type) ? WAVE : type);
                    }
                    public void visitMethodInsn(int op,String type,String key,String args,boolean itf) {
                        if(op==INVOKESPECIAL && HEAP.equals(type) && "(Ljava/util/Comparator;)V".equals(args)) {
                            type=WAVE;
                            System.out.println("HOOK215 heap"+desc);
                        }
                        super.visitMethodInsn(op,type,key,args,itf);
                    }
                };
                String key=switch(owner+"."+name+desc) {
                    case SERVER+".a(Ljava/util/function/BooleanSupplier;)V" -> "root";
                    case "eyq.a(JILjava/util/function/BiConsumer;)V" -> "scheduled";
                    case "aqu.d(Ljd;Ldfy;)V" -> "block";
                    case "aqu.a(Ljd;Lepd;)V" -> "fluid";
                    default -> null;
                };
                if(key==null) return parent;
                System.out.println("HOOK215 "+key);
                return new MethodVisitor(ASM8,parent) {
                    void call(String method,String signature) {
                        super.visitMethodInsn(INVOKESTATIC,"chronon/ticks/Bench215",method,signature,false);
                    }
                    void stamp(String stage) {
                        if(key.equals("root")) {
                            if(stage.equals("start")) {
                                super.visitVarInsn(ALOAD,0);
                                call(stage,"(L"+SERVER+";)V");
                            } else call(stage,"()V");
                        } else if(key.equals("scheduled")) {
                            call(stage+"Ticks","()V");
                        } else if(stage.equals("start")) {
                            for(int i=0;i<3;i++) super.visitVarInsn(ALOAD,i);
                            call(key,key.equals("block")?"(Laqu;Ljd;Ldfy;)V":"(Laqu;Ljd;Lepd;)V");
                        }
                    }
                    public void visitCode() { super.visitCode(); stamp("start"); }
                    public void visitInsn(int op) {
                        if(op==RETURN) stamp("stop");
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

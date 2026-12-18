package chronon.host;

import java.lang.instrument.ClassFileTransformer;
import java.security.ProtectionDomain;
import jdk.internal.org.objectweb.asm.*;

/** Observe actual ComparatorBlock.checkTickOnNeighbor entries, without replacing the method. */
public final class Probe implements ClassFileTransformer {
    public static Object project(Object original,Object box,int slot) {
        return active==null?original:active.project(original,box,slot);
    }

    private static byte[] container(byte[] raw) {
        var in=new ClassReader(raw);
        var out=new ClassWriter(in,ClassWriter.COMPUTE_MAXS);
        int[] count={0};
        String stack=Agent.names.getProperty("ItemStack");
        in.accept(new ClassVisitor(Opcodes.ASM8,out) {
            public MethodVisitor visitMethod(int access,String key,String desc,String sig,String[] thrown) {
                var parent=super.visitMethod(access,key,desc,sig,thrown);
                if (!key.equals(Agent.names.getProperty("getItem")) || !desc.equals("(I)L"+stack+";")) return parent;
                return new MethodVisitor(Opcodes.ASM8,parent) {
                    public void visitInsn(int op) {
                        if (op==Opcodes.ARETURN) {
                            count[0]++;
                            super.visitVarInsn(Opcodes.ALOAD,0);
                            super.visitVarInsn(Opcodes.ILOAD,1);
                            super.visitMethodInsn(Opcodes.INVOKESTATIC,"chronon/host/Probe","project",
                                "(Ljava/lang/Object;Ljava/lang/Object;I)Ljava/lang/Object;",false);
                            super.visitTypeInsn(Opcodes.CHECKCAST,stack);
                        }
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        if (count[0]==0) return new byte[0];
        return out.toByteArray();
    }

    static World active;
    public static void notice() {
        if (active!=null) active.notice();
    }
    public byte[] transform(ClassLoader loader,String name,Class<?> type,ProtectionDomain domain,byte[] raw) {
        if (Agent.names.getProperty("BaseContainerBlockEntity").equals(name)) return container(raw);
        if (!Agent.names.getProperty("ComparatorBlock").equals(name)) return null;
        var in=new ClassReader(raw);
        var out=new ClassWriter(in,ClassWriter.COMPUTE_MAXS);
        int[] count={0};
        in.accept(new ClassVisitor(Opcodes.ASM8,out) {
            public MethodVisitor visitMethod(int access,String key,String desc,String sig,String[] thrown) {
                var parent=super.visitMethod(access,key,desc,sig,thrown);
                if (!Agent.names.getProperty("checkTickOnNeighbor").equals(key) ||
                    !desc.equals("(L"+Agent.names.getProperty("Level")+";L"+Agent.names.getProperty("BlockPos")+
                                 ";L"+Agent.names.getProperty("BlockState")+";)V")) return parent;
                return new MethodVisitor(Opcodes.ASM8,parent) {
                    public void visitCode() {
                        super.visitCode();
                        count[0]++;
                        super.visitMethodInsn(Opcodes.INVOKESTATIC,"chronon/host/Probe","notice","()V",false);
                    }
                };
            }
        },0);
        if (count[0]!=1) return new byte[0];
        System.out.println("CHRONON comparatorHook=1");
        return out.toByteArray();
    }
}

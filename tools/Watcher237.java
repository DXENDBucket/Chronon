package chronon.probe;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.security.ProtectionDomain;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Lab only. No Level reads which can acquire tickets. Count handler time through answer(). */
public final class Watcher237 implements ClassFileTransformer {
    private static long start;
    private static final String OWNER="chronon/probe/Watcher237";

    public static void premain(String ignored,Instrumentation jvm) {
        jvm.addTransformer(new Watcher237());
    }
    public static void begin() { start=System.nanoTime(); }
    public static void end(int kind) {
        long elapsed=System.nanoTime()-start;
        System.out.println("LIVE handler="+kind+","+elapsed);
    }
    public static void unloaded(Object dimension,Object overworld,long tick,long key) {
        if(dimension==overworld && (key==0 || key==1 || key==32 || key==33))
            System.out.println("LIVE unloaded="+tick+","+key);
    }

    @Override public byte[] transform(ClassLoader loader,String name,Class<?> type,ProtectionDomain domain,byte[] bytes) {
        int kind="aqu".equals(name)?0:"chronon/live/Insight".equals(name)?1:"chronon/live/Dispatch".equals(name)?2:-1;
        if(kind<0) return null;
        try {
            String method=switch(kind) { case 0 -> "a"; case 1 -> "inspect"; default -> "query"; };
            String descriptor=switch(kind) {
                case 0 -> "(Ldvi;)V";
                case 1 -> "(Ljava/lang/Object;IIZ)I";
                default -> "(Lchronon/live/Engine;Ljava/lang/Object;I)I";
            };
            int[] hits={0,0};
            var r=new ClassReader(bytes);
            var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
            r.accept(new ClassVisitor(ASM8,w) {
                public MethodVisitor visitMethod(int access,String key,String sig,String generic,String[] thrown) {
                    var base=super.visitMethod(access,key,sig,generic,thrown);
                    if(!method.equals(key) || !descriptor.equals(sig)) return base;
                    return new MethodVisitor(ASM8,base) {
                        public void visitCode() {
                            super.visitCode();
                            hits[0]++;
                            if(kind!=0) super.visitMethodInsn(INVOKESTATIC,OWNER,"begin","()V",false);
                        }
                        public void visitInsn(int op) {
                            if(kind==0 && op==RETURN) {
                                hits[1]++;
                                super.visitVarInsn(ALOAD,0);
                                super.visitMethodInsn(INVOKEVIRTUAL,"dcw","af","()Lakq;",false);
                                super.visitFieldInsn(GETSTATIC,"dcw","h","Lakq;");
                                super.visitVarInsn(ALOAD,0);
                                super.visitMethodInsn(INVOKEVIRTUAL,"dcw","Z","()J",false);
                                super.visitVarInsn(ALOAD,1);
                                super.visitMethodInsn(INVOKEVIRTUAL,"dvi","f","()Ldcd;",false);
                                super.visitMethodInsn(INVOKEVIRTUAL,"dcd","a","()J",false);
                                super.visitMethodInsn(INVOKESTATIC,OWNER,"unloaded","(Ljava/lang/Object;Ljava/lang/Object;JJ)V",false);
                            } else if(kind!=0 && op==IRETURN) {
                                hits[1]++;
                                super.visitLdcInsn(kind);
                                super.visitMethodInsn(INVOKESTATIC,OWNER,"end","(I)V",false);
                            }
                            super.visitInsn(op);
                        }
                    };
                }
            },0);
            if(hits[0]!=1 || hits[1]<1) throw new IllegalStateException("unmatched "+name);
            return w.toByteArray();
        } catch(Throwable e) {
            e.printStackTrace();
            return new byte[0];
        }
    }
}

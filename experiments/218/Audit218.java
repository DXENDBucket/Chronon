package chronon.live;

import java.io.PrintWriter;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Capture actual comparator callbacks in host order, including callbacks invalidated by a later edit. */
public final class Audit218 implements ClassFileTransformer {
    static final long[][] positions=new long[768][2048];
    static final byte[][] value=new byte[768][2048];
    static final int[] size=new int[768];
    static int count;
    static long epochMs;

    public static void scheduled(Object type,Object comparator,long position) {
        if(type==comparator) signal(-1,position);
    }
    public static void signal(int level,long position) {
        if(Probe.frame && Probe.n<positions.length) {
            value[Probe.n][count]=(byte)level;
            positions[Probe.n][count++]=position;
        }
    }
    static void dump() {
        try(var out=new PrintWriter("callbacks.csv","UTF-8")) {
            out.println("step,position,signal");
            for(int i=0;i<size.length;i++) for(int j=0;j<size[i];j++) out.println((i+1)+","+positions[i][j]+","+value[i][j]);
            if(out.checkError()) throw new IllegalStateException("callbacks");
        } catch(java.io.IOException e) { throw new java.io.UncheckedIOException(e); }
        System.out.println("CLOCK uptimeMs="+epochMs);
    }
    @Override public byte[] transform(ClassLoader loader,String owner,Class<?> prior,ProtectionDomain domain,byte[] bytes) {
        boolean server="aqu".equals(owner);
        if(!server && !"dqs".equals(owner)) return null;
        ClassReader in=new ClassReader(bytes);
        ClassWriter out=new ClassWriter(in,ClassWriter.COMPUTE_MAXS);
        in.accept(new ClassVisitor(ASM8,out) {
            public MethodVisitor visitMethod(int flags,String name,String desc,String sig,String[] exceptions) {
                var mv=super.visitMethod(flags,name,desc,sig,exceptions);
                if(!server && name.equals("a") && desc.equals("(I)V")) {
                    System.out.println("AUDIT signal");
                    return new MethodVisitor(ASM8,mv) {
                        public void visitCode() {
                            super.visitCode();
                            super.visitVarInsn(ILOAD,1);
                            super.visitVarInsn(ALOAD,0);
                            super.visitMethodInsn(INVOKEVIRTUAL,"dqh","aD_","()Ljd;",false);
                            super.visitMethodInsn(INVOKEVIRTUAL,"jd","a","()J",false);
                            super.visitMethodInsn(INVOKESTATIC,"chronon/live/Audit218","signal","(IJ)V",false);
                        }
                    };
                }
                if(!server || !name.equals("d") || !desc.equals("(Ljd;Ldfy;)V")) return mv;
                System.out.println("AUDIT server block");
                return new MethodVisitor(ASM8,mv) {
                    public void visitCode() {
                        super.visitCode();
                        super.visitVarInsn(ALOAD,2);
                        super.visitFieldInsn(GETSTATIC,"dga","gY","Ldfy;");
                        super.visitVarInsn(ALOAD,1);
                        super.visitMethodInsn(INVOKEVIRTUAL,"jd","a","()J",false);
                        super.visitMethodInsn(INVOKESTATIC,"chronon/live/Audit218","scheduled",
                                              "(Ljava/lang/Object;Ljava/lang/Object;J)V",false);
                    }
                };
            }
        },0);
        return out.toByteArray();
    }
}

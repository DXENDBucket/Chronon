package chronon.live;

import java.lang.instrument.*;
import java.security.ProtectionDomain;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

public final class Scout implements ClassFileTransformer {
    static void control(int i) throws ReflectiveOperationException {
        boolean wrong=Visit.mode.equals("W");
        if(!wrong && !Visit.mode.equals("P"))return;
        for(int k=0;k<(wrong?8:7);k++) {
            int pos=wrong && k==3?256:k==7?288:(k+1)*32;
            if(i==112+k*16 || i==130+k*16)Visit.lease(pos,i==112+k*16);
        }
    }
    public static void work(int x,int z,int stage,int after) {
        if(Visit.tick>0 && Visit.tick<=370 && x>0 && x<=288 && (x&31)==0 && z==0)
            Visit.event(after==0?"enter":"return",x,stage,Thread.currentThread()==PlayerWait.main?1:0,
                        Thread.currentThread().threadId());
    }
    public byte[] transform(ClassLoader cl,String name,Class<?> c,ProtectionDomain pd,byte[] data) {
        if(!"dwc".equals(name))return null;
        var r=new ClassReader(data);
        var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w) {
            public MethodVisitor visitMethod(int flags,String n,String d,String sign,String[] ex) {
                var mv=super.visitMethod(flags,n,d,sign,ex);
                if(!(n+d).equals("a(Ldwe;Lazi;Lduy;)Ljava/util/concurrent/CompletableFuture;"))return mv;
                return new MethodVisitor(ASM8,mv) {
                    void point(int after) {
                        mv.visitVarInsn(ALOAD,3);
                        mv.visitMethodInsn(INVOKEVIRTUAL,"duy","f","()Ldcd;",false);
                        mv.visitInsn(DUP);
                        mv.visitFieldInsn(GETFIELD,"dcd","e","I");mv.visitInsn(SWAP);
                        mv.visitFieldInsn(GETFIELD,"dcd","f","I");
                        mv.visitVarInsn(ALOAD,0);
                        mv.visitMethodInsn(INVOKEVIRTUAL,"dwc","a","()Ldvz;",false);
                        mv.visitMethodInsn(INVOKEVIRTUAL,"dvz","b","()I",false);
                        mv.visitInsn(after);
                        mv.visitMethodInsn(INVOKESTATIC,"chronon/live/Scout","work","(IIII)V",false);
                    }
                    public void visitCode() { super.visitCode();point(ICONST_0); }
                    public void visitInsn(int op) { if(op==ARETURN)point(ICONST_1);super.visitInsn(op); }
                };
            }
        },0);
        return w.toByteArray();
    }
}

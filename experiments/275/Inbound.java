package chronon.live;

import java.lang.instrument.*;
import java.security.ProtectionDomain;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Main thread, immediately after the vanilla thread fence, before movement rejection. */
public final class Inbound implements ClassFileTransformer {
    public static void input(double px,double py,int id) {
        if(Visit.tick>0 && Visit.tick<257 && px>=512 && px<=3600)
            Visit.event("motion",(int)Math.floor(px/16),Double.doubleToRawLongBits(px),
                        Double.doubleToRawLongBits(py),id);
    }
    public byte[] transform(ClassLoader cl,String name,Class<?> type,ProtectionDomain pd,byte[] data){
        if(!"aru".equals(name))return null;
        var r=new ClassReader(data);
        var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w){
            public MethodVisitor visitMethod(int f,String n,String d,String s,String[] ex){
                var base=super.visitMethod(f,n,d,s,ex);
                if(!(n+d).equals("a(Lahg;)V"))return base;
                return new MethodVisitor(ASM8,base){
                    public void visitMethodInsn(int op,String o,String m,String sig,boolean itf){
                        super.visitMethodInsn(op,o,m,sig,itf);
                        if(!o.equals("zj") || !m.equals("a"))return;
                        for(String method:new String[]{"a","b"}){
                            mv.visitVarInsn(ALOAD,1);mv.visitInsn(DCONST_0);
                            mv.visitMethodInsn(INVOKEVIRTUAL,"ahg",method,"(D)D",false);
                        }
                        mv.visitVarInsn(ALOAD,0);mv.visitFieldInsn(GETFIELD,"aru","G","I");
                        mv.visitMethodInsn(INVOKESTATIC,"chronon/live/Inbound","input","(DDI)V",false);
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

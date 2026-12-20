package chronon.live;

import java.lang.instrument.*;
import java.security.ProtectionDomain;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** The third correction site in aru.a(ahg) is taken on the original movement/collision rejection. */
public final class Vertical implements ClassFileTransformer {
    // At the rejecting branch the verifier has already discarded slots 5 and 33.
    static final ThreadLocal<double[]> observed=ThreadLocal.withInitial(()->new double[2]);
    public static void observe(double input,int wrong) {
        double[] v=observed.get();v[0]=input;v[1]=wrong;
    }
    public static void record(double x,double y){
        double[] v=observed.get();
        if(Visit.tick>0 && Visit.tick<257 && x!=12.5)
            Visit.event("vertical",(int)Math.floor(x/16),Double.doubleToRawLongBits(v[0]),
                Double.doubleToRawLongBits(y),(int)v[1]);
    }
    public byte[] transform(ClassLoader cl,String name,Class<?> type,ProtectionDomain pd,byte[] data) {
        if(!"aru".equals(name))return null;
        var r=new ClassReader(data);
        var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w) {
            public MethodVisitor visitMethod(int flags,String n,String d,String sign,String[] ex){
                var base=super.visitMethod(flags,n,d,sign,ex);
                if(!(n+d).equals("a(Lahg;)V"))return base;
                return new MethodVisitor(ASM8,base){
                    int ordinal,fields;
                    public void visitFieldInsn(int op,String owner,String key,String desc) {
                        if(op==GETFIELD && owner.equals("aqv") && key.equals("ag")) {
                            fields++;
                            mv.visitVarInsn(DLOAD,5);mv.visitVarInsn(ILOAD,33);
                            mv.visitMethodInsn(INVOKESTATIC,"chronon/live/Vertical","observe","(DI)V",false);
                        }
                        super.visitFieldInsn(op,owner,key,desc);
                    }
                    public void visitMethodInsn(int op,String owner,String method,String desc,boolean face) {
                        if(owner.equals("aru") && (method+desc).equals("a(DDDFF)V") && ++ordinal==3){
                            mv.visitVarInsn(DLOAD,11);mv.visitVarInsn(DLOAD,13);
                            mv.visitMethodInsn(INVOKESTATIC,"chronon/live/Vertical","record","(DD)V",false);
                        }
                        super.visitMethodInsn(op,owner,method,desc,face);
                    }
                    public void visitEnd(){
                        if(ordinal!=3 || fields!=1)throw new IllegalStateException("movement sites");
                        super.visitEnd();
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

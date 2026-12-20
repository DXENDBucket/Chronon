package chronon.live;

import java.lang.instrument.*;
import java.security.ProtectionDomain;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Preserve the exact x values in the stock movement check and the real outgoing teleport id. */
public final class Correction implements ClassFileTransformer {
    static final String SELF="chronon/live/Correction";
    public static void move(double packet,double actual,double first){
        if(Visit.tick>0 && Visit.tick<257 && actual!=12.5)
            Visit.event("fast",(int)Math.floor(actual/16),Double.doubleToRawLongBits(packet),
                    Double.doubleToRawLongBits(actual),Double.doubleToRawLongBits(first));
    }
    public static void position(double target,int id,double first) {
        if(Visit.tick>0 && Visit.tick<257 && target!=12.5)
            Visit.event("position",(int)Math.floor(target/16),id,
                Double.doubleToRawLongBits(target),Double.doubleToRawLongBits(first));
    }
    public byte[] transform(ClassLoader cl,String name,Class<?> type,ProtectionDomain pd,byte[] data) {
        if(!"aru".equals(name))return null;
        var r=new ClassReader(data);
        var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w) {
            public MethodVisitor visitMethod(int flags,String n,String d,String sign,String[] ex){
                var base=super.visitMethod(flags,n,d,sign,ex);
                boolean move=(n+d).equals("a(Lahg;)V"),pos=(n+d).equals("a(DDDFFLjava/util/Set;)V");
                if(!move && !pos)return base;
                return new MethodVisitor(ASM8,base){
                    boolean fast;
                    void field(String key,String desc){mv.visitVarInsn(ALOAD,0);mv.visitFieldInsn(GETFIELD,"aru",key,desc);}
                    public void visitLdcInsn(Object c){
                        if(move && "{} moved too quickly! {},{},{}".equals(c))fast=true;
                        super.visitLdcInsn(c);
                    }
                    public void visitMethodInsn(int op,String owner,String method,String desc,boolean face) {
                        if(fast && owner.equals("aru") && (method+desc).equals("a(DDDFF)V")){
                            fast=false;
                            mv.visitVarInsn(DLOAD,3);mv.visitVarInsn(DLOAD,11);field("s","D");
                            mv.visitMethodInsn(INVOKESTATIC,SELF,"move","(DDD)V",false);
                        }
                        super.visitMethodInsn(op,owner,method,desc,face);
                        if(pos && owner.equals("aec") && method.equals("<init>")){
                            mv.visitVarInsn(DLOAD,1);field("G","I");field("s","D");
                            mv.visitMethodInsn(INVOKESTATIC,SELF,"position","(DID)V",false);
                        }
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

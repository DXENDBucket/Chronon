package chronon.live;

import java.lang.instrument.*;
import java.security.ProtectionDomain;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Two ordinary client ping handlers. Keep a separate lane for the stationary factory player. */
public final class Echo implements ClassFileTransformer {
    static final String SELF="chronon/live/Echo";
    static final int BASE=0x62000000;
    public static void ping(Object listener,double px) throws ReflectiveOperationException {
        int tick=Visit.tick;
        if(tick<=0 || tick>768 || tick%8!=0 || Dispatch.extra!=null)return;
        int lane=px==12.5?0:1;
        int token=BASE+2*tick+lane;
        Object packet=Class.forName("zr").getConstructor(int.class).newInstance(token);
        Visit.event("ping",lane,token,0,0);
        listener.getClass().getMethod("b",Class.forName("zg")).invoke(listener,packet);
    }
    public static void reply(int token){
        if(token>BASE && token<=BASE+1537)Visit.event("pong",token&1,token,0,0);
    }
    public byte[] transform(ClassLoader cl,String name,Class<?> c,ProtectionDomain pd,byte[] data){
        if(!name.equals("arr") && !name.equals("arq"))return null;
        var r=new ClassReader(data);
        var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w){
            public MethodVisitor visitMethod(int flags,String n,String d,String sign,String[] ex){
                var mv=super.visitMethod(flags,n,d,sign,ex);
                boolean start=(name+"."+n+d).equals("arq.a(Laqv;)V");
                if(!start && !(name+"."+n+d).equals("arr.a(Laad;)V"))return mv;
                return new MethodVisitor(ASM8,mv) {
                    public void visitCode(){
                        super.visitCode();
                        mv.visitVarInsn(ALOAD,1);
                        if(start){
                            mv.visitFieldInsn(GETFIELD,"aqv","c","Laru;");
                            mv.visitVarInsn(ALOAD,1);mv.visitMethodInsn(INVOKEVIRTUAL,"aqv","dt","()D",false);
                            mv.visitMethodInsn(INVOKESTATIC,SELF,"ping","(Ljava/lang/Object;D)V",false);
                        }else{
                            mv.visitMethodInsn(INVOKEVIRTUAL,"aad","b","()I",false);
                            mv.visitMethodInsn(INVOKESTATIC,SELF,"reply","(I)V",false);
                        }
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

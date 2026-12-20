package chronon.live;

import java.lang.instrument.*;
import java.security.ProtectionDomain;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Observe the values consumed by the stock 1.21.1 use-on handler. */
public final class Packet implements ClassFileTransformer {
    static final String SELF="chronon/live/Packet";
    static int x=-1;
    public static void enter(int block,double player,int seq,int id) {
        if(x!=-1 || (block&15)!=11)throw new IllegalStateException("unexpected use");
        x=block>>4;
        Visit.event("packet",x,(long)(player*2),seq,id);
    }
    public static void ack(double px,int id) {
        if(px!=12.5)Visit.event("ack",(int)Math.floor(px/16),(long)(px*2),id,0);
    }
    public static void check(int value,String key){Visit.event(key,x,value,0,0);}
    public static void pending(Object field){check(field==null?0:1,"awaiting");}
    public static void leave(){Visit.event("handled",x,0,0,0);x=-1;}
    public byte[] transform(ClassLoader cl,String name,Class<?> c,ProtectionDomain domain,byte[] data) {
        if(!"aru".equals(name))return null;
        var r=new ClassReader(data);var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w){
            public MethodVisitor visitMethod(int flags,String n,String d,String sign,String[] ex){
                var mv=super.visitMethod(flags,n,d,sign,ex);
                boolean use=n.equals("a") && d.equals("(Laie;)V");
                if(!use && !(n+d).equals("a(Lagk;)V"))return mv;
                return new MethodVisitor(ASM8,mv){
                    void call(String n,String d){mv.visitMethodInsn(INVOKESTATIC,SELF,n,d,false);}
                    void player(){
                        mv.visitVarInsn(ALOAD,0);
                        mv.visitFieldInsn(GETFIELD,"aru","f","Laqv;");
                        mv.visitMethodInsn(INVOKEVIRTUAL,"aqv","dt","()D",false);
                    }
                    void id(){
                        mv.visitVarInsn(ALOAD,0);mv.visitFieldInsn(GETFIELD,"aru","G","I");
                    }
                    public void visitMethodInsn(int op,String o,String m,String d,boolean itf){
                        super.visitMethodInsn(op,o,m,d,itf);
                        if(!use)return;
                        if(o.equals("zj") && m.equals("a")){
                            mv.visitVarInsn(ALOAD,1);
                            mv.visitMethodInsn(INVOKEVIRTUAL,"aie","e","()Lewy;",false);
                            mv.visitMethodInsn(INVOKEVIRTUAL,"ewy","a","()Ljd;",false);
                            mv.visitMethodInsn(INVOKEVIRTUAL,"jd","u","()I",false);
                            player();
                            mv.visitVarInsn(ALOAD,1);mv.visitMethodInsn(INVOKEVIRTUAL,"aie","f","()I",false);
                            id();call("enter","(IDII)V");
                        }
                        String key=switch(o+"."+m+d){
                            case "cuq.a(Lcpl;)Z" -> "enabled";
                            case "aqv.a(Ljd;D)Z" -> "reach";
                            case "aqu.a(Lcmx;Ljd;)Z" -> "allowed";
                            default -> null;
                        };
                        if(key!=null){
                            mv.visitInsn(DUP);mv.visitLdcInsn(key);call("check","(ILjava/lang/String;)V");
                        }
                    }
                    public void visitFieldInsn(int op,String o,String n,String d){
                        super.visitFieldInsn(op,o,n,d);
                        if(!o.equals("aru") || !n.equals("F"))return;
                        if(use && op==GETFIELD){mv.visitInsn(DUP);call("pending","(Ljava/lang/Object;)V");}
                        if(!use && op==PUTFIELD){player();id();call("ack","(DI)V");}
                    }
                    public void visitInsn(int op){
                        if(use && op==RETURN)call("leave","()V");
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

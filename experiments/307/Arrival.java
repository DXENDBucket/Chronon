package chronon.live;

import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.IdentityHashMap;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Identify the same packet at thread handoff and at original main-thread consumption. */
public final class Arrival implements ClassFileTransformer {
    static final String SELF="chronon/live/Arrival";
    static final IdentityHashMap<Object,Integer> pending=new IdentityHashMap<>();
    static int serial;
    public static synchronized void point(Object packet,int k,int value,double y) {
        if(Visit.tick<120 || Visit.tick>400)return;
        if(Thread.currentThread()!=PlayerWait.main){
            int id=++serial;
            if(pending.put(packet,id)!=null)throw new IllegalStateException("double post");
            Visit.event("posted",k,id,value,Double.doubleToRawLongBits(y));
        }else{
            Integer id=pending.remove(packet);
            Visit.event("runPacket",k,id==null?-1:id,value,Double.doubleToRawLongBits(y));
        }
    }
    public static int limit(int n,boolean local) {
        if(Dispatch.extra==null)return n;
        if(local || n<1)throw new IllegalStateException("no remote credit");
        return 1;
    }
    public byte[] transform(ClassLoader cl,String name,Class<?> c,ProtectionDomain domain,byte[] bytes){
        if(!"aru".equals(name) && !"arq".equals(name))return null;
        var reader=new ClassReader(bytes);
        var writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        reader.accept(new ClassVisitor(ASM8,writer){
            public MethodVisitor visitMethod(int f,String n,String d,String s,String[] ex) {
                var mv=super.visitMethod(f,n,d,s,ex);
                int k=switch(name+"."+n+d){
                    case "aru.a(Lagk;)V" -> 1;
                    case "aru.a(Laie;)V" -> 2;
                    case "aru.a(Lahg;)V" -> 3;
                    case "arq.a(Laqb;Ldcd;)Ljava/util/List;" -> 4;
                    default -> 0;
                };
                if(k==0)return mv;
                return new MethodVisitor(ASM8,mv){
                    public void visitCode(){
                        super.visitCode();
                        if(k==4)return;
                        mv.visitVarInsn(ALOAD,1);mv.visitLdcInsn(k);
                        mv.visitVarInsn(ALOAD,1);
                        if(k==3){
                            mv.visitMethodInsn(INVOKEVIRTUAL,"ahg","e","()Z",false);
                            mv.visitVarInsn(ALOAD,1);mv.visitInsn(DCONST_0);
                            mv.visitMethodInsn(INVOKEVIRTUAL,"ahg","b","(D)D",false);
                        }else{
                            mv.visitMethodInsn(INVOKEVIRTUAL,k==1?"agk":"aie",k==1?"b":"f","()I",false);
                            mv.visitInsn(DCONST_0);
                        }
                        mv.visitMethodInsn(INVOKESTATIC,SELF,"point","(Ljava/lang/Object;IID)V",false);
                    }
                    public void visitMethodInsn(int op,String owner,String m,String sig,boolean face){
                        super.visitMethodInsn(op,owner,m,sig,face);
                        if(k==4 && (owner+"."+m+sig).equals("ayo.d(F)I")){
                            mv.visitVarInsn(ALOAD,0);mv.visitFieldInsn(GETFIELD,"arq","g","Z");
                            mv.visitMethodInsn(INVOKESTATIC,SELF,"limit","(IZ)I",false);
                        }
                    }
                };
            }
        },0);
        return writer.toByteArray();
    }
}

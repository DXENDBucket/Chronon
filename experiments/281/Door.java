package chronon.live;

import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Observe existing transitions. No extra lookup, task, ticket or packet. */
public final class Door implements ClassFileTransformer {
    static final String SELF="chronon/live/Door";
    static final IdentityHashMap<Object,Integer> senders=new IdentityHashMap<>();
    static synchronized int id(Object o){return senders.computeIfAbsent(o,k->senders.size()+1);}
    public static void point(int x,int z,int k,int v,Object sender) {
        if(Visit.tick<120 || Visit.tick>248)return;
        int centre=(x+16)&~31;
        if(centre<32 || centre>224)return;
        if(k==0) {
            if(v==11 && Math.abs(z)<=1 && Math.abs(centre-x)<=1)Visit.event("ring",centre,x,z,v);
            return;
        }
        if(x!=centre || z!=0)return;
        String key=switch(k){case 1->"prepare";case 2->"post";case 3->"syncGate";
            case 4->"sendable";case 5->"marked";default->throw new AssertionError();};
        Visit.event(key,x,v,sender==null?0:id(sender),Thread.currentThread()==PlayerWait.main?1:0);
    }
    public static void pass(Object s,int unacked,int limit,float quota,float rate){
        if(Visit.tick>=120 && Visit.tick<=248) Visit.event("batchDoor",0,id(s),
           ((long)unacked<<32)|(limit&0xffffffffL),
           ((long)Float.floatToRawIntBits(quota)<<32)|(Float.floatToRawIntBits(rate)&0xffffffffL));
    }
    public byte[] transform(ClassLoader cl,String name,Class<?> c,ProtectionDomain pd,byte[] data) {
        if(!Set.of("aqn","aqb","arq").contains(name))return null;
        var r=new ClassReader(data);
        var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w){
            public MethodVisitor visitMethod(int flags,String n,String d,String sig,String[] ex) {
                var mv=super.visitMethod(flags,n,d,sig,ex);
                int k=switch(name+"."+n+d) {
                    case "aqn.a(Ldvz;Lduy;)V" -> 0;
                    case "aqb.b(Lapz;)Ljava/util/concurrent/CompletableFuture;" -> 1;
                    case "aqb.a(Lapz;Ldvi;)V" -> 2;
                    case "aqb.a(Ldvi;)V" -> 4;
                    case "arq.a(Ldvi;)V" -> 5;
                    case "arq.a(Laqv;)V" -> 6;
                    default -> -1;
                };
                if(k<0)return mv;
                return new MethodVisitor(ASM8,mv) {
                    void point(int phase) {
                        boolean holder=k<=1;
                        mv.visitVarInsn(ALOAD,k==0?0:k==2?2:1);
                        mv.visitMethodInsn(INVOKEVIRTUAL,holder?"aqn":"dvi",holder?"r":"f","()Ldcd;",false);
                        mv.visitInsn(DUP);
                        mv.visitFieldInsn(GETFIELD,"dcd","e","I");mv.visitInsn(SWAP);
                        mv.visitFieldInsn(GETFIELD,"dcd","f","I");
                        mv.visitLdcInsn(phase);
                        if(k==0){
                            mv.visitVarInsn(ALOAD,1);
                            mv.visitMethodInsn(INVOKEVIRTUAL,"dvz","b","()I",false);
                        }else if(phase==3)mv.visitVarInsn(ILOAD,4);
                        else mv.visitInsn(ICONST_0);
                        if(k==5)mv.visitVarInsn(ALOAD,0);else mv.visitInsn(ACONST_NULL);
                        mv.visitMethodInsn(INVOKESTATIC,SELF,"point","(IIIILjava/lang/Object;)V",false);
                    }
                    public void visitCode(){
                        super.visitCode();
                        if(k!=6){point(k);return;}
                        mv.visitVarInsn(ALOAD,0);
                        for(String field:new String[]{"j","k","i","h"}){
                            mv.visitVarInsn(ALOAD,0);
                            mv.visitFieldInsn(GETFIELD,"arq",field,field.equals("i")||field.equals("h")?"F":"I");
                        }
                        mv.visitMethodInsn(INVOKESTATIC,SELF,"pass","(Ljava/lang/Object;IIFF)V",false);
                    }
                    public void visitMethodInsn(int op,String owner,String method,String desc,boolean itf){
                        super.visitMethodInsn(op,owner,method,desc,itf);
                        if(k==2 && (owner+"."+method+desc).equals("java/util/concurrent/CompletableFuture.isDone()Z")){
                            mv.visitInsn(DUP);mv.visitVarInsn(ISTORE,4);point(3);
                        }
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

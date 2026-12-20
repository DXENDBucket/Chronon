package chronon.live;

import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** No additional read of a future. Associate only entries on the task's own pending list. */
public final class Barrier implements ClassFileTransformer {
    static final String SELF="chronon/live/Barrier";
    static final IdentityHashMap<Object,Task> tasks=new IdentityHashMap<>();
    record Edge(int x,int z,int stage) {}
    static int next;
    static class Task {
        final int id=++next;
        final IdentityHashMap<Object,Edge> pending=new IdentityHashMap<>();
    }
    static boolean active(int x,int z) {
        return Visit.tick>=125 && Visit.tick<=240 && z==0 && x>=32 && x<=224 && (x&31)==0;
    }
    public static void owner(Object token,int cx,int cz,int x,int z,int stage) {
        if(stage!=3 || !active(x,z))return;
        synchronized(tasks) {
            var t=tasks.get(token);
            Visit.event("biomes",x,t==null?0:t.id,cx,cz);
        }
    }
    public static void note(Object token,int x,int z,Object future,int dx,int dz,int stage) {
        if(!active(x,z))return;
        synchronized(tasks) {
            var task=tasks.get(token);
            if(task!=null)task.pending.put(future,new Edge(dx,dz,stage));
        }
    }
    public static void point(Object future,Object token,int x,int z,int target,int kind) {
        if(!active(x,z))return;
        synchronized(tasks) {
            var task=tasks.computeIfAbsent(token,t->new Task());
            if(kind==3 && future!=null) {
                Edge e=task.pending.get(future);
                if(e==null)Visit.event("unknown",x,task.id,-1,0);
                else Visit.event("dependency",x,task.id,e.stage,((long)e.x<<32)|(e.z&0xffffffffL));
            } else Visit.event(switch(kind) {
                case 0->"enqueue"; case 1->"resume"; case 2->"run"; default->"done";
            },x,task.id,target,Thread.currentThread().threadId());
            if(kind==3 && future==null)tasks.remove(token);
        }
    }
    public byte[] transform(ClassLoader cl,String name,Class<?> cls,ProtectionDomain pd,byte[] data) {
        if(!"apy".equals(name) && !"aqb".equals(name))return null;
        var r=new ClassReader(data);
        var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w) {
            public MethodVisitor visitMethod(int flags,String n,String desc,String sign,String[] ex) {
                var mv=super.visitMethod(flags,n,desc,sign,ex);
                int k=switch(name+"."+n+desc) {
                    case "aqb.a(Lapy;)V" -> 0;
                    case "aqb.c(Lapy;)V" -> 1;
                    case "apy.a()Ljava/util/concurrent/CompletableFuture;" -> 2;
                    case "apy.a(Ldvz;ZLaqn;)Z" -> 4;
                    default -> -1;
                };
                if(k<0)return mv;
                return new MethodVisitor(ASM8,mv) {
                    void xy() {
                        mv.visitInsn(DUP);
                        mv.visitFieldInsn(GETFIELD,"dcd","e","I");mv.visitInsn(SWAP);
                        mv.visitFieldInsn(GETFIELD,"dcd","f","I");
                    }
                    void centre() {
                        mv.visitVarInsn(ALOAD,k<2?1:0);
                        mv.visitInsn(DUP);
                        if(k<2) {
                            mv.visitMethodInsn(INVOKEVIRTUAL,"apy","c","()Laqn;",false);
                            mv.visitMethodInsn(INVOKEVIRTUAL,"aqn","r","()Ldcd;",false);
                        } else mv.visitFieldInsn(GETFIELD,"apy","c","Ldcd;");
                        xy();
                    }
                    void log(int kind) {
                        mv.visitInsn(kind==3?DUP:ACONST_NULL);
                        centre();
                        mv.visitVarInsn(ALOAD,k<2?1:0);
                        mv.visitFieldInsn(GETFIELD,"apy","a","Ldvz;");
                        mv.visitMethodInsn(INVOKEVIRTUAL,"dvz","b","()I",false);
                        mv.visitLdcInsn(kind);
                        mv.visitMethodInsn(INVOKESTATIC,SELF,"point","(Ljava/lang/Object;Ljava/lang/Object;IIII)V",false);
                    }
                    void request() {
                        centre();
                        mv.visitVarInsn(ALOAD,3);
                        mv.visitMethodInsn(INVOKEVIRTUAL,"aqn","r","()Ldcd;",false);
                        xy();
                        mv.visitVarInsn(ALOAD,1);
                        mv.visitMethodInsn(INVOKEVIRTUAL,"dvz","b","()I",false);
                        mv.visitMethodInsn(INVOKESTATIC,SELF,"owner","(Ljava/lang/Object;IIIII)V",false);
                    }
                    public void visitCode() {
                        super.visitCode();
                        if(k<3)log(k);
                        else request();
                    }
                    public void visitInsn(int op) {
                        if(k==2 && op==ARETURN)log(3);
                        super.visitInsn(op);
                    }
                    public void visitMethodInsn(int op,String own,String method,String d,boolean itf) {
                        if(k==4 && own.equals("java/util/List") && method.equals("add")) {
                            centre();
                            mv.visitVarInsn(ALOAD,7);
                            mv.visitVarInsn(ALOAD,3);
                            mv.visitMethodInsn(INVOKEVIRTUAL,"aqn","r","()Ldcd;",false);
                            xy();
                            mv.visitVarInsn(ALOAD,1);
                            mv.visitMethodInsn(INVOKEVIRTUAL,"dvz","b","()I",false);
                            mv.visitMethodInsn(INVOKESTATIC,SELF,"note","(Ljava/lang/Object;IILjava/lang/Object;III)V",false);
                        }
                        super.visitMethodInsn(op,own,method,d,itf);
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

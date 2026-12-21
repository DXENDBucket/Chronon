package chronon.live;

import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.concurrent.CompletableFuture;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Inspect the existing producer's completion callback. Never attach another dependent. */
public final class Release implements ClassFileTransformer {
    static final String SELF="chronon/live/Release";
    record Task(Object holder,Object chunk,int x,CompletableFuture<?> result){}
    static Task post,waiting;
    public static void enter(Object holder,Object chunk,int x,int z,CompletableFuture<?> result){
        if(Visit.tick<=0 || z!=0 || x<32 || x>224 || x%32!=0)return;
        if(post!=null || waiting!=null || Thread.currentThread()!=PlayerWait.main)
            throw new IllegalStateException("nested producer");
        post=new Task(holder,chunk,x,result);
    }
    public static void leave(){post=null;}
    static boolean defer(int phase) throws ReflectiveOperationException {
        if(phase!=7 || post==null)return false;
        boolean dirty=false;
        for(Dispatch.State v:Dispatch.clients.values())dirty|=v.dirty;
        if(!dirty)return false;
        boolean done=post.result.isDone();
        Object readable=post.holder.getClass().getMethod("e").invoke(post.holder);
        Visit.event("producer",post.x,done?1:0,readable==post.chunk?1:0,readable==null?1:0);
        if(done)return false;
        waiting=post;
        return true;
    }
    public static void finish(Object value,Throwable failure)throws ReflectiveOperationException{
        if(Thread.currentThread()!=PlayerWait.main || waiting==null)return;
        Task task=waiting;
        if(!task.result.isDone())return;
        waiting=null;
        boolean own=failure==null && !task.result.isCompletedExceptionally() &&
            task.result.getNow(null)==value && task.holder.getClass().getMethod("a").invoke(task.holder)==task.result;
        boolean same=own && task.holder.getClass().getMethod("e").invoke(task.holder)==task.chunk;
        Visit.event("published",task.x,own?1:0,same?1:0,0);
        if(same)Dispatch.boundary(7);
        else for(Dispatch.State v:Dispatch.clients.values())v.dirty=false;
    }
    public byte[] transform(ClassLoader cl,String name,Class<?> c,ProtectionDomain pd,byte[] data) {
        if(!"aqb".equals(name))return null;
        var r=new ClassReader(data);
        var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w){
            public MethodVisitor visitMethod(int flags,String n,String d,String sign,String[] ex){
                var mv=super.visitMethod(flags,n,d,sign,ex);
                boolean start=(n+d).equals("a(Lapz;Ldvi;)V");
                if(!start && !(n+d).equals("a(Laqc;Ljava/lang/Throwable;)Ljava/lang/Object;"))return mv;
                return new MethodVisitor(ASM8,mv){
                    public void visitCode(){
                        super.visitCode();
                        mv.visitVarInsn(ALOAD,1);mv.visitVarInsn(ALOAD,2);
                        if(start){
                            mv.visitVarInsn(ALOAD,2);mv.visitMethodInsn(INVOKEVIRTUAL,"dvi","f","()Ldcd;",false);
                            mv.visitInsn(DUP);mv.visitFieldInsn(GETFIELD,"dcd","e","I");mv.visitInsn(SWAP);
                            mv.visitFieldInsn(GETFIELD,"dcd","f","I");
                            mv.visitVarInsn(ALOAD,1);
                            mv.visitMethodInsn(INVOKEVIRTUAL,"apz","a","()Ljava/util/concurrent/CompletableFuture;",false);
                            mv.visitMethodInsn(INVOKESTATIC,SELF,"enter",
                                "(Ljava/lang/Object;Ljava/lang/Object;IILjava/util/concurrent/CompletableFuture;)V",false);
                        }else mv.visitMethodInsn(INVOKESTATIC,SELF,"finish","(Ljava/lang/Object;Ljava/lang/Throwable;)V",false);
                    }
                    public void visitInsn(int op){
                        if(start && op==RETURN)mv.visitMethodInsn(INVOKESTATIC,SELF,"leave","()V",false);
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

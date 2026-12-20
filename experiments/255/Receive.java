package chronon.visit;

import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.time.Instant;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Remain outside the game API. Log a real client chunk replacement, including rejected packets. */
public class Receive implements ClassFileTransformer {
    static PrintWriter events;
    public static void premain(String arg,Instrumentation vm) throws IOException {
        events=new PrintWriter(new FileWriter(arg),true);
        events.println("epoch,x,z,accepted");
        vm.addTransformer(new Receive());
    }
    static final ThreadLocal<int[]> current=ThreadLocal.withInitial(()->new int[3]);
    public static void enter(int x,int z) {
        var p=current.get();
        if(p[2]!=0)throw new IllegalStateException("nested replacement");
        p[0]=x;p[1]=z;p[2]=1;
    }
    public static void received(Object chunk) {
        var p=current.get();int x=p[0],z=p[1];p[2]=0;
        if(z!=0 || (x&31)!=0 || x<0 || x>224)return;
        Instant t=Instant.now();
        events.println((t.getEpochSecond()*1_000_000_000L+t.getNano())+","+x+","+z+","+(chunk==null?0:1));
    }
    public byte[] transform(ClassLoader cl,String name,Class<?> c,ProtectionDomain domain,byte[] data) {
        if(!"fzb".equals(name))return null;
        var r=new ClassReader(data);
        var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w) {
            public MethodVisitor visitMethod(int flags,String n,String d,String sign,String[] ex) {
                var mv=super.visitMethod(flags,n,d,sign,ex);
                if(!(n+d).equals("a(IILvw;Lub;Ljava/util/function/Consumer;)Ldvi;"))return mv;
                return new MethodVisitor(ASM8,mv) {
                    public void visitCode() {
                        super.visitCode();
                        mv.visitVarInsn(ILOAD,1);mv.visitVarInsn(ILOAD,2);
                        mv.visitMethodInsn(INVOKESTATIC,"chronon/visit/Receive","enter","(II)V",false);
                    }
                    public void visitInsn(int op) {
                        if(op==ARETURN) {
                            mv.visitInsn(DUP);
                            mv.visitMethodInsn(INVOKESTATIC,"chronon/visit/Receive","received","(Ljava/lang/Object;)V",false);
                        }
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

package chronon.qa;

import java.io.*;
import java.lang.instrument.*;
import java.nio.file.*;
import java.security.ProtectionDomain;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Process-local protection for unattended Windows QA. Never packaged with the game. */
public final class IsolatedCursor implements ClassFileTransformer {
    static final String GLFW="org/lwjgl/glfw/GLFW",SELF="chronon/qa/IsolatedCursor";
    static final int CURSOR=0x33001,RAW=0x33005;
    static volatile boolean ready;
    static PrintWriter receipt;

    public static void premain(String arg,Instrumentation vm)throws Exception {
        receipt=new PrintWriter(Files.newBufferedWriter(Path.of("qa-pointer.csv"),StandardOpenOption.CREATE_NEW),true);
        receipt.println("event,value");
        var transformer=new IsolatedCursor();
        vm.addTransformer(transformer);
        try{
            // Resolve the binding before any GLFW initialisation. Refuse to open a window on an unknown ABI.
            Class.forName("org.lwjgl.glfw.GLFW",false,ClassLoader.getSystemClassLoader()).getDeclaredMethods();
            if(!ready)throw new IllegalStateException("missing GLFW cursor hooks");
        }finally{vm.removeTransformer(transformer);}
        record("guard",1);
    }
    static void record(String event,int value){
        receipt.println(event+","+value);
        if(receipt.checkError())throw new IllegalStateException("cursor receipt");
    }
    public static boolean blocked(int mode,int value){
        if(mode!=CURSOR && mode!=RAW)return false;
        record(mode==CURSOR?"cursor":"raw",value);
        return true;
    }
    public static void warp(long window,double x,double y,long function){record("warp",1);}

    public byte[] transform(ClassLoader cl,String name,Class<?> type,ProtectionDomain pd,byte[] data){
        if(!GLFW.equals(name))return null;
        int[] sites=new int[2];
        var r=new ClassReader(data);
        var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w){
            public MethodVisitor visitMethod(int f,String n,String d,String s,String[] ex){
                var base=super.visitMethod(f,n,d,s,ex);
                boolean mode=(n+d).equals("glfwSetInputMode(JII)V");
                if(!mode && !(n+d).equals("glfwSetCursorPos(JDD)V"))return base;
                return new MethodVisitor(ASM8,base){
                    public void visitCode(){
                        super.visitCode();
                        if(!mode)return;
                        Label pass=new Label();
                        mv.visitVarInsn(ILOAD,2);mv.visitVarInsn(ILOAD,3);
                        mv.visitMethodInsn(INVOKESTATIC,SELF,"blocked","(II)Z",false);
                        mv.visitJumpInsn(IFEQ,pass);
                        mv.visitInsn(RETURN);
                        mv.visitLabel(pass);
                        mv.visitFrame(F_SAME,0,null,0,null);
                    }
                    public void visitMethodInsn(int op,String owner,String method,String desc,boolean itf){
                        if(op==INVOKESTATIC && owner.equals("org/lwjgl/system/JNI") && method.equals("invokePV")
                                && desc.equals(mode?"(JIIJ)V":"(JDDJ)V")){
                            sites[mode?0:1]++;
                            if(!mode){
                                mv.visitMethodInsn(INVOKESTATIC,SELF,"warp",desc,false);
                                return;
                            }
                        }
                        super.visitMethodInsn(op,owner,method,desc,itf);
                    }
                };
            }
        },0);
        byte[] modified=w.toByteArray();
        ready=sites[0]==1 && sites[1]==1;
        return modified;
    }
}

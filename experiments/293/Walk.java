package chronon.walk;

import java.io.*;
import java.lang.instrument.*;
import java.lang.reflect.*;
import java.nio.file.*;
import java.security.ProtectionDomain;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Isolated QA only. Changes the local player's input values, never coordinates or server packets. */
public final class Walk implements ClassFileTransformer {
    static Path path;
    static PrintWriter out;
    static int phase,tick,rest;
    static Object game;
    static Method z,x;
    static Field player,forward,up,back;
    public static void premain(String arg,Instrumentation vm)throws IOException{
        path=Path.of(arg);
        out=new PrintWriter(Files.newBufferedWriter(path.resolve("path.csv")),true);
        out.println("tick,phase,x,z,input,use");
        vm.addTransformer(new Walk());
    }
    private static final ThreadLocal<Object> receiver=new ThreadLocal<>();
    public static void begin(Object input){receiver.set(input);}
    public static void input()throws ReflectiveOperationException{
        Object input=receiver.get();
        receiver.remove();
        if(phase==5)return;
        if(phase==0){
            if(!Files.isRegularFile(path.resolve("walk")))return;
            Class<?> mc=Class.forName("fgo"),local=Class.forName("geb");
            game=mc.getMethod("Q").invoke(null);
            player=mc.getField("s");
            x=local.getMethod("dt");z=local.getMethod("dz");
            forward=input.getClass().getField("b");
            up=input.getClass().getField("c");
            back=input.getClass().getField("d");
            phase=1;
        }
        Object p=player.get(game);
        if(p==null)return;
        double px=(double)x.invoke(p),pz=(double)z.invoke(p);
        if(Math.abs(px-3594.5)>0.05 || pz<2 || pz>21 || tick>800)
            throw new IllegalStateException("unexpected QA position "+px+" "+pz);
        if(phase==1 && pz>=17.5)phase=2;
        if(phase==2 && Files.isRegularFile(path.resolve("back")))phase=3;
        if(phase==3 && pz<=6.8)phase=4;
        int direction=phase==1?1:phase==3?-1:0;
        forward.setFloat(input,direction);
        up.setBoolean(input,direction==1);back.setBoolean(input,direction==-1);
        int result=-1;
        if(phase==4 && ++rest>12 && Files.isRegularFile(path.resolve("build"))){
            phase=5;
            Class<?> vec=Class.forName("exc"),dir=Class.forName("ji"),block=Class.forName("jd"),
                     hit=Class.forName("ewy"),hand=Class.forName("bqq");
            Object pos=block.getConstructor(int.class,int.class,int.class).newInstance(3595,-61,6);
            Object v=vec.getConstructor(double.class,double.class,double.class).newInstance(3595.5,-60.0,6.5);
            Object target=hit.getConstructor(vec,dir,block,boolean.class).newInstance(v,dir.getField("b").get(null),pos,false);
            Object controller=game.getClass().getField("q").get(game);
            var click=Class.forName("fzo").getMethod("a",Class.forName("geb"),hand,hit);
            result=((Enum<?>)click.invoke(controller,p,hand.getField("b").get(null),target)).ordinal();
        }
        out.println((++tick)+","+phase+","+px+","+pz+","+direction+","+result);
    }
    public byte[] transform(ClassLoader cl,String n,Class<?> type,ProtectionDomain pd,byte[] bytes){
        if(!n.equals("gea"))return null;
        var r=new ClassReader(bytes);var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w){
            public MethodVisitor visitMethod(int flags,String name,String d,String sig,String[] ex){
                var mv=super.visitMethod(flags,name,d,sig,ex);
                if(!(name+d).equals("a(ZF)V"))return mv;
                return new MethodVisitor(ASM8,mv){
                    public void visitCode(){
                        super.visitCode();
                        mv.visitVarInsn(ALOAD,0);
                        mv.visitMethodInsn(INVOKESTATIC,"chronon/walk/Walk","begin","(Ljava/lang/Object;)V",false);
                    }
                    public void visitInsn(int op){
                        if(op==RETURN)mv.visitMethodInsn(INVOKESTATIC,"chronon/walk/Walk","input","()V",false);
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

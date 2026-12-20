package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Time original parks; retain positions, innermost synchronous request, first stack per tick. */
public final class PlayerWait implements ClassFileTransformer {
    static final String SELF="chronon/live/PlayerWait";
    static int sites,depth,tick,stackTick=-1;
    static boolean inside;
    static Thread main;
    static final int[] xs=new int[128],zs=new int[128],levels=new int[128],creates=new int[128];
    static final IdentityHashMap<Object,Integer> people=new IdentityHashMap<>();
    static final StringBuilder csv=new StringBuilder(1<<20),frames=new StringBuilder();
    static long ns;
    static int x,z,level,flag,id,parks;
    static double px,pz;
    static void premain(Instrumentation jvm) {jvm.addTransformer(new PlayerWait());}
    static void step(int index) {
        if(main==null) main=Thread.currentThread();
        if(main!=Thread.currentThread() || inside || depth!=0) throw new IllegalStateException("unbalanced");
        if(index==0) {csv.setLength(0);frames.setLength(0);stackTick=-1;}
        tick=index+1;
        if(index!=768) return;
        try(var data=new PrintWriter("player242.csv","UTF-8");var stacks=new PrintWriter("stacks242.csv","UTF-8")) {
            data.println("step,player,px,pz,x,z,level,create,parks,ns");
            data.print(csv);
            stacks.println("step,methods");
            stacks.print(frames);
            if(data.checkError() || stacks.checkError() || sites<4) throw new IOException("hooks "+sites);
        } catch(IOException e) {throw new UncheckedIOException(e);}
    }
    static void flush() {
        csv.append(tick).append(',').append(id).append(',').append(px).append(',').append(pz).append(',')
           .append(x).append(',').append(z).append(',').append(level).append(',').append(flag)
           .append(',').append(parks).append(',').append(ns).append('\n');
        ns=0; parks=0;
    }
    public static void player(Object who,double a,double b) {
        if(main!=Thread.currentThread() || tick>768) return;
        if(inside) throw new IllegalStateException("nested player");
        inside=true;
        id=people.computeIfAbsent(who,k->people.size()+1);px=a;pz=b;
        x=z=0;level=-1;flag=0;
    }
    public static void end() {
        if(main!=Thread.currentThread() || tick>768) return;
        if(!inside || depth!=0) throw new IllegalStateException("player end");
        flush();inside=false;
    }
    public static void push(int a,int b,int c,boolean want) {
        if(main!=Thread.currentThread() || !inside) return;
        xs[depth]=a;zs[depth]=b;levels[depth]=c;creates[depth]=want?1:0;depth++;
    }
    public static void pop() {
        if(main==Thread.currentThread() && inside && --depth<0) throw new IllegalStateException("stack");
    }
    static void park(long time) {
        if(!inside) return;
        int k=depth-1;
        if(parks>0 && (k<0?level!=-1:(level!=levels[k] || x!=xs[k] || z!=zs[k] || flag!=creates[k]))) flush();
        if(k>=0) {x=xs[k];z=zs[k];level=levels[k];flag=creates[k];}
        else {x=z=0;level=-1;flag=0;}
        ns+=time; parks++;
        if(stackTick==tick) return;
        stackTick=tick;
        frames.append(tick).append(',');
        for(var frame:Thread.currentThread().getStackTrace())
            frames.append(frame.getClassName()).append('.').append(frame.getMethodName()).append('/');
        frames.append('\n');
    }
    public byte[] transform(ClassLoader cl,String name,Class<?> type,ProtectionDomain pd,byte[] data) {
        if(!"aqv".equals(name) && !"aqs".equals(name)) return null;
        boolean player=name.equals("aqv");
        ClassReader reader=new ClassReader(data);
        var writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        reader.accept(new ClassVisitor(ASM8,writer) {
            public MethodVisitor visitMethod(int flags,String n,String d,String sig,String[] ex) {
                var base=super.visitMethod(flags,n,d,sig,ex);
                if(!(n+d).equals(player?"m()V":"a(IILdvz;Z)Lduy;")) return base;
                return new MethodVisitor(ASM8,base) {
                    void call(String f,String desc) {mv.visitMethodInsn(INVOKESTATIC,SELF,f,desc,false);sites++;}
                    public void visitCode() {
                        super.visitCode();
                        if(player) {
                            mv.visitVarInsn(ALOAD,0);
                            for(String getter:List.of("dt","dz")) {
                                mv.visitVarInsn(ALOAD,0);mv.visitMethodInsn(INVOKEVIRTUAL,"aqv",getter,"()D",false);
                            }
                            call("player","(Ljava/lang/Object;DD)V");
                        } else {
                            mv.visitVarInsn(ILOAD,1);mv.visitVarInsn(ILOAD,2);mv.visitVarInsn(ALOAD,3);
                            mv.visitMethodInsn(INVOKEVIRTUAL,"dvz","b","()I",false);
                            mv.visitVarInsn(ILOAD,4);call("push","(IIIZ)V");
                        }
                    }
                    public void visitInsn(int op) {
                        if(op==(player?RETURN:ARETURN)) call(player?"end":"pop","()V");
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        return writer.toByteArray();
    }
}

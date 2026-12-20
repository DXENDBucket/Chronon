package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Observation only. Keep copies outside the measured call, never give them to the host. */
public final class Revision implements ClassFileTransformer {
    static final String SELF="chronon/live/Revision", O="Ljava/lang/Object;";
    static final int[] versions=new int[8], reads=new int[8];
    static final Object[] written=new Object[8], prior=new Object[8];
    static final class Frame { int x; long start; Object tag; }
    static final ThreadLocal<Frame[]> timer=ThreadLocal.withInitial(()->new Frame[]{new Frame(),new Frame(),new Frame(),new Frame()});
    static final StringBuilder rows=new StringBuilder();
    static int sites;
    static void setup(Instrumentation vm){
        vm.addTransformer(new Revision());
        Runtime.getRuntime().addShutdownHook(new Thread(Revision::finish));
    }
    static synchronized void finish(){
        try(var out=new PrintWriter("revisions.csv","UTF-8")){
            out.println("step,ns,x,kind,cost,version,previous,update,equal,sections,match,bytes,sites");
            out.print(rows);
            if(out.checkError())throw new IOException();
        }catch(IOException ex){throw new UncheckedIOException(ex);}
    }
    public static void begin(Object tag,int kind,int x,int z,String type){
        Frame f=timer.get()[kind];
        f.x=(z==0 && x>=32 && x<=224 && (x&31)==0 && type.equals("chunk"))?x:0;
        f.tag=f.x==0?null:tag;
        f.start=System.nanoTime();
    }
    public static void end(Object result,int kind) throws ReflectiveOperationException {
        long now=System.nanoTime();
        Frame f=timer.get()[kind];
        if(f.x==0)return;
        Object tag=kind==0 || kind==3?result:f.tag;
        f.tag=null;
        record(tag,kind,f.x,now,kind==3?0:now-f.start);
    }
    static synchronized void record(Object tag,int kind,int x,long now,long elapsed) throws ReflectiveOperationException {
        int i=x/32;
        int prev=reads[i],eq=-1,sec=-1,match=-1,bytes=0;
        long update=-1;
        if(kind==1)versions[i]++;
        if(tag!=null){
            Class<?> c=tag.getClass();
            update=(long)c.getMethod("i",String.class).invoke(tag,"LastUpdate");
            bytes=(int)c.getMethod("a").invoke(tag);
            if(prior[i]!=null){
                eq=tag.equals(prior[i])?1:0;
                var get=c.getMethod("c",String.class);
                sec=get.invoke(tag,"sections").equals(get.invoke(prior[i],"sections"))?1:0;
            }
            if(written[i]!=null)match=tag.equals(written[i])?1:0;
            if(kind==0 || kind==1 || kind==3){
                Object copy=c.getMethod("i").invoke(tag);
                if(kind==1)written[i]=copy;
                else {prior[i]=copy;reads[i]=versions[i];}
            }
        }else if(kind==1)written[i]=null;
        rows.append(Visit.tick).append(',').append(now-Visit.zero).append(',').append(x).append(',')
            .append(kind).append(',').append(elapsed).append(',').append(versions[i]).append(',')
            .append(prev).append(',').append(update).append(',').append(eq).append(',').append(sec)
            .append(',').append(match).append(',').append(bytes).append(',').append(sites).append('\n');
    }
    public byte[] transform(ClassLoader cl,String name,Class<?> c,ProtectionDomain pd,byte[] data){
        if(!Set.of("dwq","dwi","dwl").contains(name))return null;
        var r=new ClassReader(data);var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w){
            public MethodVisitor visitMethod(int flags,String n,String d,String sig,String[] ex){
                var base=super.visitMethod(flags,n,d,sig,ex);
                int k=switch(name+"."+n+d){
                    case "dwq.a(Ldcd;)Lub;" -> 0;
                    case "dwq.a(Ldcd;Lub;)V" -> 1;
                    case "dwi.a(Laqu;Lces;Ldws;Ldcd;Lub;)Ldvs;" -> 2;
                    case "dwl.b(Ldcd;)Lcom/mojang/datafixers/util/Either;" -> 3;
                    default -> -1;
                };
                if(k<0)return base;
                sites++;
                return new MethodVisitor(ASM8,base){
                    public void visitCode(){
                        super.visitCode();
                        if(k==0 || k==3)mv.visitInsn(ACONST_NULL);else mv.visitVarInsn(ALOAD,k==1?2:4);
                        mv.visitInsn(ICONST_0+k);
                        for(String f:List.of("e","f")){
                            mv.visitVarInsn(ALOAD,k==2?3:1);mv.visitFieldInsn(GETFIELD,"dcd",f,"I");
                        }
                        mv.visitVarInsn(ALOAD,k==2?2:0);
                        if(k!=2)mv.visitMethodInsn(INVOKEVIRTUAL,name,k==3?"a":"b","()Ldws;",false);
                        mv.visitMethodInsn(INVOKEVIRTUAL,"dws","c","()Ljava/lang/String;",false);
                        mv.visitMethodInsn(INVOKESTATIC,SELF,"begin","("+O+"IIILjava/lang/String;)V",false);
                    }
                    void emit(){
                        mv.visitInsn(k==0 || k==3?DUP:ACONST_NULL);
                        mv.visitInsn(ICONST_0+k);
                        mv.visitMethodInsn(INVOKESTATIC,SELF,"end","("+O+"I)V",false);
                    }
                    public void visitInsn(int op){
                        if((op==ARETURN && (k==0 || k==2)) || (op==RETURN && k==1))emit();
                        super.visitInsn(op);
                    }
                    public void visitMethodInsn(int op,String owner,String m,String desc,boolean face){
                        super.visitMethodInsn(op,owner,m,desc,face);
                        if(k==3 && owner.equals("dwl$a") && (m+desc).equals("a()Lub;"))emit();
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

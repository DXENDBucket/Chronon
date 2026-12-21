package chronon.walk;

import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.*;
import java.util.concurrent.atomic.AtomicInteger;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Count vanilla per-player passes and interval work. Attribute only direct outer pacing waits to idle. */
public final class Footclock implements ClassFileTransformer {
    static final String SELF="chronon/walk/Footclock";
    static final Map<String,Integer> sites=new HashMap<>(Map.of(
        "net/minecraft/server/MinecraftServer.a(Ljava/util/function/BooleanSupplier;)V",0,
        "net/minecraft/server/MinecraftServer.v_()V",1,
        "bph.b(Ljava/util/function/BooleanSupplier;)V",2,
        "bph.A()V",3,"arq.a(Laqv;)V",4,"dwl.c(II)Ljava/util/BitSet;",5));
    static {
        for(String key:List.of("net/minecraft/server/MinecraftServer.b(Laln;)V","aqs.d()Z","vt.b(Lzg;Lwg;Z)V",
            "net/minecraft/server/MinecraftServer.b(ZZZ)Z","aqv.m()V","dcw.T()V",
            "aqs.t()V","aqb.b(Ljava/util/function/BooleanSupplier;)V","art.c()V"))sites.put(key,6);
    }
    static final AtomicInteger scans=new AtomicInteger();
    static final StringBuilder rows=new StringBuilder(262144);
    static final int[] depth=new int[16];
    static volatile Thread thread;
    static int top,passes,total;
    static long start,wait,idle,at,body,epoch;
    static final IdentityHashMap<Object,Boolean> players=new IdentityHashMap<>();

    public static void premain(String args,Instrumentation vm){
        vm.addTransformer(new Footclock());
        Runtime.getRuntime().addShutdownHook(new Thread(()->{
            try(var out=new PrintWriter("footclock.csv","UTF-8")){
                out.println("epoch,start,span,body,idle,work,passes,players,scans");
                out.print(rows);
                if(out.checkError())throw new IOException();
            }catch(IOException e){throw new UncheckedIOException(e);}
        }));
    }
    public static void pass(Object sender){
        if(Thread.currentThread()==thread){passes++;players.put(sender,true);}
    }
    public static void scan(){scans.incrementAndGet();}
    public static void bound(int kind){
        if(kind==0 && thread==null)thread=Thread.currentThread();
        if(Thread.currentThread()!=thread)return;
        if(kind==0){
            long now=System.nanoTime();
            int n=scans.get();
            if(top!=0)throw new IllegalStateException("unbalanced wait");
            if(start>0){
                long span=now-start;
                rows.append(epoch).append(',').append(start).append(',').append(span).append(',')
                    .append(body).append(',').append(idle).append(',').append(span-idle).append(',')
                    .append(passes).append(',').append(players.size()).append(',').append(n-total).append('\n');
            }
            start=now;epoch=System.currentTimeMillis();idle=0;body=0;passes=0;players.clear();total=n;
        }else if(kind==10){
            body=System.nanoTime()-start;
        }else if(kind==3){
            if(body>0 && top==2 && depth[0]==1 && depth[1]==2)at=System.nanoTime();
        }else if(kind==13){
            if(at!=0){idle+=System.nanoTime()-at;at=0;}
        }else if(kind<10)depth[top++]=kind;
        else if(depth[--top]!=kind-10)throw new IllegalStateException("order");
    }
    public byte[] transform(ClassLoader loader,String name,Class<?> type,ProtectionDomain pd,byte[] bytes){
        if(!Set.of("net/minecraft/server/MinecraftServer","arq","bph","dwl","aqs","vt","aqv","dcw","aqb","art").contains(name))return null;
        var r=new ClassReader(bytes);
        var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w){
            public MethodVisitor visitMethod(int f,String key,String d,String sig,String[] ex){
                var mv=super.visitMethod(f,key,d,sig,ex);
                Integer id=sites.get(name+"."+key+d);
                if(id==null)return mv;
                System.out.println("FOOT site "+id);
                return new MethodVisitor(ASM8,mv){
                    void call(String n,String d){mv.visitMethodInsn(INVOKESTATIC,SELF,n,d,false);}
                    void mark(int n){mv.visitLdcInsn(n);call("bound","(I)V");}
                    public void visitCode(){
                        super.visitCode();
                        if(id<3 || id==6)mark(id);
                        if(id==4){mv.visitVarInsn(ALOAD,0);call("pass","(Ljava/lang/Object;)V");}
                        if(id==5)call("scan","()V");
                    }
                    public void visitMethodInsn(int o,String c,String k,String d,boolean face){
                        boolean pace=id==3 && (c.equals("java/util/concurrent/locks/LockSupport") && k.equals("parkNanos")
                                                  || c.equals("java/lang/Thread") && k.equals("yield"));
                        if(pace)mark(3);
                        super.visitMethodInsn(o,c,k,d,face);
                        if(pace)mark(13);
                    }
                    public void visitInsn(int op){
                        if((op==RETURN || op==IRETURN) && (id<3 || id==6))mark(id+10);
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

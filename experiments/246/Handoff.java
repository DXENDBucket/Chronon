package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.concurrent.atomic.AtomicInteger;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Never polls the server. Only the waiter reads the volatile publication of a real sorter return. */
public final class Handoff implements ClassFileTransformer {
    static final boolean on=Boolean.getBoolean("handoff246"), audit=Boolean.getBoolean("probe246");
    static final String SELF="chronon/live/Handoff", SERVER="net/minecraft/server/MinecraftServer";
    static final AtomicInteger sites=new AtomicInteger();
    static final long LIMIT=50_000, MARGIN=2_000_000;
    static final class Request {
        final Object target;
        volatile boolean done;
        Request(Object target){this.target=target;}
    }
    static final ThreadLocal<Request> claimed=new ThreadLocal<>();
    static volatile Request wanted;
    static final Object[] main=new Object[16];
    static int count;
    static Thread owner;
    static Object loop;
    static long normal,extra;
    static boolean disabled,outer;
    static int arm;
    static final long[] stats=new long[16];
    static final StringBuilder lines=new StringBuilder();

    static void setup(Instrumentation jvm) {
        if(on || audit)jvm.addTransformer(new Handoff());
    }
    public static void bind(Object port) {
        if(count==0)owner=Thread.currentThread();
        if(count>=main.length || owner!=Thread.currentThread()) {disabled=true; return;}
        main[count++]=port;
    }
    public static void enter(Object server,long an,long ao) {
        if(disabled || owner!=Thread.currentThread())return;
        if(loop!=null){disable();return;}
        loop=server;normal=an;extra=ao;
    }
    public static void end() {
        if(Thread.currentThread()!=owner)return;
        loop=null;wanted=null;outer=false;
    }
    static void disable() {disabled=true;end();}
    public static void feedback(Object port) {
        if(owner!=Thread.currentThread() || loop==null || !outer)return;
        for(int i=0;i<count;i++)if(main[i]==port) {
            if(wanted!=null){disable();return;}
            wanted=new Request(port);
            if(audit)stats[0]++;
            return;
        }
    }
    public static void claim(Object port) {
        Request r=wanted;
        if(r!=null && r.target==port)claimed.set(r);
    }
    public static void returned() {
        Request r=claimed.get();
        if(r!=null){claimed.remove();r.done=true;}
    }
    static long spin(Request r,long start) {
        long t=start;
        while(!r.done && t-start<LIMIT) {
            Thread.onSpinWait();
            t=System.nanoTime();
        }
        return t-start;
    }
    public static void before(Object current) {
        if(current!=loop || owner!=Thread.currentThread())return;
        if(outer){disable();return;}
        outer=true;
        arm=0;
        Request r=wanted;
        if(r==null)return;
        long start=System.nanoTime();
        if(start-normal<0) arm=1;
        else if(extra-start<MARGIN)arm=2;
        else if(r.done)arm=3;
        else {
            if(on) {
                long ns=spin(r,start);
                if(audit){stats[13]+=ns;stats[14]=Math.max(stats[14],ns);}
                if(ns>=extra-start){disable();return;}
            }
            arm=r.done?4:5;
        }
        wanted=null;
        if(audit)stats[arm]++;
    }
    public static void after(boolean ok,Object current) {
        if(current!=loop || owner!=Thread.currentThread())return;
        if(audit) {
            stats[11]++;
            if(ok){stats[12]++;if(arm>0)stats[arm+5]++;}
            if(!ok && wanted!=null)stats[15]++;
        }
        outer=false;
    }
    static void boundary(int i) {
        if(i==0) {
            if(sites.get()!=(on||audit?8:0) || disabled || (on||audit) && count!=3)
                throw new IllegalStateException("handoff sites "+sites+" ports "+count);
            System.out.println("HANDOFF "+on+" "+audit+" "+sites+" "+count);
        }
        if(disabled)throw new IllegalStateException("unsafe handoff "+i);
        if(!audit)return;
        if(i>0) {
            lines.append(i);
            for(int k=0;k<16;k++)lines.append(',').append(stats[k]);
            lines.append('\n');
        }
        java.util.Arrays.fill(stats,0);
        if(i==1536) {
            try(var out=new PrintWriter("handoff.csv","UTF-8")){
                out.println("step,feedback,early,margin,already,joined,miss,early_ok,margin_ok,already_ok,joined_ok,miss_ok,checks,ok,spin_ns,max_ns,lost");
                out.print(lines);
                if(out.checkError())throw new IOException();
            }catch(IOException e){throw new UncheckedIOException(e);}
        }
    }

    public byte[] transform(ClassLoader loader,String name,Class<?> c,ProtectionDomain pd,byte[] data) {
        if(!SERVER.equals(name) && !"aqe".equals(name) && !"aqb".equals(name) && !"bph".equals(name))return null;
        ClassReader reader=new ClassReader(data);
        var writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        reader.accept(new ClassVisitor(ASM8,writer){
            public MethodVisitor visitMethod(int access,String n,String d,String sig,String[] ex) {
                var base=super.visitMethod(access,n,d,sig,ex);
                String m=name+"."+n+d;
                boolean poll=m.equals("aqe.b(Laqd;Lbpj;)V");
                return new MethodVisitor(ASM8,base) {
                    void call(String key,String args) {
                        mv.visitMethodInsn(INVOKESTATIC,SELF,key,"("+args+")V",false);
                        sites.incrementAndGet();
                    }
                    void obj(int i,String key) {mv.visitVarInsn(ALOAD,i);call(key,"Ljava/lang/Object;");}
                    public void visitCode() {
                        super.visitCode();
                        if(poll)obj(2,"claim");
                        if(m.equals("aqe.a(Laqd;Lbpj;Ljava/lang/Void;)V"))obj(2,"feedback");
                    }
                    public void visitInsn(int op) {
                        if(poll && op==RETURN)call("returned","");
                        super.visitInsn(op);
                    }
                    public void visitFieldInsn(int op,String owner,String key,String desc) {
                        super.visitFieldInsn(op,owner,key,desc);
                        if(op==PUTFIELD && owner.equals("aqb") && key.equals("D"))obj(19,"bind");
                    }
                    public void visitMethodInsn(int op,String owner,String key,String desc,boolean face) {
                        boolean scope=m.equals(SERVER+".v_()V") && key.equals("bB") && desc.equals("()V");
                        boolean test=m.equals("bph.bB()V") && key.equals("B") && desc.equals("()Z");
                        if(scope) {
                            mv.visitVarInsn(ALOAD,0);
                            for(String field:new String[]{"an","ao"}){
                                mv.visitVarInsn(ALOAD,0);mv.visitFieldInsn(GETFIELD,SERVER,field,"J");
                            }
                            call("enter","Ljava/lang/Object;JJ");
                        }
                        if(test)obj(0,"before");
                        super.visitMethodInsn(op,owner,key,desc,face);
                        if(test) {
                            mv.visitInsn(DUP);mv.visitVarInsn(ALOAD,0);call("after","ZLjava/lang/Object;");
                        }
                        if(scope)call("end","");
                    }
                };
            }
        },0);
        return writer.toByteArray();
    }
}

package chronon.live;
import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Passively consume the existing boolean results. Never evaluate the supplier or read the queue. */
public final class Budget implements ClassFileTransformer {
    static final String SELF="chronon/live/Budget";
    static int sites;
    static PrintWriter gate,turn;
    static int step,credit,count,run,streak,last,decision;
    static int shape,tests,effects;
    static boolean active,permitted,empty,eligible;
    static final int[] latest=new int[17];
    static final long[] keys=new long[1<<20];
    static final int[] seen=new int[keys.length];
    static int used;
    static void boundary(int index) {
        if(index==0) {
            used=0;
            gate.println("0,0,0,0,0");
            turn.println("0,0,0,0,0,0,0,0,0,0");
        }
    }
    static void position(long key) {
        keys[used]=key;
        seen[used++]=Life.step;
    }
    static void simulated() {
        check(used>0 && seen[used-1]==Life.step);
        seen[used-1]=-Life.step;
    }
    static void dump() {
        try(var out=new PrintWriter("positions.csv","UTF-8")) {
            out.println("step,key,sim");
            for(int i=0;i<used;i++)out.println(Math.abs(seen[i])+","+keys[i]+","+(seen[i]<0?1:0));
            if(out.checkError())throw new IOException();
        }catch(IOException e){throw new UncheckedIOException(e);}
    }
    static int channel,old;
    static long start,left;
    static void setup(Instrumentation vm) {
        try {
            gate=new PrintWriter(new BufferedWriter(new FileWriter("budget.csv"),1<<20));
            turn=new PrintWriter(new BufferedWriter(new FileWriter("turn.csv"),1<<20));
            gate.println("step,event,n,a,b");
            turn.println("step,ch,arm,prior,current,ok,normal,extra,left,exit");
        }catch(IOException e){throw new UncheckedIOException(e);}
        vm.addTransformer(new Budget());
        Runtime.getRuntime().addShutdownHook(new Thread(()->{
            gate.println(Life.step+",9,"+sites+","+(active?1:0)+","+channel);
            gate.close();turn.close();dump();
        }));
    }
    static void check(boolean ok) {if(!ok)throw new IllegalStateException("budget opportunity");}
    static void ran(int ch,int id) {
        check(Thread.currentThread()==Handoff.owner);
        latest[ch]=id;
    }
    static void before(Object port,long stamp) {
        check(channel==0);
        // Handoff.bind and Dispatch.bind visit each D constructor in the same order.
        for(int k=0;k<Handoff.count;k++)if(Handoff.main[k]==port)channel=k+1;
        check(channel>0 && latest[channel]!=0);
        old=latest[channel];
        start=stamp;
        left=Handoff.extra-System.nanoTime();
    }
    static void after(boolean ok) {
        check(channel>0);
        if(Life.step>=1 && Life.step<=1536) {
            long end=Handoff.extra-System.nanoTime();
            turn.println(Life.step+","+channel+","+Handoff.arm+","+old+","+latest[channel]+","+(ok?1:0)
                +","+(Handoff.normal-start)+","+(Handoff.extra-start)+","+left+","+end);
        }
        channel=0;
    }
    static void row(int event,int n,int a,int b) {
        if(step>=1 && step<=1536)gate.println(step+","+event+","+n+","+a+","+b);
    }
    public static void begin(int size) {
        check(!active);
        active=true;
        step=Life.step;credit=Math.max(0,size-2000);count=run=streak=last=decision=0;
        permitted=empty=false;
        row(1,size,credit,0);
    }
    static void flush() {
        if(streak!=0)row(2,streak,last,0);
        streak=0;
    }
    public static void test(boolean allowed,int remaining) {
        check(active && !empty && remaining==credit-count && count==run);
        int v=allowed?1:0;
        if(v!=last)flush();
        last=v;streak++;
        permitted=allowed || remaining>0;
    }
    public static void poll(Object item) {
        check(active && permitted && count==run);
        if(item==null)empty=true;
        else count++;
    }
    public static void saw(boolean ready,Object holder) {
        check(active && count==run+1 && decision==run);
        decision++;
        eligible=ready;
        if(ready) {
            Life.Node node=Life.ledger.get(holder);
            shape=-1;tests=effects=0;
            row(3,count,node.id,node.epoch);
        }
    }
    public static void chunk(Object item) {shape=item==null?0:1;}
    public static void full(boolean value) {
        check(shape>0 && (tests==0 || value==(shape==2)));
        shape=value?2:1;
        tests++;
    }
    public static void side(int code) {effects=10*effects+code;}
    public static void ran() {
        check(count==run+1 && decision==count);
        if(eligible)row(5,shape,tests,effects);
        run++;
    }
    public static void finish() {
        check(active && (permitted==empty) && count==run && run==decision);
        flush();
        row(4,count,empty?1:0,credit-count);
        active=false;
    }
    public byte[] transform(ClassLoader loader,String name,Class<?> type,ProtectionDomain pd,byte[] data) {
        if(!"aqb".equals(name))return null;
        var reader=new ClassReader(data);
        var writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        reader.accept(new ClassVisitor(ASM8,writer) {
            public MethodVisitor visitMethod(int access,String n,String d,String sig,String[] ex) {
                var mv=super.visitMethod(access,n,d,sig,ex);
                if(n.equals("a") && d.equals("(Lapz;J)V"))return new MethodVisitor(ASM8,mv) {
                    void event(String key,String desc) {
                        super.visitMethodInsn(INVOKESTATIC,SELF,key,desc,false);sites++;
                    }
                    public void visitTypeInsn(int op,String type) {
                        super.visitTypeInsn(op,type);
                        if(op==INSTANCEOF && type.equals("dvi")){
                            visitInsn(DUP);event("full","(Z)V");
                        }
                    }
                    public void visitMethodInsn(int op,String owner,String key,String desc,boolean face) {
                        super.visitMethodInsn(op,owner,key,desc,face);
                        if(owner.equals("apz") && key.equals("p") && desc.equals("()Lduy;")) {
                            visitInsn(DUP);event("chunk","(Ljava/lang/Object;)V");
                        }
                        int code=switch(owner+"."+key+desc) {
                            case "aqx.a(Ldcd;)V" -> 1;
                            case "aqx.b()V" -> 2;
                            case "ard.a(Ldcd;Ldvz;)V" -> 3;
                            case "it/unimi/dsi/fastutil/longs/Long2LongMap.remove(J)J" -> 4;
                            default -> 0;
                        };
                        if(code>0){visitInsn(ICONST_0+code);event("side","(I)V");}
                    }
                };
                if(!n.equals("b") || !d.equals("(Ljava/util/function/BooleanSupplier;)V"))return mv;
                return new MethodVisitor(ASM8,mv) {
                    int calls;
                    void probe(String key,String desc) {
                        super.visitMethodInsn(INVOKESTATIC,SELF,key,desc,false);
                        sites++;
                    }
                    public void visitMethodInsn(int op,String owner,String key,String desc,boolean face) {
                        super.visitMethodInsn(op,owner,key,desc,face);
                        if(owner.equals("java/util/Queue") && key.equals("size")){
                            visitInsn(DUP);probe("begin","(I)V");
                        }
                        if(owner.equals("java/util/function/BooleanSupplier") && ++calls==2) {
                            visitInsn(DUP);visitVarInsn(ILOAD,5);probe("test","(ZI)V");
                        }
                        if(owner.equals("java/util/Queue") && key.equals("poll")){
                            visitInsn(DUP);probe("poll","(Ljava/lang/Object;)V");
                        }
                        if(owner.equals("java/lang/Runnable") && key.equals("run"))probe("ran","()V");
                    }
                    public void visitInsn(int op) {
                        if(op==RETURN)probe("finish","()V");
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        return writer.toByteArray();
    }
}

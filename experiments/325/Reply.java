package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.*;
import java.util.concurrent.CompletableFuture;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Distinguish the stage returned by handle from a holder slot even for the same source. */
public final class Reply implements ClassFileTransformer {
    static final String SELF="chronon/live/Reply", O="Ljava/lang/Object;";
    static final Map<CompletableFuture<?>,Integer> ids=new WeakHashMap<>();
    static final ThreadLocal<Full.Entry> submitting=new ThreadLocal<>();
    static int next,sites;
    static PrintWriter out;
    static volatile Object unloaded;
    static void setup(Instrumentation vm) {
        try {out=new PrintWriter(new BufferedWriter(new FileWriter("reply325.csv"),1<<20));}
        catch(IOException ex) {throw new UncheckedIOException(ex);}
        out.println("step,ns,event,fid,node,work,task,seq,result");
        vm.addTransformer(new Reply());
        Runtime.getRuntime().addShutdownHook(new Thread(()->{
            synchronized(Life.class) {write("end",0,0,0,0,0,sites);out.close();}
        }));
    }
    static void write(String event,int id,int node,int work,int task,int seq,int result) {
        out.println(Life.step+","+(System.nanoTime()-Life.zero)+","+event+","+id+","+node+","+work+","+task+","+seq+","+result);
    }
    static int id(CompletableFuture<?> f) {
        // Plain CompletableFuture inherits Object.equals/hashCode. Do not retain completed chunks.
        if(f.getClass()!=CompletableFuture.class)throw new IllegalStateException("foreign Future");
        return ids.computeIfAbsent(f,x->++next);
    }
    public static void unloaded(Object value) {unloaded=value;}
    static void submitted(Full.Entry e) {
        if(submitting.get()!=null)throw new IllegalStateException("overlapping FULL requests");
        submitting.set(e);
    }
    public static void handle(Object f,Object node) {
        Full.Entry e=submitting.get();
        if(e==null)return;
        submitting.remove();
        if(e.n()!=node)throw new IllegalStateException("unexpected producer");
        synchronized(Life.class) {write("handle",id((CompletableFuture<?>)f),e.n().id,e.id(),0,0,0);}
    }
    public static void slot(Object f,Object node,int level) {
        if(level==11)synchronized(Life.class) {write("slot",id((CompletableFuture<?>)f),((Life.Node)node).id,0,0,0,0);}
    }
    public static void retire(Object f,Object node,int level,int reason) {
        if(level==11)synchronized(Life.class) {write("retire",id((CompletableFuture<?>)f),((Life.Node)node).id,0,0,0,reason);}
    }
    public static void completed(boolean won,Object f,Object node,int level,int publishing) {
        if(level!=11)return;
        synchronized(Life.class) {
            Full.Entry e=Full.stack.get().peek();
            int work=e!=null && e.n()==node?e.id():0;
            write(publishing==1?"publish":"drop",id((CompletableFuture<?>)f),((Life.Node)node).id,work,0,0,won?1:0);
        }
    }
    static void waiting(Life.Task t,Dependency.Wait w,boolean resumed) {
        Dependency.Source s=w.sources.get(w.key);
        if(s==null || s.level()!=11)return;
        int result=0;
        if(resumed) {
            int state=Life.status(w.key);
            if(state==1) {
                Object x=w.key.getNow(null);
                result=x!=null && x==unloaded?2:x!=null && x.getClass().getName().equals("aqc$b")?1:5;
            } else result=state==3?4:state==2?3:0;
        }
        write(resumed?"answer":"wait",id(w.key),s.holder().id,0,t.id,w.sequence,result);
    }
    public byte[] transform(ClassLoader cl,String name,Class<?> type,ProtectionDomain pd,byte[] data) {
        if(!"aqn".equals(name))return null;
        var reader=new ClassReader(data);
        var writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        reader.accept(new ClassVisitor(ASM8,writer) {
            public MethodVisitor visitMethod(int flags,String n,String d,String sig,String[] ex) {
                var base=super.visitMethod(flags,n,d,sig,ex);
                boolean generate=d.startsWith("(Ldwc;Laqm;Lazi;)"), success=d.equals("(Ldvz;Lduy;)V");
                return new MethodVisitor(ASM8,base) {
                    void load(int i) {mv.visitVarInsn(ALOAD,i);}
                    void node() {load(0);mv.visitFieldInsn(GETFIELD,"aqn","chronon236",O);}
                    void call(String key,String args) {
                        mv.visitMethodInsn(INVOKESTATIC,SELF,key,"("+args+")V",false);
                        sites++;
                    }
                    public void visitFieldInsn(int op,String owner,String field,String desc) {
                        if(n.equals("<clinit>") && op==PUTSTATIC && owner.equals("aqn") && field.equals("b")) {
                            mv.visitInsn(DUP);call("unloaded",O);
                        }
                        super.visitFieldInsn(op,owner,field,desc);
                    }
                    public void visitMethodInsn(int op,String owner,String method,String desc,boolean face) {
                        if(owner.equals("aqn") && desc.equals("(ILjava/util/concurrent/CompletableFuture;)V")) {
                            boolean lower=d.equals("(Ldvz;Ldvz;)V");
                            load(lower?6:4);node();mv.visitVarInsn(ILOAD,lower?5:2);
                            mv.visitInsn(lower?ICONST_1:ICONST_2);call("retire",O+O+"II");
                        }
                        super.visitMethodInsn(op,owner,method,desc,face);
                        if(generate && owner.equals("java/util/concurrent/CompletableFuture") && method.equals("handle")) {
                            mv.visitInsn(DUP);node();call("handle",O+O);
                        }
                        if(generate && owner.equals("aqn") && method.equals("c")) {
                            mv.visitInsn(DUP);node();load(1);
                            mv.visitMethodInsn(INVOKEVIRTUAL,"dwc","a","()Ldvz;",false);
                            mv.visitMethodInsn(INVOKEVIRTUAL,"dvz","b","()I",false);
                            call("slot",O+O+"I");
                        }
                        if(owner.equals("java/util/concurrent/CompletableFuture") && method.equals("complete")) {
                            mv.visitInsn(DUP);load(success?5:2);node();mv.visitVarInsn(ILOAD,success?4:1);
                            mv.visitInsn(success?ICONST_1:ICONST_0);call("completed","Z"+O+O+"II");
                        }
                    }
                };
            }
        },0);
        return writer.toByteArray();
    }
}

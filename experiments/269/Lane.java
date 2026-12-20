package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Trace the original ChunkMap.C worldgen ports. No wrapping of a runnable or future. */
public final class Lane implements ClassFileTransformer {
    static final String SELF="chronon/live/Lane", O="Ljava/lang/Object;";
    static final IdentityHashMap<Object,Port> ports=new IdentityHashMap<>();
    static final IdentityHashMap<Object,Turn> functions=new IdentityHashMap<>(), replies=new IdentityHashMap<>();
    static final ThreadLocal<Turn> active=new ThreadLocal<>();
    static final List<Turn> sample=new ArrayList<>();
    static int serial;
    static final class Port {
        final int id=ports.size()+1;
        int seq;
        Batch latest;
    }
    static final class Batch {
        int seq,size;
        long poll,all;
        Batch(Port p){seq=++p.seq;poll=Scans.now();}
    }
    static final class Turn {
        int id=++serial,x,z,status,port,priority;
        long origin=Scans.now(),added,ask,run,enter,reply,thread;
        Object task;
        Batch batch;
    }
    static void require(boolean value){if(!value)throw new IllegalStateException("generation lane");}
    static void setup(Instrumentation vm){
        vm.addTransformer(new Lane());
        Runtime.getRuntime().addShutdownHook(new Thread(Lane::save));
    }
    static synchronized void save(){
        try(var out=new PrintWriter("lane.csv","UTF-8")){
            out.println("id,x,z,status,priority,port,batch,size,origin,added,poll,ask,run,enter,reply,all,thread");
            for(Turn t:sample) {
                Batch b=t.batch;
                out.println(t.id+","+t.x+","+t.z+","+t.status+","+t.priority+","+t.port+","+b.seq+","+b.size+","+
                    t.origin+","+t.added+","+b.poll+","+t.ask+","+t.run+","+t.enter+","+t.reply+","+b.all+","+t.thread);
            }
            if(out.checkError())throw new IOException("lane log");
        }catch(IOException e){throw new UncheckedIOException(e);}
    }
    public static synchronized void bind(Object p){require(ports.put(p,new Port())==null);}
    public static synchronized void origin(Object fn,Object token,int status){
        Turn t=new Turn();t.task=token;t.status=status;
        require(functions.put(fn,t)==null);
    }
    public static synchronized void added(Object p,Object fn,long pos,int priority){
        Port port=ports.get(p);
        if(port==null)return;
        Turn t=functions.get(fn);
        require(t!=null && t.added==0);
        t.port=port.id;t.x=(int)pos;t.z=(int)(pos>>>32);t.priority=priority;t.added=Scans.now();
    }
    public static synchronized void batch(Object p,boolean all){
        Port port=ports.get(p);
        if(port==null)return;
        Batch last=port.latest;
        if(all){
            require(last!=null && last.size>0 && last.all==0);
            last.all=Scans.now();
        }else{
            require(last==null || last.size==0 || last.all!=0);
            port.latest=new Batch(port);
        }
    }
    public static synchronized void ask(Object reply,Object p,Object fn){
        Port port=ports.get(p);
        if(port==null)return;
        Turn t=functions.remove(fn);
        require(t!=null && t.port==port.id && replies.put(reply,t)==null);
        t.batch=port.latest;t.batch.size++;t.ask=Scans.now();
        if(Visit.tick>=120 && Visit.tick<=248)sample.add(t);
    }
    public static synchronized void run(Object reply){
        Turn t=replies.remove(reply);
        if(t==null)return;
        require(active.get()==null);
        t.thread=Thread.currentThread().threadId();t.run=Scans.now();active.set(t);
    }
    public static void enter(Object token){
        Turn t=active.get();
        require(t!=null && t.task==token);
        t.enter=Scans.now();t.task=null;
    }
    public static void reply(){
        Turn t=active.get();
        if(t!=null){require(t.enter!=0);t.reply=Scans.now();active.remove();}
    }
    static int turn(){Turn t=active.get();return t==null?0:t.id;}
    public byte[] transform(ClassLoader cl,String name,Class<?> type,ProtectionDomain domain,byte[] data){
        if(!Set.of("aqb","aqe","bpj").contains(name))return null;
        var r=new ClassReader(data);
        var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w){
            public MethodVisitor visitMethod(int flags,String n,String d,String sig,String[] ex){
                var mv=super.visitMethod(flags,n,d,sig,ex);
                String m=name+"."+n+d;
                return new MethodVisitor(ASM8,mv){
                    void load(int i){mv.visitVarInsn(ALOAD,i);}
                    void call(String name,String args){mv.visitMethodInsn(INVOKESTATIC,SELF,name,"("+args+")V",false);}
                    public void visitCode(){
                        super.visitCode();
                        switch(m){
                            case "aqb.b(Lapy;)V" -> {load(1);call("enter",O);}
                            case "aqe.b(Laqd;Lbpj;)V" -> {load(2);mv.visitInsn(ICONST_0);call("batch",O+"Z");}
                            case "aqe.a(Laqd;Lbpj;Ljava/lang/Void;)V" -> {load(2);mv.visitInsn(ICONST_1);call("batch",O+"Z");}
                            case "aqe.b(Ljava/lang/Runnable;Lbpj;)V" -> {load(1);call("run",O);}
                        }
                    }
                    public void visitFieldInsn(int op,String o,String k,String desc){
                        super.visitFieldInsn(op,o,k,desc);
                        if(name.equals("aqb") && o.equals("aqb") && op==PUTFIELD && k.equals("C")){
                            load(18);call("bind",O);
                        }
                    }
                    public void visitMethodInsn(int op,String o,String k,String desc,boolean face){
                        if(m.equals("bpj.b(Ljava/util/function/Function;)Ljava/util/concurrent/CompletableFuture;")
                            && o.equals("java/util/function/Function") && k.equals("apply")){
                            mv.visitInsn(DUP);load(0);load(1);call("ask",O+O+O);
                        }
                        if(m.equals("aqe.b(Ljava/lang/Runnable;Lbpj;)V") && o.equals("bpj"))call("reply","");
                        super.visitMethodInsn(op,o,k,desc,face);
                        if(m.equals("aqb.a(Lapy;)V") && o.equals("aqe") && desc.endsWith(")Laqe$a;")){
                            mv.visitInsn(DUP);mv.visitFieldInsn(GETFIELD,"aqe$a","a","Ljava/util/function/Function;");
                            load(1);load(1);mv.visitFieldInsn(GETFIELD,"apy","a","Ldvz;");
                            mv.visitMethodInsn(INVOKEVIRTUAL,"dvz","b","()I",false);
                            call("origin",O+O+"I");
                        }
                        if(m.equals("aqe.a(Lbpj;Ljava/util/function/IntSupplier;JLjava/util/function/Function;Z)V")
                            && o.equals("aqd") && desc.equals("(Ljava/util/Optional;JI)V")){
                            load(1);load(5);mv.visitVarInsn(LLOAD,3);mv.visitVarInsn(ILOAD,8);call("added",O+O+"JI");
                        }
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

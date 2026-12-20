package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Follow the existing main-thread channels, without creating new requests or completions. */
public final class Dispatch implements ClassFileTransformer {
    static final String SELF="chronon/live/Dispatch", O="Ljava/lang/Object;";
    static final IdentityHashMap<Object,Integer> ports=new IdentityHashMap<>(), queues=new IdentityHashMap<>();
    static final IdentityHashMap<Object,Object> sorters=new IdentityHashMap<>();
    static final IdentityHashMap<Object,Work> functions=new IdentityHashMap<>(), replies=new IdentityHashMap<>();
    static final PrintWriter out=open();
    static int serial;
    static final class Work {
        final int id,kind,full;
        final Object original;
        final Life.Node holder;
        int port;
        Work(Object r,Life.Node h,int k) {
            id=++serial;original=r;holder=h;kind=k;
            full=k==0?Full.queue.get(r).id():0;
        }
    }
    static PrintWriter open() {
        try {return new PrintWriter(new BufferedWriter(new FileWriter("dispatch.csv"),1<<20));}
        catch(IOException e){throw new UncheckedIOException(e);}
    }
    static void setup(Instrumentation jvm) {
        out.println("step,ns,ch,event,id,a,b,c");
        Runtime.getRuntime().addShutdownHook(new Thread(()->{
            synchronized(Life.class) {
                row(0,"end",serial,functions.size(),replies.size(),ports.size());
                out.close();
            }
        }));
        jvm.addTransformer(new Dispatch());
    }
    static void row(int ch,String event,long id,int a,int b,int c) {
        out.println(Life.step+","+(System.nanoTime()-Life.zero)+","+ch+","+event+","+id+","+a+","+b+","+c);
    }
    static void check(boolean ok) {if(!ok)throw new IllegalStateException("main channel identity");}
    public static void bind(Object sorter,Object port) {
        synchronized(Life.class) {
            int ch=ports.size()+1;
            check(ports.put(port,ch)==null && sorters.put(port,sorter)==null);
            row(ch,"bind",0,0,0,0);
        }
    }
    public static void origin(Object fn,Object r,Object node,int kind) {
        synchronized(Life.class) {
            Life.Node n=(Life.Node)node;
            Work w=new Work(r,n,kind);
            check(functions.put(fn,w)==null);
            row(0,"origin",w.id,w.kind,w.full,n.id);
        }
    }
    public static void receive(Object sorter,Object port,Object fn,long key) {
        synchronized(Life.class) {
            Integer ch=ports.get(port);
            if(ch==null)return;
            check(sorter==sorters.get(port));
            Work w=functions.get(fn);
            check(w!=null && w.port==0 && w.holder.x==(int)key && w.holder.z==(int)(key>>>32));
            w.port=ch;
            row(ch,"receive",w.id,(int)key,(int)(key>>>32),w.holder.epoch);
        }
    }
    public static void add(Object port,Object queue,Object fn,int level) {
        synchronized(Life.class) {
            Integer ch=ports.get(port);
            if(ch==null)return;
            Work w=functions.get(fn);
            check(w!=null && ch==w.port && queues.computeIfAbsent(queue,k->ch).equals(ch));
            row(ch,"add",w.id,level,w.holder.epoch,0);
        }
    }
    public static void move(Object queue,Object list,long key,int from,int to) {
        if(list==null)return;
        synchronized(Life.class) {
            Integer ch=queues.get(queue);
            if(ch!=null) row(ch,"move",key,from,to,((List<?>)list).size());
        }
    }
    public static void picked(Object queue,Object list,long key,int level) {
        synchronized(Life.class) {
            Integer ch=queues.get(queue);
            if(ch!=null) row(ch,"pick",key,level,((List<?>)list).size(),0);
        }
    }
    public static void batch(Object port,String phase) {
        synchronized(Life.class) {
            Integer ch=ports.get(port);
            if(ch!=null)row(ch,phase,0,0,0,0);
        }
    }
    public static void popped(Object stream,Object port) {
        if(stream==null)batch(port,"empty");
    }
    public static void ask(Object reply,Object port,Object fn) {
        synchronized(Life.class) {
            if(!ports.containsKey(port))return;
            Work w=functions.remove(fn);
            check(w!=null && w.port==ports.get(port) && replies.put(reply,w)==null);
            row(w.port,"ask",w.id,w.holder.epoch,0,0);
        }
    }
    public static void action(Object reply,Object r,String phase) {
        synchronized(Life.class) {
            Work w="done".equals(phase)?replies.remove(reply):replies.get(reply);
            if(w==null)return;
            check(r==null || w.original==r);
            row(w.port,phase,w.id,w.holder.epoch,0,0);
        }
    }

    public byte[] transform(ClassLoader cl,String name,Class<?> type,ProtectionDomain pd,byte[] data) {
        if(!Set.of("aqb","aqd","aqe","dwb","bpj","bpj$1").contains(name))return null;
        ClassReader reader=new ClassReader(data);
        var writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        reader.accept(new ClassVisitor(ASM8,writer) {
            public MethodVisitor visitMethod(int flags,String n,String d,String sig,String[] ex) {
                var base=super.visitMethod(flags,n,d,sig,ex);
                String m=name+"."+n+d;
                boolean pop=m.equals("aqe.b(Laqd;Lbpj;)V");
                return new MethodVisitor(ASM8,base) {
                    void load(int i) {mv.visitVarInsn(ALOAD,i);}
                    void call(String key,String args) {mv.visitMethodInsn(INVOKESTATIC,SELF,key,"("+args+")V",false);}
                    void batch(int i,String what) {load(i);mv.visitLdcInsn(what);call("batch",O+"Ljava/lang/String;");}
                    void act(int i,int r,String what) {
                        load(i);if(r<0)mv.visitInsn(ACONST_NULL);else load(r);
                        mv.visitLdcInsn(what);call("action",O+O+"Ljava/lang/String;");
                    }
                    void fn() {mv.visitFieldInsn(GETFIELD,"aqe$a","a","Ljava/util/function/Function;");}
                    void source(int r,int holder,int kind) {
                        mv.visitInsn(DUP);fn();load(r);load(holder);
                        mv.visitFieldInsn(GETFIELD,"aqn","chronon236",O);
                        mv.visitInsn(ICONST_0+kind);call("origin",O+O+O+"I");
                    }
                    public void visitCode() {
                        super.visitCode();
                        switch(m) {
                            case "aqe.a(Lbpj;ZLaqe$a;)V" -> {
                                load(0);load(1);load(3);fn();load(3);
                                mv.visitFieldInsn(GETFIELD,"aqe$a","b","J");call("receive",O+O+O+"J");
                            }
                            case "aqe.a(Laqd;Lbpj;)V" -> batch(2,"schedule");
                            case "aqe.b(Laqd;Lbpj;)V" -> batch(2,"poll");
                            case "aqe.a(Laqd;Lbpj;Ljava/lang/Void;)V" -> batch(2,"all");
                            case "aqe.a(Ljava/lang/Runnable;Lbpj;)Ljava/lang/Runnable;" -> act(1,0,"wrap");
                            case "aqe.b(Ljava/lang/Runnable;Lbpj;)V" -> act(1,0,"run");
                            case "bpj$1.a(Ljava/lang/Object;)V" -> act(0,-1,"ack");
                        }
                    }
                    public void visitVarInsn(int op,int i) {
                        super.visitVarInsn(op,i);
                        if(op==ISTORE && i==8 && m.equals("aqe.a(Lbpj;Ljava/util/function/IntSupplier;JLjava/util/function/Function;Z)V")) {
                            load(1);load(7);load(5);mv.visitVarInsn(ILOAD,8);call("add",O+O+O+"I");
                        }
                        if(op==ASTORE && i==5 && m.equals("aqd.a(ILdcd;I)V")) {
                            load(0);load(5);load(2);mv.visitMethodInsn(INVOKEVIRTUAL,"dcd","a","()J",false);
                            mv.visitVarInsn(ILOAD,1);mv.visitVarInsn(ILOAD,3);call("move",O+O+"JII");
                        }
                        if(op==ASTORE && i==5 && m.equals("aqd.a()Ljava/util/stream/Stream;")) {
                            load(0);load(5);mv.visitVarInsn(LLOAD,3);mv.visitVarInsn(ILOAD,1);call("picked",O+O+"JI");
                        }
                    }
                    public void visitFieldInsn(int op,String owner,String key,String desc) {
                        super.visitFieldInsn(op,owner,key,desc);
                        if(name.equals("aqb") && owner.equals("aqb") && op==PUTFIELD && key.equals("D")) {
                            load(0);mv.visitFieldInsn(GETFIELD,"aqb","B","Laqe;");load(19);call("bind",O+O);
                        }
                    }
                    public void visitMethodInsn(int op,String owner,String method,String desc,boolean face) {
                        boolean ask=m.equals("bpj.b(Ljava/util/function/Function;)Ljava/util/concurrent/CompletableFuture;");
                        if(ask && owner.equals("java/util/function/Function") && method.equals("apply")) {
                            mv.visitInsn(DUP);load(0);load(1);call("ask",O+O+O);
                        }
                        if(ask && owner.equals("bpj") && desc.equals("(Ljava/lang/Object;)V"))batch(0,"send");
                        if(pop && owner.equals("java/util/concurrent/CompletableFuture") && method.equals("thenAccept"))
                            batch(2,"listen");
                        if(m.equals("aqe.b(Ljava/lang/Runnable;Lbpj;)V") && owner.equals("bpj"))act(1,0,"reply");
                        super.visitMethodInsn(op,owner,method,desc,face);
                        if(pop && owner.equals("aqd") && desc.equals("()Ljava/util/stream/Stream;")) {
                            mv.visitInsn(DUP);load(2);call("popped",O+O);
                        }
                        if(owner.equals("aqe") && desc.endsWith(")Laqe$a;")) {
                            if(m.equals("dwb.a(Ldwe;Ldcd;Laqn;Ljava/lang/Runnable;)V"))source(3,2,0);
                            if(m.equals("aqb.a(Lapz;Ljava/lang/Runnable;)V"))source(2,1,1);
                            if(m.equals("aqb.b(Lapz;Ljava/lang/Runnable;)V"))source(2,1,2);
                        }
                    }
                    public void visitInsn(int op) {
                        if(op==RETURN && m.equals("bpj$1.a(Ljava/lang/Object;)V"))act(0,-1,"done");
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        return writer.toByteArray();
    }
}

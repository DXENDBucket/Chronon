package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Observer in isolated servers only. Never registers a dependent on a game future. */
public final class Life implements ClassFileTransformer {
    static final String SELF="chronon/live/Life", OBJ="Ljava/lang/Object;", CF="Ljava/util/concurrent/CompletableFuture;";
    static final AtomicInteger ids=new AtomicInteger(), sites=new AtomicInteger();
    static volatile int step=-1;
    static final long zero=System.nanoTime();
    static PrintWriter out;
    static final ThreadLocal<Task> scope=new ThreadLocal<>();
    static final IdentityHashMap<Object,Node> ledger=new IdentityHashMap<>();
    static final class Task {
        final int id=ids.incrementAndGet(), x,z,r,goal;
        boolean watched;
        Task(int x,int z,int r,int goal) { this.x=x;this.z=z;this.r=r;this.goal=goal; }
    }
    static final class Node {
        final int id=ids.incrementAndGet(),x,z;
        int epoch,writes;
        volatile int open;
        boolean pending;
        Node(int x,int z) { this.x=x;this.z=z; }
    }
    static void premain(Instrumentation jvm) {
        try {
            out=new PrintWriter(new BufferedWriter(new FileWriter("life236.csv"),1<<20));
            out.println("step,ns,event,id,epoch,x,z,a,b,c");
        } catch(IOException ex) {throw new UncheckedIOException(ex);}
        Runtime.getRuntime().addShutdownHook(new Thread(()->{
            synchronized(Life.class) {
                row("end",null,sites.get(),ledger.size(),0);
                out.close();
            }
        }));
        jvm.addTransformer(new Life());
    }
    static void row(String what,Node n,int a,int b,int c) {
        out.println(step+","+(System.nanoTime()-zero)+","+what+","+
            (n==null?"0,0,0,0":n.id+","+n.epoch+","+n.x+","+n.z)+","+a+","+b+","+c);
    }
    public static Object node(int x,int z) {return new Node(x,z);}
    public static void start(int x,int z,int r,int goal) {
        if(scope.get()!=null) throw new IllegalStateException("nested lease");
        scope.set(new Task(x,z,r,goal));
    }
    public static Object created() {
        Task t=scope.get(); scope.remove(); return t;
    }
    public static void releasing(Object task) {scope.set((Task)task);}
    public static void released() {scope.remove();}
    public static void ref(int count,Object node,int sign) {
        Node n=(Node)node;
        if(n.open==0) return;
        Task t=scope.get();
        synchronized(Life.class) {
            if(t!=null && !t.watched) {
                t.watched=true;
                out.println(step+","+(System.nanoTime()-zero)+",task,"+t.id+",0,"+t.x+","+t.z+","+t.r+","+t.goal+",0");
            }
            row(sign==1?"acq":"rel",n,t==null?0:t.id,count,n.pending?1:0);
        }
    }
    public static void state(Object task,int op,CompletableFuture<?> f) {
        Task t=(Task)task;
        if(t!=null && t.watched) synchronized(Life.class) {
            row("state",null,t.id,op,status(f));
        }
    }
    static int status(CompletableFuture<?> f) {
        return f==null?-1:!f.isDone()?0:f.isCancelled()?3:f.isCompletedExceptionally()?2:1;
    }
    public static synchronized void issue(Object key,Object node) {
        Node n=(Node)node;
        ledger.put(key,n);
        n.epoch++; n.open++; n.pending=true;
        row("issue",n,n.open,n.writes,0);
    }
    public static synchronized void revive(Object key) {
        if(key==null) return;
        Node n=ledger.get(key);
        if(n==null) { row("unknown",null,0,0,0); return; }
        n.pending=false;
        row("revive",n,n.open,n.writes,0);
    }
    public static void write(Object node,CompletableFuture<?> f) {
        Node n=(Node)node;
        if(n!=null && n.open!=0) synchronized(Life.class) {
            row("swap",n,++n.writes,status(f),0);
        }
    }
    static synchronized void arm(Object key,CompletableFuture<?> f) {
        Node n=ledger.get(key);
        row("attach",n,n.open,n.writes,status(f));
    }
    static synchronized void fail(Object key,int ref) {
        Node n=ledger.get(key);
        row("fail",n,ref,n.pending?1:0,n.open);
    }
    static synchronized void total(Object key,int count) {
        row("polls",ledger.get(key),count,0,0);
    }
    public static synchronized void result(boolean removed,Object key) {
        Node n=ledger.get(key);
        row("ready",n,removed?1:0,n.pending?1:0,n.open);
        if(removed) n.pending=false;
        n.open--;
    }
    public static synchronized void effect(boolean ok,Object key,int kind) {
        row(kind==0?"save":"unload",ledger.get(key),ok?1:0,0,0);
    }
    static synchronized void next(int index) {
        if(index==0) row("begin",null,sites.get(),0,0);
        // Retain identities until the last row of the interval, including successful removals.
        ledger.values().removeIf(n->n.open==0);
        step=index+1;
    }
    public byte[] transform(ClassLoader cl,String name,Class<?> type,ProtectionDomain pd,byte[] data) {
        if(!Set.of("aqb","apz","aqn","apy").contains(name)) return null;
        ClassReader reader=new ClassReader(data);
        ClassWriter writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        reader.accept(new ClassVisitor(ASM8,writer) {
            public void visitEnd() {
                if(name.equals("aqn") || name.equals("apy"))
                    super.visitField(ACC_PUBLIC|ACC_SYNTHETIC,"chronon236",OBJ,null,null).visitEnd();
                super.visitEnd();
            }
            public MethodVisitor visitMethod(int access,String method,String desc,String sig,String[] exceptions) {
                var base=super.visitMethod(access,method,desc,sig,exceptions);
                String k=name+"."+method+desc;
                boolean factory=k.equals("apy.a(Laqm;Ldvz;Ldcd;)Lapy;"),
                        callback=k.equals("aqb.a(Lapz;J)V"), release=k.equals("apy.e()V");
                return new MethodVisitor(ASM8,base) {
                    void load(int i){mv.visitVarInsn(ALOAD,i);}
                    void pos(int i) {
                        load(i); mv.visitFieldInsn(GETFIELD,"dcd","e","I");
                        load(i); mv.visitFieldInsn(GETFIELD,"dcd","f","I");
                    }
                    void get(String cls,int i) {load(i); mv.visitFieldInsn(GETFIELD,cls,"chronon236",OBJ);}
                    void call(String n,String d) {
                        mv.visitMethodInsn(INVOKESTATIC,SELF,n,d,false);
                        sites.incrementAndGet();
                    }
                    void change(int i,boolean waiting) {
                        get("apy",0); mv.visitInsn(ICONST_0+i);
                        if(!waiting) mv.visitInsn(ACONST_NULL);
                        call(waiting?"paused":"state",waiting?"("+CF+OBJ+"I)V":"("+OBJ+"I"+CF+")V");
                    }
                    public void visitFrame(int kind,int count,Object[] locals,int depth,Object[] stack) {
                        // Mojang marks the still unmodified holder parameter dead after remove.
                        if(callback && count>=5 && TOP.equals(locals[1])) locals[1]="apz";
                        super.visitFrame(kind,count,locals,depth,stack);
                    }
                    public void visitCode() {
                        super.visitCode();
                        if(k.equals("apy.a()"+CF)) change(1,false);
                        if(k.equals("apy.b()V")) change(2,false);
                    }
                    public void visitVarInsn(int op,int i) {
                        super.visitVarInsn(op,i);
                        if(factory && op==ISTORE && i==3) {
                            pos(2); mv.visitVarInsn(ILOAD,3); load(1);
                            mv.visitMethodInsn(INVOKEVIRTUAL,"dvz","b","()I",false);
                            call("start","(IIII)V");
                        }
                    }
                    public void visitInsn(int op) {
                        if(factory && op==ARETURN) {
                            mv.visitInsn(DUP); call("created","()"+OBJ);
                            mv.visitFieldInsn(PUTFIELD,"apy","chronon236",OBJ);
                        }
                        if(k.equals("aqn.<init>(Ldcd;)V") && op==RETURN) {
                            load(0); pos(1); call("node","(II)"+OBJ);
                            mv.visitFieldInsn(PUTFIELD,"aqn","chronon236",OBJ);
                        }
                        if(k.equals("apy.a()"+CF) && op==ARETURN) {mv.visitInsn(DUP);change(3,true);}
                        super.visitInsn(op);
                    }
                    public void visitFieldInsn(int op,String owner,String field,String d) {
                        super.visitFieldInsn(op,owner,field,d);
                        if(op==PUTFIELD && owner.equals("apz") && field.equals("w") && d.equals(CF)) {
                            get("aqn",0); load(0); mv.visitFieldInsn(GETFIELD,"apz","w",CF);
                            call("write","("+OBJ+CF+")V");
                        }
                    }
                    public void visitMethodInsn(int op,String owner,String method,String d,boolean face) {
                        boolean all=release && owner.equals("azi") && d.equals("(Ljava/util/function/Consumer;)V");
                        if(all) {get("apy",0); call("releasing","("+OBJ+")V");}
                        if(k.equals("aqb.b(Ljava/util/function/BooleanSupplier;)V") && d.equals("(JLapz;)V")) {
                            load(6);get("aqn",6);call("issue","("+OBJ+OBJ+")V");
                        }
                        super.visitMethodInsn(op,owner,method,d,face);
                        if(all) call("released","()V");
                        if((k.equals("aqn.m()V") || k.equals("aqn.n()V")) && method.endsWith("AndGet")) {
                            mv.visitInsn(DUP); get("aqn",0);
                            mv.visitInsn(k.equals("aqn.m()V")?ICONST_1:ICONST_M1);call("ref","(I"+OBJ+"I)V");
                        }
                        if(k.equals("aqb.a(JILapz;I)Lapz;") && method.equals("remove") && d.equals("(J)"+OBJ)) {
                            mv.visitInsn(DUP); call("revive","("+OBJ+")V");
                        }
                        if(callback && method.equals("remove") && d.equals("(J"+OBJ+")Z")) {
                            mv.visitInsn(DUP);load(1);call("result","(Z"+OBJ+")V");
                        }
                        if(callback && d.equals("(Lduy;)Z")) {
                            mv.visitInsn(DUP);load(1);mv.visitInsn(ICONST_0);call("effect","(Z"+OBJ+"I)V");
                        }
                        if(callback && d.equals("(Ldvi;)V") && owner.equals("aqu")) {
                            mv.visitInsn(ICONST_1);load(1);mv.visitInsn(ICONST_1);call("effect","(Z"+OBJ+"I)V");
                        }
                    }
                };
            }
        },ClassReader.EXPAND_FRAMES);
        return writer.toByteArray();
    }
    public static void paused(CompletableFuture<?> f,Object t,int op) {state(t,op,f);}
}

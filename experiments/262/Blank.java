package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.lang.reflect.Field;
import java.nio.IntBuffer;
import java.security.ProtectionDomain;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicLongArray;
import java.util.function.Consumer;
import java.util.stream.Stream;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** A lab-only certificate for a closed writer set. This does not serialize later arrivals. */
public final class Blank implements ClassFileTransformer {
    static final String SELF="chronon/live/Blank";
    static final int MASK=4095;
    static final AtomicLongArray issued=new AtomicLongArray(MASK+1),entered=new AtomicLongArray(MASK+1);
    static final class Writes {
        final java.util.concurrent.atomic.LongAdder total=new java.util.concurrent.atomic.LongAdder();
        final java.util.concurrent.atomic.LongAdder suspect=new java.util.concurrent.atomic.LongAdder();
    }
    static final ConcurrentHashMap<Object,Writes> monitored=new ConcurrentHashMap<>();
    public static void tag(Object worker,Object value){
        Writes w=monitored.get(worker);
        if(w==null)return;
        w.total.increment();
        if(value==null)return;
        try {
            Class<?> c=value.getClass();
            if((boolean)c.getMethod("b",String.class,int.class).invoke(value,"DataVersion",3)
                && (int)c.getMethod("h",String.class).invoke(value,"DataVersion")>=3441
                && !(boolean)c.getMethod("b",String.class,int.class).invoke(value,"blending_data",10))return;
        } catch(ReflectiveOperationException|RuntimeException ignored) {}
        w.suspect.increment();
    }
    static final ConcurrentHashMap<Object,Pass> first=new ConcurrentHashMap<>();
    static final ThreadLocal<Pass> building=new ThreadLocal<>(),reading=new ThreadLocal<>();
    static final ConcurrentLinkedQueue<Pass> log=new ConcurrentLinkedQueue<>();
    public static volatile Runnable beforeDecision,afterDecision,afterEdit,enqueued; // controlled storage fixture only
    public static volatile String mode;
    public static volatile boolean failOnce;
    public static void queued(){var a=enqueued;if(a!=null)a.run();}
    public static void fault() throws IOException {
        if(failOnce && reading.get()!=null){failOnce=false;throw new IOException("injected first scan");}
    }
    static File output;
    static class Pass {
        Writes writes;
        int rx,rz,stripe,old,slots,aborted;
        long epoch,start,ns;
        boolean submitted,accepted;
        String reason="no_header";
        boolean skip;
        Pass(Object w,int x,int z) {
            writes=monitored.computeIfAbsent(w,k->new Writes());
            rx=x;rz=z;stripe=key(w,x,z);epoch=issued.get(stripe);start=System.nanoTime();
        }
    }
    static int key(Object w,int x,int z){return (System.identityHashCode(w)+31*x+z)&MASK;}
    public static void write(Object w,int x,int z,boolean accept){
        (accept?entered:issued).incrementAndGet(key(w,x>>5,z>>5));
    }
    public static void edited(){var action=afterEdit;if(action!=null)action.run();}
    public static void bind(Object visitor) {
        Pass p=building.get();
        if(p!=null && !p.submitted){p.submitted=true;first.put(visitor,p);}
    }
    public static void check(Object visitor,Map<?,?> pending) {
        Pass p=first.remove(visitor);
        if(p==null)return;
        if(entered.get(p.stripe)!=p.epoch || issued.get(p.stripe)!=p.epoch){p.reason="writer";return;}
        try {
            if(!pending.isEmpty()) {
                Class<?> pos=pending.keySet().iterator().next().getClass();
                Field x=pos.getField("e"),z=pos.getField("f");
                for(Object k:pending.keySet())if((x.getInt(k)>>5)==p.rx && (z.getInt(k)>>5)==p.rz){
                    p.reason="pending";return;
                }
            }
        } catch(ReflectiveOperationException|RuntimeException e){p.reason="unknown";return;}
        reading.set(p);
    }
    public static void header(IntBuffer offsets) {
        Pass p=reading.get();
        if(p==null)return;
        if(offsets.limit()!=1024){p.reason="invalid";return;}
        for(int i=0;i<1024;i++)if(offsets.get(i)!=0)p.slots++;
        p.reason=p.slots==0?"blank":"present";
    }
    public static void clear(){reading.remove();}
    public static <T> void walk(Stream<T> stream,Consumer<T> original,Object worker,int rx,int rz,BitSet bits){
        var p=new Pass(worker,rx,rz);
        var cursor=stream.spliterator();
        building.set(p);
        try {
            if(!cursor.tryAdvance(original))throw new IllegalStateException("empty scan");
        } finally {building.remove();}
        var a=beforeDecision;if(a!=null)a.run();
        if(issued.get(p.stripe)!=p.epoch || entered.get(p.stripe)!=p.epoch)p.reason="writer";
        p.accepted=p.reason.equals("blank") && bits.isEmpty();
        p.skip=p.accepted && mode.equals("E");
        a=afterDecision;if(a!=null)a.run();
        if(!p.skip)cursor.forEachRemaining(original);
        p.old=bits.cardinality();
        if(p.accepted && p.old!=0)p.aborted=1;
        p.ns=System.nanoTime()-p.start;log.add(p);
    }
    static void save() {
        try(var w=new PrintWriter(output,"UTF-8")){
            w.println("mode,rx,rz,reason,seen,eligible,skip,old,aborted,epoch,ns,workerWrites,workerSuspect");
            for(var p:log)w.println(mode+","+p.rx+","+p.rz+","+p.reason+","+p.slots+","+(p.accepted?1:0)+","+
                (p.skip?1:0)+","+p.old+","+p.aborted+","+p.epoch+","+p.ns+","+p.writes.total.sum()+","+p.writes.suspect.sum());
            monitored.clear();
            if(w.checkError())throw new IOException();
        } catch(IOException e){throw new UncheckedIOException(e);}
    }
    public static void premain(String arg,Instrumentation vm) {
        int at=arg.indexOf(',');
        install(vm,arg.substring(0,at),new File(arg.substring(at+1)));
    }
    static void install(Instrumentation vm,String kind,File file) {
        if(!Set.of("B","S","E").contains(kind))throw new IllegalStateException(kind);
        mode=kind;output=file;
        if(!mode.equals("B"))vm.addTransformer(new Blank());
        Runtime.getRuntime().addShutdownHook(new Thread(Blank::save));
    }
    public byte[] transform(ClassLoader loader,String name,Class<?> cls,ProtectionDomain pd,byte[] data){
        if(!"dwl".equals(name) && !"dwp".equals(name))return null;
        var r=new ClassReader(data);var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w) {
            public MethodVisitor visitMethod(int flags,String n,String desc,String sign,String[] ex) {
                var mv=super.visitMethod(flags,n,desc,sign,ex);
                int k=switch(name+"."+n+desc) {
                    case "dwl.c(II)Ljava/util/BitSet;" -> 0;
                    case "dwl.a(Ldcd;Luv;)Ljava/util/concurrent/CompletableFuture;" -> 1;
                    case "dwl.b(Ldcd;Luv;)Lcom/mojang/datafixers/util/Either;" -> 2;
                    case "dwp.a(Ldcd;)Ljava/io/DataInputStream;" -> 3;
                    case "dwl.a(Ldcd;Lub;)Ljava/util/concurrent/CompletableFuture;" -> 4;
                    case "dwl.b(Ldcd;Lub;)Lcom/mojang/datafixers/util/Either;" -> 5;
                    default -> -1;
                };
                if(k<0)return mv;
                return new MethodVisitor(ASM8,mv) {
                    void call(String n,String d){mv.visitMethodInsn(INVOKESTATIC,SELF,n,d,false);}
                    public void visitCode(){
                        super.visitCode();
                        if(k==1){mv.visitVarInsn(ALOAD,2);call("bind","(Ljava/lang/Object;)V");}
                        if(k==2){
                            mv.visitVarInsn(ALOAD,2);mv.visitVarInsn(ALOAD,0);
                            mv.visitFieldInsn(GETFIELD,"dwl","e","Ljava/util/Map;");
                            call("check","(Ljava/lang/Object;Ljava/util/Map;)V");
                        }
                        if(k==3)call("fault","()V");
                        if(k==5){mv.visitVarInsn(ALOAD,0);mv.visitVarInsn(ALOAD,2);call("tag","(Ljava/lang/Object;Ljava/lang/Object;)V");}
                        if(k>=4) {
                            mv.visitVarInsn(ALOAD,0);
                            for(String field:new String[]{"e","f"}) {
                                mv.visitVarInsn(ALOAD,1);mv.visitFieldInsn(GETFIELD,"dcd",field,"I");
                            }
                            mv.visitInsn(k==5?ICONST_1:ICONST_0);call("write","(Ljava/lang/Object;IIZ)V");
                        }
                    }
                    public void visitMethodInsn(int op,String owner,String m,String d,boolean itf){
                        if(k==0 && owner.equals("java/util/stream/Stream") && m.equals("forEach")) {
                            mv.visitVarInsn(ALOAD,0);mv.visitVarInsn(ILOAD,1);mv.visitVarInsn(ILOAD,2);mv.visitVarInsn(ALOAD,5);
                            call("walk","(Ljava/util/stream/Stream;Ljava/util/function/Consumer;Ljava/lang/Object;IILjava/util/BitSet;)V");
                            return;
                        }
                        super.visitMethodInsn(op,owner,m,d,itf);
                    }
                    public void visitInsn(int op) {
                        if(op==ARETURN) {
                            if(k==1)call("queued","()V");
                            if(k==2)call("clear","()V");
                            if(k==3) {
                                mv.visitVarInsn(ALOAD,0);mv.visitFieldInsn(GETFIELD,"dwp","r","Ljava/nio/IntBuffer;");
                                call("header","(Ljava/nio/IntBuffer;)V");
                            }
                            if(k==5)call("edited","()V");
                        }
                        super.visitInsn(op);
                    }
                };
            }
        },0);return w.toByteArray();
    }
}

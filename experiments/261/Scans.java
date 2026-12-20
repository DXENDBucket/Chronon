package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** 1.21.1 only. Carry correlation through the actual visitor and original join sites. */
public final class Scans implements ClassFileTransformer {
    static final String SELF="chronon/live/Scans";
    static final AtomicInteger ids=new AtomicInteger();
    static final Map<Object,Integer> workers=new IdentityHashMap<>();
    static synchronized int id(Object w){return workers.computeIfAbsent(w,k->workers.size()+1);}
    record Key(int worker,int x,int z){}
    static final class Region {
        final int id=ids.incrementAndGet();
        final Key key;
        final long request=now();
        long begin,end,thread;
        String bits;
        Region(Key key){this.key=key;}
    }
    static final class Query {
        int id=ids.incrementAndGet(),tick=Visit.tick,worker,task,x,z,r,old;
        long begin=now(),end,thread=thread();
        final List<Join> joins=new ArrayList<>();
    }
    static final class Join {
        int region,done;
        long begin,end;
    }
    static final class Slot {
        int region,x,z,slot,bytes,kind=1,old=-1;
        long request,enter,storage,read,parse,parsed,exit,returned,io;
    }
    static final Map<Key,Region> regions=new ConcurrentHashMap<>();
    static final ConcurrentLinkedQueue<Query> queries=new ConcurrentLinkedQueue<>();
    static final ConcurrentLinkedQueue<Slot> slots=new ConcurrentLinkedQueue<>();
    static final ConcurrentHashMap<Object,Slot> link=new ConcurrentHashMap<>();
    static final ThreadLocal<Region> builder=new ThreadLocal<>();
    static final ThreadLocal<Query> query=new ThreadLocal<>();
    static final ThreadLocal<Slot> issuer=new ThreadLocal<>(),actor=new ThreadLocal<>();
    static final ThreadLocal<Integer> current=new ThreadLocal<>();
    static long now(){return System.nanoTime()-Visit.zero;}
    static long thread(){return Thread.currentThread().threadId();}
    static void task(int id,int kind){if(kind==2)current.set(id);if(kind==3)current.remove();}
    static void premain(Instrumentation vm){
        vm.addTransformer(new Scans());
        Runtime.getRuntime().addShutdownHook(new Thread(Scans::save));
    }
    public static void ask(Object w,int x,int z,int radius){
        Query q=new Query();
        q.worker=id(w);q.x=x;q.z=z;q.r=radius;
        Integer t=current.get();q.task=t==null?0:t;
        query.set(q);
    }
    public static void answer(int old){
        Query q=query.get();q.end=now();q.old=old;queries.add(q);query.remove();
    }
    public static void miss(Object w,int x,int z){
        Key k=new Key(id(w),x,z);
        if(regions.putIfAbsent(k,new Region(k))!=null)throw new IllegalStateException("eviction outside scope");
    }
    public static void take(CompletableFuture<?> future,int x,int z){
        Query q=query.get();Join j=new Join();
        j.region=regions.get(new Key(q.worker,x,z)).id;
        j.done=future.isDone()?1:0;q.joins.add(j);j.begin=now();
    }
    public static void got(){long t=now();query.get().joins.getLast().end=t;}
    public static void begin(Object w,int x,int z){
        Region a=regions.get(new Key(id(w),x,z));a.begin=now();a.thread=thread();builder.set(a);
    }
    public static void built(BitSet mask){
        Region a=builder.get();a.end=now();a.bits=HexFormat.of().formatHex(mask.toByteArray());builder.remove();
    }
    public static void submit(Object visitor,int x,int z){
        Region a=builder.get();if(a==null)return;
        Slot s=new Slot();s.region=a.id;s.x=x;s.z=z;
        issuer.set(s);link.put(visitor,s);s.request=now();
    }
    public static void enter(Object visitor){
        long t=now();Slot s=link.remove(visitor);
        if(s==null)return;
        actor.set(s);s.enter=t;s.io=thread();
    }
    public static void source(int kind) {
        Slot s=actor.get();if(s!=null){s.kind=kind;s.storage=now();}
    }
    public static void field(int value,int key) {
        Slot s=actor.get();if(s==null)return;
        switch(key){
            case 0 -> s.slot=value;
            case 1 -> {s.read=now();s.bytes=value;}
            case 2 -> s.parse=now();
            case 3 -> s.parsed=now();
        }
    }
    public static void leave(){
        Slot s=actor.get();if(s!=null){s.exit=now();actor.remove();}
    }
    public static void old(int old){Slot s=issuer.get();if(s!=null)s.old=old;}
    public static void finish(){
        Slot s=issuer.get();if(s!=null){s.returned=now();slots.add(s);issuer.remove();}
    }
    static void save(){
        try(var a=new PrintWriter("regions.csv","UTF-8");var b=new PrintWriter("calls.csv","UTF-8");
            var c=new PrintWriter("joins.csv","UTF-8");var d=new PrintWriter("slots.csv","UTF-8")){
            a.println("id,worker,rx,rz,request,begin,end,thread,bits");
            for(var r:regions.values())a.println(r.id+","+r.key.worker+","+r.key.x+","+r.key.z+","+r.request+","+r.begin+","+r.end+","+r.thread+","+r.bits);
            b.println("id,tick,worker,task,x,z,r,old,begin,end,thread");
            c.println("id,region,done,begin,end");
            for(var q:queries){
                b.println(q.id+","+q.tick+","+q.worker+","+q.task+","+q.x+","+q.z+","+q.r+","+q.old+","+q.begin+","+q.end+","+q.thread);
                for(var j:q.joins)c.println(q.id+","+j.region+","+j.done+","+j.begin+","+j.end);
            }
            d.println("region,x,z,slot,bytes,kind,old,request,enter,storage,read,parse,parsed,exit,returned,io");
            for(var s:slots)d.println(s.region+","+s.x+","+s.z+","+s.slot+","+s.bytes+","+s.kind+","+s.old+","+s.request+","+s.enter+","+s.storage+","+s.read+","+s.parse+","+s.parsed+","+s.exit+","+s.returned+","+s.io);
            if(a.checkError()||b.checkError()||c.checkError()||d.checkError())throw new IOException();
        } catch(IOException e){throw new UncheckedIOException(e);}
    }
    public byte[] transform(ClassLoader cl,String name,Class<?> cls,ProtectionDomain pd,byte[] data){
        if(!Set.of("dwl","dwq","dwp").contains(name))return null;
        var r=new ClassReader(data);var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w){
            public MethodVisitor visitMethod(int flags,String n,String desc,String sig,String[] ex){
                var mv=super.visitMethod(flags,n,desc,sig,ex);
                int k=switch(name+"."+n+desc){
                    case "dwl.a(Ldcd;I)Z" -> 0;
                    case "dwl.b(II)Ljava/util/concurrent/CompletableFuture;" -> 1;
                    case "dwl.c(II)Ljava/util/BitSet;" -> 2;
                    case "dwl.a(Ldcd;Luv;)Ljava/util/concurrent/CompletableFuture;" -> 3;
                    case "dwl.b(Ldcd;Luv;)Lcom/mojang/datafixers/util/Either;" -> 4;
                    case "dwq.a(Ldcd;Luv;)V" -> 5;
                    case "dwp.a(Ldcd;)Ljava/io/DataInputStream;" -> 6;
                    case "dwl.a(Ljava/util/BitSet;Ldcd;)V" -> 7;
                    default -> -1;
                };
                if(k<0)return mv;
                return new MethodVisitor(ASM8,mv){
                    void call(String n,String d){mv.visitMethodInsn(INVOKESTATIC,SELF,n,d,false);}
                    void pos(){for(String key:new String[]{"e","f"}){mv.visitVarInsn(ALOAD,1);mv.visitFieldInsn(GETFIELD,"dcd",key,"I");}}
                    void metric(int i){mv.visitInsn(i<2?DUP:ICONST_0);mv.visitLdcInsn(i);call("field","(II)V");}
                    public void visitCode(){
                        super.visitCode();
                        switch(k){
                            case 0 -> {mv.visitVarInsn(ALOAD,0);pos();mv.visitVarInsn(ILOAD,2);call("ask","(Ljava/lang/Object;III)V");}
                            case 1,2 -> {mv.visitVarInsn(ALOAD,0);mv.visitVarInsn(ILOAD,1);mv.visitVarInsn(ILOAD,2);call(k==1?"miss":"begin","(Ljava/lang/Object;II)V");}
                            case 3 -> {mv.visitVarInsn(ALOAD,2);pos();call("submit","(Ljava/lang/Object;II)V");}
                            case 4 -> {mv.visitVarInsn(ALOAD,2);call("enter","(Ljava/lang/Object;)V");}
                        }
                    }
                    public void visitMethodInsn(int op,String o,String m,String d,boolean itf){
                        if(k==4 && (o.equals("ub")||o.equals("dwq"))){mv.visitLdcInsn(o.equals("ub")?2:3);call("source","(I)V");}
                        if(k==5 && o.equals("uo"))metric(2);
                        super.visitMethodInsn(op,o,m,d,itf);
                        if(k==0 && o.equals("dwl") && d.startsWith("(II)")){
                            mv.visitInsn(DUP);mv.visitVarInsn(ILOAD,5);mv.visitVarInsn(ILOAD,6);
                            call("take","(Ljava/util/concurrent/CompletableFuture;II)V");
                        }
                        if(k==0 && m.equals("join"))call("got","()V");
                        if(k==5 && o.equals("uo"))metric(3);
                        if(k==6 && o.equals("dwp") && m.equals("g"))metric(0);
                        if(k==6 && o.equals("java/nio/channels/FileChannel") && m.equals("read"))metric(1);
                        if(k==7 && o.equals("dwl") && d.equals("(Lub;)Z")){mv.visitInsn(DUP);call("old","(I)V");}
                    }
                    public void visitInsn(int op){
                        if(k==0 && op==IRETURN){mv.visitInsn(DUP);call("answer","(I)V");}
                        if(k==2 && op==ARETURN){mv.visitInsn(DUP);call("built","(Ljava/util/BitSet;)V");}
                        if(k==4 && op==ARETURN)call("leave","()V");
                        if(k==7 && op==RETURN)call("finish","()V");
                        super.visitInsn(op);
                    }
                };
            }
        },0);return w.toByteArray();
    }
}

package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.nio.file.*;
import java.security.ProtectionDomain;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;
import jdk.internal.org.objectweb.asm.*;

/** Disposable host. One interval extends from the start of tickServer to the next start. */
public final class Loop implements ClassFileTransformer {
    private static final String SELF="chronon/live/Loop";
    private static final boolean tracing=Boolean.getBoolean("trace214");
    private static final String[] labels=("pace managed task chunk park send save player blocks chunks unload connection").split(" ");
    private static final int BASE=22;
    private static final long[][] rows=new long[768][BASE+labels.length*2];
    private static final long[] bins=new long[rows[0].length],begin=new long[128];
    private static final int[] stack=new int[128];
    private static final LongAdder[] counters=new LongAdder[5];
    private static final long[] prev=new long[counters.length];
    private static final ConcurrentHashMap<Object,Long> submitted=new ConcurrentHashMap<>();
    private static final Map<String,Map<String,Integer>> hooks=new HashMap<>();
    private static final int[] depth=new int[labels.length];
    private static int top,index;
    private static volatile Object server;
    private static Thread thread;
    private static long cycles,cpu,alloc,start,first,mid,end;
    private static boolean inTick,done;

    public static void premain(Instrumentation jvm) throws Exception {
        for(int i=0;i<counters.length;i++) counters[i]=new LongAdder();
        if(!tracing) return;
        for(String line:Files.readAllLines(Path.of("sites214.txt"))) {
            String[] p=line.split(" ");
            hooks.computeIfAbsent(p[1],k->new HashMap<>()).put(p[2],Integer.valueOf(p[0]));
        }
        Events.open();
        jvm.addTransformer(new Loop());
    }

    private static long allocation() { return Probe.bean.getThreadAllocatedBytes(thread.threadId()); }

    static void step() {
        if(done) return;
        long now=System.nanoTime();
        if(thread==null) thread=Thread.currentThread();
        if(thread!=Thread.currentThread() || top!=0 || inTick) throw new IllegalStateException("unbalanced loop");
        long c=Scope.cycles(),a=allocation(),p=Probe.bean.getCurrentThreadCpuTime();
        if(tracing && start!=0) Events.end();
        for(int k=0;k<prev.length;k++) {
            long total=counters[k].sum();
            bins[9+k]=total-prev[k];
            prev[k]=total;
        }
        if(index>0) {
            bins[0]=index; bins[1]=start-first; bins[2]=now-start;
            bins[3]=mid-start; bins[4]=end-mid;
            bins[5]=c-cycles; bins[6]=p-cpu; bins[7]=a-alloc;
            bins[8]=tracing?1:0;
            System.arraycopy(bins,0,rows[index-1],0,bins.length);
        }
        if(index==rows.length) {
            done=true;
            if(tracing) Events.dump();
            dump();
            Probe.dump();
            return;
        }
        start=now; cycles=c; cpu=p; alloc=a;
        Arrays.fill(bins,0);
        inTick=true;
        if(tracing) Events.start();
    }

    static void finished(int count,long middle,long stop) {
        if(done) return;
        if(top!=0 || !inTick || count!=0 && count!=index+1) throw new IllegalStateException("missing step");
        index=count;
        if(index==1) first=start;
        mid=middle; end=stop;
        inTick=false;
    }

    private static void dump() {
        try(var out=new PrintWriter("loop.csv","UTF-8")) {
            out.print("step,start,span,body,engine,cycles,cpu,alloc,trace,queued,pkt_in,byte_in,pkt_out,byte_out,idle,idle_n,chunk_hits,task_delay,task_matched,task_wait_max,yield_n,yield_ns");
            for(String name:labels) out.print(","+name+"_n,"+name+"_ns");
            out.println();
            for(long[] row:rows) {
                for(int i=0;i<row.length;i++) {
                    if(i>0) out.print(',');
                    out.print(row[i]);
                }
                out.println();
            }
            if(out.checkError()) throw new IOException();
        } catch(IOException e) { throw new IllegalStateException(e); }
        System.out.println("LOOP measured 768");
    }

    public static void enqueue(Object target,Object item) {
        if(target==server) {
            submitted.put(item,System.nanoTime());
            counters[0].increment();
        }
    }
    public static void dispatch(Object item) {
        Long at=submitted.remove(item);
        if(at!=null && Thread.currentThread()==thread) {
            long ns=System.nanoTime()-at;
            bins[17]+=ns; bins[18]++; bins[19]=Math.max(ns,bins[19]);
        }
    }
    public static void bytes(int n,int id) {
        counters[id].increment();
        counters[id+1].add(n);
    }
    public static void result(boolean hit) {
        if(hit && Thread.currentThread()==thread) bins[16]++;
    }
    public static void identify(Object target) { if(server==null) server=target; }
    private static long hintStart;
    public static void hint(boolean entering) {
        if(done || Thread.currentThread()!=thread || inTick || top!=2 || stack[0]!=0 || stack[1]!=1) return;
        if(entering) hintStart=System.nanoTime();
        else { bins[20]++; bins[21]+=System.nanoTime()-hintStart; }
    }
    public static void enter(int id) {
        if(Thread.currentThread()!=thread || done) return;
        stack[top]=id;
        depth[id]++;
        bins[BASE+2*id]++;
        begin[top++]=System.nanoTime();
    }
    public static void exit(int id) {
        if(Thread.currentThread()!=thread || done) return;
        long ns=System.nanoTime()-begin[--top];
        if(stack[top]!=id) throw new IllegalStateException("order "+id);
        if(--depth[id]==0) bins[BASE+2*id+1]+=ns;
        // Only a direct park in the outer pacing loop qualifies. Nested pumps and
        // task-local synchronous parks are part of the work even outside tickServer.
        if(id==4 && !inTick && top==2 && stack[0]==0 && stack[1]==1) {
            bins[14]+=ns;
            bins[15]++;
        }
    }

    @Override public byte[] transform(ClassLoader loader,String name,Class<?> type,ProtectionDomain domain,byte[] bytes) {
        var group=hooks.get(name);
        if(group==null) return null;
        ClassReader in=new ClassReader(bytes);
        ClassWriter out=new ClassWriter(in,ClassWriter.COMPUTE_MAXS);
        in.accept(new ClassVisitor(Opcodes.ASM8,out) {
            public MethodVisitor visitMethod(int flags,String key,String desc,String sig,String[] thrown) {
                var mv=super.visitMethod(flags,key,desc,sig,thrown);
                Integer id=group.get(key+desc);
                if(id==null) return mv;
                System.out.println("LOOP site "+id);
                return new MethodVisitor(Opcodes.ASM8,mv) {
                    void call(String key,String signature) {
                        super.visitMethodInsn(Opcodes.INVOKESTATIC,SELF,key,signature,false);
                    }
                    void event(String key) { super.visitLdcInsn(id); call(key,"(I)V"); }
                    void packet(int slot,int counter) {
                        super.visitVarInsn(Opcodes.ALOAD,slot);
                        super.visitMethodInsn(Opcodes.INVOKEVIRTUAL,"io/netty/buffer/ByteBuf","readableBytes","()I",false);
                        super.visitLdcInsn(counter);
                        call("bytes","(II)V");
                    }
                    public void visitCode() {
                        super.visitCode();
                        if(id==12) {
                            super.visitVarInsn(Opcodes.ALOAD,0);
                            super.visitVarInsn(Opcodes.ALOAD,1);
                            call("enqueue","(Ljava/lang/Object;Ljava/lang/Object;)V");
                        } else if(id==13) packet(2,1);
                        else if(id!=4 && id!=14) {
                            if(id==0 || id==2) {
                                super.visitVarInsn(Opcodes.ALOAD,id==0?0:1);
                                call(id==0?"identify":"dispatch","(Ljava/lang/Object;)V");
                            }
                            event("enter");
                        }
                    }
                    public void visitMethodInsn(int op,String cls,String key,String sig,boolean face) {
                        boolean park=id==4 && cls.equals("java/util/concurrent/locks/LockSupport") && key.equals("parkNanos");
                        boolean hint=id==4 && cls.equals("java/lang/Thread") && key.equals("yield");
                        if(hint) { super.visitInsn(Opcodes.ICONST_1); call("hint","(Z)V"); }
                        if(park) event("enter");
                        super.visitMethodInsn(op,cls,key,sig,face);
                        if(park) event("exit");
                        if(hint) { super.visitInsn(Opcodes.ICONST_0); call("hint","(Z)V"); }
                    }
                    public void visitInsn(int op) {
                        if(op>=Opcodes.IRETURN && op<=Opcodes.RETURN) {
                            if(id==14) packet(3,3);
                            if(id==3) { super.visitInsn(Opcodes.DUP); call("result","(Z)V"); }
                            if(id<12 && id!=4) event("exit");
                        }
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        return out.toByteArray();
    }
}

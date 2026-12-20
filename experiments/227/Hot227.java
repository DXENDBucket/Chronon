package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.nio.ByteBuffer;
import java.security.ProtectionDomain;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Paired checkpoints on the server thread. No per-coordinate accounting in the normal path. */
public final class Hot227 implements ClassFileTransformer {
    static final boolean enabled=Boolean.getBoolean("hot227");
    static final boolean extra=Boolean.getBoolean("unload227");
    static final boolean dual=Boolean.getBoolean("dual227");
    static final String SELF="chronon/live/Hot227";
    static final String[] labels="engine topology ports publish callback poi encode submit".split(" ");
    static final long[][] rows=new long[768][6*labels.length+6];
    static final long[] bins=new long[rows[0].length],start=new long[labels.length],bytes=start.clone();
    static final int BASE=6;
    static Thread owner;
    static boolean done;
    static long zero,origin;
    static Instrumentation jvm;
    public static int cursor,miss;
    public static boolean force;
    public static volatile Object escaped;
    public static long size(Object object) { return jvm.getObjectSize(object); }

    public static void premain(Instrumentation agent) {
        if(!enabled) return;
        jvm=agent;
        Flight227.open();
        if(extra) agent.addTransformer(new Hot227());
    }

    static void step(int index,long now) {
        if(!enabled) return;
        if(owner==null) owner=Thread.currentThread();
        if(Thread.currentThread()!=owner) throw new IllegalStateException("clock owner");
        for(long n:start) if(n!=0) throw new IllegalStateException("stage did not end");
        if(index==1) origin=zero;
        Flight227.pulse(now);
        if(index>0) {
            bins[0]=index;
            bins[1]=dual && bins[BASE+6]>0?(force?1:2):0;
            bins[2]=cursor; bins[3]=miss;
            System.arraycopy(bins,0,rows[index-1],0,bins.length);
        }
        zero=now;
        cursor=miss=0;
        Arrays.fill(bins,0);
        if(index<rows.length) return;
        done=true;
        Flight227.dump(origin);
        try(var out=new PrintWriter("hot227.csv","UTF-8")) {
            out.print("step,arm,positions,miss,cb_saved,periodic_saved");
            for(String s:labels)
                for(String k:new String[]{"n","ns","bytes","max_ns","max_start","max_end"}) out.print(","+s+"_"+k);
            out.println();
            for(long[] row:rows) {
                for(int i=0;i<row.length;i++) {
                    if(i>0) out.print(',');
                    out.print(row[i]);
                }
                out.println();
            }
            if(out.checkError()) throw new IOException();
        } catch(IOException e) { throw new UncheckedIOException(e); }
    }

    static void wave() {
        int k=Probe.n/8%4;
        force=dual && (k==1 || k==2);
        cursor=miss=0;
    }
    static long allocated() { return Probe.bean.getThreadAllocatedBytes(owner.threadId()); }
    public static void enter(int k) {
        if(Thread.currentThread()!=owner || done) return;
        if(start[k]!=0) throw new IllegalStateException("recursive phase "+k);
        bytes[k]=allocated();
        start[k]=System.nanoTime();
    }
    public static void exit(int k) {
        if(Thread.currentThread()!=owner || done) return;
        long stop=System.nanoTime(),span=stop-start[k];
        long delta=allocated()-bytes[k];
        int i=BASE+6*k;
        bins[i]++; bins[i+1]+=span; bins[i+2]+=delta;
        if(span>=bins[i+3]) {
            bins[i+3]=span;
            bins[i+4]=start[k]-zero;
            bins[i+5]=stop-zero;
        }
        start[k]=0;
    }
    public static void markSaved(boolean value) {
        if(value && Thread.currentThread()==owner && !done) bins[start[4]!=0?4:5]++;
    }
    public static void region(ByteBuffer buffer) { Flight227.region(buffer.remaining()); }

    @Override public byte[] transform(ClassLoader loader,String cls,Class<?> type,
                                      ProtectionDomain domain,byte[] data) {
        if(!"aqb".equals(cls) && !"dwp".equals(cls)) return null;
        try {
            var reader=new ClassReader(data);
            var out=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
            int[] seen=new int[6];
            reader.accept(new ClassVisitor(ASM8,out) {
                public MethodVisitor visitMethod(int flags,String key,String desc,String sig,String[] thrown) {
                    var mv=super.visitMethod(flags,key,desc,sig,thrown);
                    String name=cls+"."+key+desc;
                    boolean unload=name.equals("aqb.b(Ljava/util/function/BooleanSupplier;)V");
                    boolean save=name.equals("aqb.a(Lduy;)Z");
                    boolean region=name.equals("dwp.a(Ldcd;Ljava/nio/ByteBuffer;)V");
                    if(!unload && !save && !region) return mv;
                    if(save) seen[4]++;
                    return new MethodVisitor(ASM8,mv) {
                        void call(String name,String desc) {
                            super.visitMethodInsn(INVOKESTATIC,SELF,name,desc,false);
                        }
                        void mark(int k,String name) {
                            super.visitLdcInsn(k);
                            call(name,"(I)V");
                        }
                        public void visitCode() {
                            super.visitCode();
                            if(region) {
                                seen[5]++;
                                super.visitVarInsn(ALOAD,2);
                                call("region","(Ljava/nio/ByteBuffer;)V");
                            }
                        }
                        public void visitInsn(int op) {
                            if(save && op==IRETURN) {
                                super.visitInsn(DUP);
                                call("markSaved","(Z)V");
                            }
                            super.visitInsn(op);
                        }
                        public void visitMethodInsn(int op,String c,String n,String d,boolean face) {
                            int slot=switch(c+"."+n+d) {
                                case "java/lang/Runnable.run()V" -> unload?4:-1;
                                case "ces.a(Ldcd;)V" -> save?5:-1;
                                case "dwi.a(Laqu;Lduy;)Lub;" -> save?6:-1;
                                case "aqb.a(Ldcd;Lub;)Ljava/util/concurrent/CompletableFuture;" -> save?7:-1;
                                default -> -1;
                            };
                            if(slot>=0) { seen[slot-4]++; mark(slot,"enter"); }
                            super.visitMethodInsn(op,c,n,d,face);
                            if(slot>=0) mark(slot,"exit");
                        }
                    };
                }
            },0);
            int[] expected=cls.equals("aqb")?new int[]{1,1,1,1,1,0}:new int[]{0,0,0,0,0,1};
            if(!Arrays.equals(seen,expected)) throw new IllegalStateException(cls+Arrays.toString(seen));
            System.out.println("HOT227 hook "+cls);
            return out.toByteArray();
        } catch(Throwable e) {
            e.printStackTrace();
            return new byte[0];
        }
    }
}

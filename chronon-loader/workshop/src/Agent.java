package chronon.live;

import java.lang.instrument.*;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.security.ProtectionDomain;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;

public final class Agent implements ClassFileTransformer {
    static final Properties names=new Properties();
    private static Registry.Rules rules;
    private static Engine engine;
    private static final long[] recent=new long[100];
    private static long sum,start,cpu,allocated;
    private static int cursor,count;
    static final boolean capture=Boolean.getBoolean("chronon.capture");
    private static final com.sun.management.ThreadMXBean bean=
        (com.sun.management.ThreadMXBean)ManagementFactory.getThreadMXBean();
    private static final StringBuilder log=new StringBuilder("tick,begin,wall,cpu,alloc,heap,queue,n,age,held,changed,made,total,advance,storage,host,driver,world,active,port,sent\n");
    private static long epoch;

    public static void premain(String args,Instrumentation jvm) throws Exception {
        try(var file=Agent.class.getResourceAsStream("/live.properties")) {
            names.load(Objects.requireNonNull(file));
        }
        rules=Registry.load();
        jvm.addTransformer(new Agent());
        if (capture) Runtime.getRuntime().addShutdownHook(new Thread(()->{
            try { Files.writeString(Path.of("live.csv"),log); }
            catch (java.io.IOException e) { e.printStackTrace(); }
        }));
    }

    public byte[] transform(ClassLoader loader,String name,Class<?> type,ProtectionDomain domain,byte[] data) {
        if (!"net/minecraft/server/MinecraftServer".equals(name)) return null;
        try {
            var input=new ClassReader(data);
            var output=new ClassWriter(input,ClassWriter.COMPUTE_MAXS);
            int[] hits={0,0};
            input.accept(new ClassVisitor(Opcodes.ASM8,output) {
                public MethodVisitor visitMethod(int access,String key,String desc,String sig,String[] thrown) {
                    var parent=super.visitMethod(access,key,desc,sig,thrown);
                    if (!key.equals(names.getProperty("tickServer")) ||
                        !desc.equals("(Ljava/util/function/BooleanSupplier;)V")) return parent;
                    return new MethodVisitor(Opcodes.ASM8,parent) {
                        public void visitCode() {
                            super.visitCode(); hits[0]++;
                            super.visitMethodInsn(Opcodes.INVOKESTATIC,"chronon/live/Agent","begin","()V",false);
                        }
                        public void visitInsn(int op) {
                            if (op==Opcodes.RETURN) {
                                hits[1]++;
                                super.visitVarInsn(Opcodes.ALOAD,0);
                                super.visitMethodInsn(Opcodes.INVOKESTATIC,"chronon/live/Agent","finish","(Ljava/lang/Object;)V",false);
                            }
                            super.visitInsn(op);
                        }
                    };
                }
            },0);
            if (hits[0]!=1 || hits[1]!=1) return new byte[0];
            System.out.println("LIVE tickHook=1");
            return output.toByteArray();
        } catch(Throwable e) {
            e.printStackTrace();
            return new byte[0];
        }
    }

    public static void begin() {
        if (capture) {
            cpu=bean.getCurrentThreadCpuTime();
            allocated=bean.getCurrentThreadAllocatedBytes();
        }
        start=System.nanoTime();
    }

    public static void finish(Object server) throws ReflectiveOperationException {
        long host=System.nanoTime()-start;
        if (capture && Boolean.getBoolean("chronon.qa.vanilla")) {
            record(-1,null,null,start,cpu,allocated);
            return;
        }
        if (engine==null) engine=new Engine(server,rules);
        engine.hostNs=host;
        engine.tick();
        if (capture) engine.sample(start,cpu,allocated);
        else append(System.nanoTime()-start);
    }

    static double meanMs() { return sum/(Math.max(1,Math.min(count,100))*1e6); }
    private static void append(long elapsed) {
        sum+=elapsed-recent[cursor];
        recent[cursor]=elapsed;
        cursor=(cursor+1)%100;
        count++;
    }

    static void record(int queue,Engine e,Batch f,long start,long c0,long b0) {
        long elapsed=System.nanoTime()-start;
        long cpu=bean.getCurrentThreadCpuTime()-c0;
        long alloc=bean.getCurrentThreadAllocatedBytes()-b0;
        var rt=Runtime.getRuntime();
        if (count==0) epoch=start;
        if (count>=200000) throw new IllegalStateException("diagnostic limit");
        log.append(count).append(',').append(start-epoch).append(',').append(elapsed).append(',').append(cpu)
            .append(',').append(alloc).append(',').append(rt.totalMemory()-rt.freeMemory()).append(',').append(queue)
            .append(',').append(f==null?0:f.n).append(',').append(f==null?0:f.time()).append(',').append(e==null?-1:e.held)
            .append(',').append(f==null?0:f.changed()).append(',').append(e==null?0:e.delta).append(',')
            .append(f==null?0:f.made()).append(',').append(e==null?0:e.advanceNs).append(',')
            .append(e==null?0:e.storageNs).append(',').append(e==null?elapsed:e.hostNs).append(',')
            .append(e==null?0:e.driverNs).append(',').append(e==null?0:e.worldNs).append(',')
            .append(e==null?0:e.phase).append(',').append(e==null?0:e.outlet).append(',')
            .append(f==null?0:f.sent()).append('\n');
        append(elapsed);
    }
}

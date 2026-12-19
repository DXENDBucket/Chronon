package chronon.epoch;

import java.lang.instrument.*;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.security.ProtectionDomain;
import java.util.Properties;
import java.util.concurrent.locks.LockSupport;
import jdk.internal.org.objectweb.asm.*;

/** Test installation only. The turnstile is closed after Chronon's ordered tick commit.
 * All checkpoint work, including local controller response, stays on this tick's critical path. */
public final class Epoch implements ClassFileTransformer {
    private static final String SELF="chronon/epoch/Epoch";
    private static final String[] STAGES={"raw","held","barrel","natural","player"};
    private static final StringBuilder rows=new StringBuilder("tick,begin,wall,cpu,alloc,stage,save,barrier\n");
    private static final com.sun.management.ThreadMXBean bean=
            (com.sun.management.ThreadMXBean)ManagementFactory.getThreadMXBean();
    private static final Properties names=new Properties();
    private static final long zero=System.nanoTime();
    private static final Path root=Path.of("epoch203");
    private static int step,phase;
    private static long started,cpu,bytes,save,duration;
    private static boolean manual,natural;

    public static void premain(String arg,Instrumentation jvm) throws Exception {
        try(var stream=Epoch.class.getResourceAsStream("/epoch203.properties")) { names.load(stream); }
        jvm.addTransformer(new Epoch());
        Runtime.getRuntime().addShutdownHook(new Thread(()->{
            try { Files.writeString(root.resolve("ticks.csv"),rows); }
            catch(Exception ex) { throw new IllegalStateException(ex); }
        }));
    }
    public static void begin() {
        ++step;
        cpu=bean.getCurrentThreadCpuTime();
        bytes=bean.getCurrentThreadAllocatedBytes();
        duration=0;
        natural=false;
        started=System.nanoTime();
    }
    public static void saving() { save=System.nanoTime(); }
    public static void saved() {
        duration=System.nanoTime()-save;
        if(!manual) natural=true;
    }
    public static void completed(Object server) throws Exception {
        String stage="-";
        long barrier=0;
        if(phase<STAGES.length) {
            String next=STAGES[phase];
            boolean auto=next.equals("natural");
            if(auto?natural:Files.isRegularFile(root.resolve(next+".ask"))) {
                if(!auto) {
                    manual=true;
                    try {
                        var saveEverything=Class.forName("net.minecraft.server.MinecraftServer")
                                .getMethod(names.getProperty("saveMethod"),boolean.class,boolean.class,boolean.class);
                        if(!(boolean)saveEverything.invoke(server,true,true,true))
                            throw new IllegalStateException("failed forced save");
                    } finally { manual=false; }
                }
                if(duration<=0) throw new IllegalStateException("no save observed");
                stage=next;
                long t=System.nanoTime();
                Path done=root.resolve(next+".ok");
                Path fail=root.resolve(next+".fail");
                Files.createFile(root.resolve(next+".ready"));
                while(!Files.exists(done)) {
                    if(Files.exists(fail) || System.nanoTime()-t>20_000_000_000L)
                        throw new IllegalStateException("checkpoint not acknowledged");
                    LockSupport.parkNanos(1_000_000L);
                }
                barrier=System.nanoTime()-t;
                phase++;
            }
        }
        long wall=System.nanoTime()-started;
        rows.append(step).append(',').append(started-zero).append(',').append(wall)
            .append(',').append(bean.getCurrentThreadCpuTime()-cpu)
            .append(',').append(bean.getCurrentThreadAllocatedBytes()-bytes)
            .append(',').append(stage).append(',').append(duration).append(',').append(barrier).append('\n');
    }

    @Override public byte[] transform(ClassLoader loader,String name,Class<?> type,ProtectionDomain pd,byte[] data) {
        boolean bridge="chronon/live/Agent".equals(name);
        if(!bridge && !"net/minecraft/server/MinecraftServer".equals(name)) return null;
        var reader=new ClassReader(data);
        var writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        int[] hits={0};
        reader.accept(new ClassVisitor(Opcodes.ASM8,writer) {
            @Override public MethodVisitor visitMethod(int flags,String key,String desc,String sig,String[] thrown) {
                var parent=super.visitMethod(flags,key,desc,sig,thrown);
                boolean begin=key.equals("begin") && desc.equals("()V");
                boolean finish=key.equals("finish") && desc.equals("(Ljava/lang/Object;)V");
                if(bridge ? !(begin || finish) : !key.equals(names.getProperty("saveMethod")) || !desc.equals("(ZZZ)Z"))
                    return parent;
                hits[0]++;
                return new MethodVisitor(Opcodes.ASM8,parent) {
                    @Override public void visitCode() {
                        super.visitCode();
                        if(!finish) super.visitMethodInsn(Opcodes.INVOKESTATIC,SELF,bridge?"begin":"saving","()V",false);
                    }
                    @Override public void visitInsn(int op) {
                        if(finish && op==Opcodes.RETURN) {
                            super.visitVarInsn(Opcodes.ALOAD,0);
                            super.visitMethodInsn(Opcodes.INVOKESTATIC,SELF,"completed","(Ljava/lang/Object;)V",false);
                        } else if(!bridge && op==Opcodes.IRETURN)
                            super.visitMethodInsn(Opcodes.INVOKESTATIC,SELF,"saved","()V",false);
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        if(hits[0]!=(bridge?2:1)) return new byte[0];
        System.out.println("EPOCH203 "+(bridge?"edge":"save"));
        return writer.toByteArray();
    }
}

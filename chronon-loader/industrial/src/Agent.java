package chronon.live;

import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;

public final class Agent implements ClassFileTransformer {
    static final Properties names=new Properties();
    private static Registry.Rules rules;
    private static Engine engine;
    private static final long[] recent=new long[100];
    private static long sum,start;
    private static int cursor,count;
    public static void premain(String args,Instrumentation jvm) throws Exception {
        try(var file=Agent.class.getResourceAsStream("/live.properties")) {
            names.load(Objects.requireNonNull(file));
        }
        rules=Registry.load();
        jvm.addTransformer(new Agent());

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
        start=System.nanoTime();
    }

    public static void finish(Object server) throws ReflectiveOperationException {
        if(engine==null) engine=new Engine(server,rules);
        engine.tick();
        append(System.nanoTime()-start);
    }

    static double meanMs() { return sum/(Math.max(1,count)*1e6); }
    private static void append(long elapsed) {
        sum+=elapsed-recent[cursor];
        recent[cursor]=elapsed;
        cursor=(cursor+1)%100;
        if(count<100) count++;
    }
}

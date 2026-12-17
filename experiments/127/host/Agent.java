package chronon.host;

import java.io.*;
import java.lang.instrument.*;
import java.net.*;
import java.nio.file.*;
import java.security.ProtectionDomain;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;

/** One checked injection into the unmodified 1.21.1 Mojang server. */
public final class Agent implements ClassFileTransformer {
    static final Properties names=new Properties();
    private static List<TickModule> modules;
    private static World world;

    public static void premain(String args, Instrumentation hooks) throws Exception {
        try (var input=Agent.class.getResourceAsStream("/names.properties")) {
            names.load(Objects.requireNonNull(input));
        }
        URL[] jars;
        try (var files=Files.list(Path.of("mods"))) {
            jars=files.filter(p->p.toString().endsWith(".jar") && Files.isRegularFile(p))
                .sorted().map(p->{
                    try { return p.toUri().toURL(); }
                    catch (MalformedURLException e) { throw new IllegalStateException(e); }
                }).toArray(URL[]::new);
        }
        var loader=new URLClassLoader(jars,Agent.class.getClassLoader());
        modules=ServiceLoader.load(TickModule.class,loader).stream().map(ServiceLoader.Provider::get).toList();
        for (var m:modules) {
            if (m.getClass().getClassLoader()!=loader) throw new IllegalStateException("module on host path");
            System.out.println("CHRONON module="+m.getClass().getName());
        }
        System.out.println("CHRONON modules="+modules.size());
        hooks.addTransformer(new Agent());
    }

    public byte[] transform(ClassLoader loader,String name,Class<?> type,ProtectionDomain domain,byte[] original) {
        if (!"net/minecraft/server/MinecraftServer".equals(name)) return null;
        var in=new ClassReader(original);
        var out=new ClassWriter(in,ClassWriter.COMPUTE_MAXS);
        int[] count={0};
        in.accept(new ClassVisitor(Opcodes.ASM8,out) {
            public MethodVisitor visitMethod(int access,String key,String desc,String sig,String[] thrown) {
                var parent=super.visitMethod(access,key,desc,sig,thrown);
                if (!key.equals(names.getProperty("tickServer"))
                        || !desc.equals("(Ljava/util/function/BooleanSupplier;)V")) return parent;
                return new MethodVisitor(Opcodes.ASM8,parent) {
                    public void visitInsn(int opcode) {
                        if (opcode==Opcodes.RETURN) {
                            count[0]++;
                            super.visitVarInsn(Opcodes.ALOAD,0);
                            super.visitMethodInsn(Opcodes.INVOKESTATIC,"chronon/host/Agent","tick",
                                                  "(Ljava/lang/Object;)V",false);
                        }
                        super.visitInsn(opcode);
                    }
                };
            }
        },0);
        if (count[0]!=1) return new byte[0]; // prevent a silent fallback to an unhooked class
        System.out.println("CHRONON tickHook=1");
        return out.toByteArray();
    }

    public static void tick(Object server) {
        if (world==null) {
            world=new World(server);
            for (TickModule m:modules) m.install(world);
            System.out.println("CHRONON installed="+modules.size());
        }
        if (!world.running()) return;
        long time=world.time();
        for (TickModule m:modules) m.endTick(world,time);
    }
}

package chronon.live;

import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.nio.ByteBuffer;
import java.nio.file.*;
import jdk.internal.org.objectweb.asm.*;

/** Observe only. This does not change the autosave deadline, save API, queue or region order. */
public final class Watch implements ClassFileTransformer {
    private static final String NAME="chronon/live/Watch";
    private static final StringBuilder rows=new StringBuilder("kind,start,file,written,end,bytes\n");
    static volatile long epoch;
    private static long save;
    private static final ThreadLocal<long[]> current=new ThreadLocal<>();

    static void install(Instrumentation jvm) {
        jvm.addTransformer(new Watch());
        Runtime.getRuntime().addShutdownHook(new Thread(()->{
            try { Files.writeString(Path.of("watch.csv"),rows); }
            catch(Exception e) { throw new IllegalStateException(e); }
        }));
    }
    public static void saveStart() { save=System.nanoTime(); }
    public static void saveEnd() {
        if(epoch==0) return;
        long end=System.nanoTime();
        synchronized(rows) { rows.append("save,").append(save-epoch).append(",0,0,").append(end-epoch).append(",0\n"); }
    }
    public static void enter() {
        if(epoch!=0) current.set(new long[]{System.nanoTime()-epoch,0,0,0});
    }
    public static void before(ByteBuffer buf) {
        var row=current.get();
        if(row!=null) { row[3]=buf.remaining(); row[1]=System.nanoTime()-epoch; }
    }
    public static void after() {
        var row=current.get();
        if(row!=null) row[2]=System.nanoTime()-epoch;
    }
    public static void leave() {
        long end=System.nanoTime()-epoch;
        var row=current.get();
        if(row==null) return;
        current.remove();
        synchronized(rows) {
            rows.append("storage,").append(row[0]).append(',').append(row[1]).append(',').append(row[2])
                .append(',').append(end).append(',').append(row[3]).append('\n');
        }
    }
    public byte[] transform(ClassLoader loader,String name,Class<?> t,ProtectionDomain pd,byte[] bytes) {
        var names=Agent.names;
        if(name==null) return null;
        String kind=name.equals("net/minecraft/server/MinecraftServer")?"save":
                name.equals(names.getProperty("regionClass"))?"region":
                name.equals(names.getProperty("storageClass"))?"storage":null;
        if(kind==null) return null;
        try {
            var reader=new ClassReader(bytes);
            var out=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
            int[] hits={0};
            reader.accept(new ClassVisitor(Opcodes.ASM8,out) {
                public MethodVisitor visitMethod(int access,String key,String desc,String signature,String[] exceptions) {
                    var parent=super.visitMethod(access,key,desc,signature,exceptions);
                    if(!key.equals(names.getProperty(kind+"Method")) || !desc.equals(names.getProperty(kind+"Desc")))
                        return parent;
                    hits[0]++;
                    return new MethodVisitor(Opcodes.ASM8,parent) {
                        public void visitCode() {
                            super.visitCode();
                            if(kind.equals("region")) {
                                super.visitVarInsn(Opcodes.ALOAD,2);
                                super.visitMethodInsn(Opcodes.INVOKESTATIC,NAME,"before","(Ljava/nio/ByteBuffer;)V",false);
                            } else super.visitMethodInsn(Opcodes.INVOKESTATIC,NAME,kind.equals("save")?"saveStart":"enter","()V",false);
                        }
                        public void visitInsn(int op) {
                            if(op==Opcodes.RETURN || op==Opcodes.IRETURN) super.visitMethodInsn(Opcodes.INVOKESTATIC,NAME,
                                    kind.equals("save")?"saveEnd":kind.equals("region")?"after":"leave","()V",false);
                            super.visitInsn(op);
                        }
                    };
                }
            },0);
            if(hits[0]!=1) return new byte[0];
            System.out.println("WATCH184 "+kind);
            return out.toByteArray();
        } catch(Throwable ex) {
            ex.printStackTrace();
            return new byte[0];
        }
    }
}

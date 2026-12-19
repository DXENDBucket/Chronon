package chronon.cut;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.nio.ByteBuffer;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.ProtectionDomain;
import java.util.Properties;
import java.util.zip.CRC32C;
import jdk.internal.org.objectweb.asm.*;

/** Separate observer agent. Does not set or trigger a Minecraft save deadline. */
public final class Observe implements ClassFileTransformer {
    private static final String SELF="chronon/cut/Observe";
    private static final Properties map=new Properties();
    private static final StringBuilder rows=new StringBuilder("kind,tick,thread,start,end,bytes,crc\n");
    private static final ThreadLocal<Visit> region=new ThreadLocal<>(),ledger=new ThreadLocal<>();
    private static final long epoch=System.nanoTime();
    private static volatile int tick;
    private static Visit save;
    private record Visit(int tick,ByteBuffer frame,long start) {}

    public static void premain(String ignored,Instrumentation jvm) throws Exception {
        try(var f=Observe.class.getResourceAsStream("/cut195.properties")) { map.load(f); }
        jvm.addTransformer(new Observe());
        Runtime.getRuntime().addShutdownHook(new Thread(()->{
            try { Files.writeString(Path.of("timing195.csv"),rows); }
            catch(Exception ex) { throw new IllegalStateException(ex); }
        }));
    }
    public static void begin() { tick++; }
    public static void saveStart() { save=new Visit(tick,null,System.nanoTime()); }
    public static void saveEnd() { record("save",save); }
    public static void ledgerStart(Path p) {
        if(p.getFileName().toString().equals("command_storage_chronon.dat"))
            ledger.set(new Visit(tick,null,System.nanoTime()));
    }
    public static void ledgerEnd() {
        var event=ledger.get();
        if(event!=null) {
            record("ledger",event);
            ledger.remove();
        }
    }
    public static void regionStart(ByteBuffer data) {
        region.set(new Visit(tick,data.duplicate(),System.nanoTime()));
    }
    public static void regionEnd() {
        record("region",region.get());
        region.remove();
    }
    private static void record(String kind,Visit visit) {
        long end=System.nanoTime();
        long bytes=0,crc=0;
        if(visit.frame()!=null) {
            var checksum=new CRC32C();
            bytes=visit.frame().remaining();
            checksum.update(visit.frame());
            crc=checksum.getValue();
        }
        synchronized(rows) {
            rows.append(kind).append(',').append(visit.tick()).append(',').append(Thread.currentThread().threadId())
                .append(',').append(visit.start()-epoch).append(',').append(end-epoch).append(',')
                .append(bytes).append(',').append(crc).append('\n');
        }
    }
    public byte[] transform(ClassLoader loader,String name,Class<?> t,ProtectionDomain pd,byte[] bytes) {
        String owner="net/minecraft/server/MinecraftServer".equals(name)?"save":
                map.getProperty("ledgerClass").equals(name)?"ledger":
                map.getProperty("regionClass").equals(name)?"region":null;
        if(owner==null) return null;
        var in=new ClassReader(bytes);
        var out=new ClassWriter(in,ClassWriter.COMPUTE_MAXS);
        int[] hits={0,0};
        in.accept(new ClassVisitor(Opcodes.ASM8,out) {
            @Override public MethodVisitor visitMethod(int flags,String method,String desc,String sig,String[] exceptions) {
                var parent=super.visitMethod(flags,method,desc,sig,exceptions);
                boolean clock=owner.equals("save") && method.equals(map.getProperty("tickServer"))
                        && desc.equals("(Ljava/util/function/BooleanSupplier;)V");
                if(!clock && !(method.equals(map.getProperty(owner+"Method")) &&
                        desc.equals(map.getProperty(owner+"Desc")))) return parent;
                hits[clock?1:0]++;
                return new MethodVisitor(Opcodes.ASM8,parent) {
                    @Override public void visitCode() {
                        super.visitCode();
                        String argument="";
                        if(owner.equals("region")) {
                            super.visitVarInsn(Opcodes.ALOAD,2);
                            argument="Ljava/nio/ByteBuffer;";
                        } else if(owner.equals("ledger")) {
                            super.visitVarInsn(Opcodes.ALOAD,1);
                            argument="Ljava/nio/file/Path;";
                        }
                        super.visitMethodInsn(Opcodes.INVOKESTATIC,SELF,clock?"begin":owner+"Start","("+argument+")V",false);
                    }
                    @Override public void visitInsn(int op) {
                        if(!clock && (op==Opcodes.RETURN || op==Opcodes.IRETURN))
                            super.visitMethodInsn(Opcodes.INVOKESTATIC,SELF,owner+"End","()V",false);
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        if(hits[0]!=1 || hits[1]!=(owner.equals("save")?1:0)) return new byte[0];
        System.out.println("WATCH195 "+owner);
        return out.toByteArray();
    }
}

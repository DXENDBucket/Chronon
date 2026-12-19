package chronon.live;

import java.lang.instrument.*;
import java.nio.file.*;
import java.io.*;
import java.security.ProtectionDomain;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;

/** Main-thread intervals only. Nested timers are inclusive. Exit on an unbalanced normal return. */
public final class Scope implements ClassFileTransformer {
    private static final String SELF="chronon/live/Scope";
    private static final String SERVER="net/minecraft/server/MinecraftServer";
    private static final Map<String,Map<String,Integer>> sites=new HashMap<>();
    private static final List<String> names=new ArrayList<>();
    private static final boolean enabled=Boolean.getBoolean("scope");
    private static final long[] clocks=new long[64],mem=new long[64],bins=new long[192];
    private static final int[] kinds=new int[64];
    private static int depth,seq;
    private static Thread owner;
    private static long first,last;
    static native long cycles();
    public static void premain(String args,Instrumentation jvm) throws Exception {
        System.load(Path.of("counter.dll").toAbsolutePath().toString());
        if(cycles()<=0) throw new IllegalStateException("cycles");
        for(var s:Files.readAllLines(Path.of("sites.txt"))) {
            String[] p=s.split(" ");
            sites.computeIfAbsent(p[1],ignored->new HashMap<>()).put(p[2],names.size());
            names.add(p[0]);
        }
        jvm.addTransformer(new Scope());
    }
    public static String[] keys(String[] base) {
        List<String> result=new ArrayList<>(List.of(base));
        result.addAll(List.of("seq","scope","cycles"));
        for(String name:names) for(String unit:List.of("_n","_ns","_B")) result.add(name+unit);
        return result.toArray(String[]::new);
    }
    public static void copy(long[] row) {
        if(depth!=0 || last<=first) throw new IllegalStateException("scope gap");
        row[19]=seq;
        row[20]=enabled?1:0;
        row[21]=cycles()-Probe.cycleStart;
        System.arraycopy(bins,0,row,22,3*names.size());
    }
    private static long alloc() { return Probe.bean.getThreadAllocatedBytes(Thread.currentThread().threadId()); }
    public static void enter(int i) {
        if(i==0) {
            if(depth!=0) throw new IllegalStateException("reentrancy");
            owner=Thread.currentThread();
            Arrays.fill(bins,0);
            seq++;
            first=cycles();
        } else if(depth==0 || Thread.currentThread()!=owner) return;
        kinds[depth]=i;
        mem[depth]=alloc();
        clocks[depth++]=System.nanoTime();
    }
    public static void exit(int i) {
        if(depth==0 || Thread.currentThread()!=owner) return;
        long end=System.nanoTime();
        if(kinds[--depth]!=i) throw new IllegalStateException("scope stack");
        bins[i*3]++;
        bins[i*3+1]+=end-clocks[depth];
        bins[i*3+2]+=alloc()-mem[depth];
        if(i==0) {
            last=cycles();
            if(seq==72) System.out.println("SCOPE phase 72");
        }
    }
    public byte[] transform(ClassLoader loader,String name,Class<?> c,ProtectionDomain domain,byte[] bytes) {
        var hooks=sites.get(name);
        if(hooks==null || !enabled && !SERVER.equals(name)) return null;
        ClassReader reader=new ClassReader(bytes);
        ClassWriter out=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        reader.accept(new ClassVisitor(Opcodes.ASM8,out) {
            public MethodVisitor visitMethod(int flags,String method,String desc,String sig,String[] thrown) {
                var parent=super.visitMethod(flags,method,desc,sig,thrown);
                Integer id=hooks.get(method+desc);
                if(id==null || !enabled && id!=0) return parent;
                System.out.println("SCOPE hook "+names.get(id));
                return new MethodVisitor(Opcodes.ASM8,parent) {
                    void add(String what) {
                        super.visitLdcInsn(id);
                        super.visitMethodInsn(Opcodes.INVOKESTATIC,SELF,what,"(I)V",false);
                    }
                    public void visitCode() { super.visitCode(); add("enter"); }
                    public void visitInsn(int op) {
                        if(op>=Opcodes.IRETURN && op<=Opcodes.RETURN) add("exit");
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        return out.toByteArray();
    }
}

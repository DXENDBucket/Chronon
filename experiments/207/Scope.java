package chronon.live;

import java.lang.instrument.*;
import java.nio.file.*;
import java.io.*;
import java.security.ProtectionDomain;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;

import java.util.concurrent.atomic.LongAdder;

/** Main-thread intervals only. Nested timers are inclusive. Exit on an unbalanced normal return. */
public final class Scope implements ClassFileTransformer {
    private static final String SELF="chronon/live/Scope";
    private static final String SERVER="net/minecraft/server/MinecraftServer";
    private static final Map<String,Map<String,Integer>> sites=new HashMap<>();
    private static final List<String> names=new ArrayList<>();
    private static final boolean enabled=Boolean.getBoolean("scope");
    private static final long[] clocks=new long[64],mem=new long[64],bins=new long[192];
    private static final int[] kinds=new int[64];
    private static final LongAdder[] net={new LongAdder(),new LongAdder(),new LongAdder(),new LongAdder()};
    private static final long[] then=new long[4];
    private static final boolean[] count=new boolean[64];
    private static int depth,seq;
    public static void inbound(int n) { net[0].increment(); net[1].add(n); }
    public static void outbound(int n) { net[2].increment(); net[3].add(n); }
    public static void visit(int id) {
        if(depth>0 && Thread.currentThread()==owner) bins[id*3]++;
    }
    private static Thread owner;
    private static long first,last;
    static native long cycles();
    public static void premain(String args,Instrumentation jvm) throws Exception {
        System.load(Path.of("counter.dll").toAbsolutePath().toString());
        if(cycles()<=0) throw new IllegalStateException("cycles");
        for(var s:Files.readAllLines(Path.of("sites.txt"))) {
            String[] p=s.split(" ");
            sites.computeIfAbsent(p[1],ignored->new HashMap<>()).put(p[2],names.size());
            count[names.size()]=p.length==4;
            names.add(p[0]);
        }
        jvm.addTransformer(new Scope());
    }
    public static String[] keys(String[] base) {
        List<String> result=new ArrayList<>(List.of(base));
        result.addAll(List.of("seq","scope","pkt_in","byte_in","pkt_out","byte_out"));
        for(String name:names) for(String unit:List.of("_n","_ns","_B")) result.add(name+unit);
        return result.toArray(String[]::new);
    }
    public static void copy(long[] row) {
        if(depth!=0 || last<=first) throw new IllegalStateException("scope gap");
        row[32]=seq;
        row[33]=enabled?1:0;
        for(int i=0;i<4;i++) {
            long now=net[i].sum();
            row[34+i]=now-then[i];
            then[i]=now;
        }
        System.arraycopy(bins,0,row,38,3*names.size());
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
            if(seq==640) System.out.println("SCOPE phase 640");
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
                boolean in="decoder".equals(names.get(id));
                if(in || "encoder".equals(names.get(id))) {
                    // The packet id and payload, before compression or framing.
                    return new MethodVisitor(Opcodes.ASM8,parent) {
                        void sample() {
                            super.visitVarInsn(Opcodes.ALOAD,in?2:3);
                            super.visitMethodInsn(Opcodes.INVOKEVIRTUAL,"io/netty/buffer/ByteBuf",
                                    "readableBytes","()I",false);
                            super.visitMethodInsn(Opcodes.INVOKESTATIC,SELF,in?"inbound":"outbound","(I)V",false);
                        }
                        public void visitCode() { super.visitCode(); if(in) sample(); }
                        public void visitInsn(int op) {
                            if(!in && op==Opcodes.RETURN) sample();
                            super.visitInsn(op);
                        }
                    };
                }
                return new MethodVisitor(Opcodes.ASM8,parent) {
                    void add(String what) {
                        super.visitLdcInsn(id);
                        super.visitMethodInsn(Opcodes.INVOKESTATIC,SELF,what,"(I)V",false);
                    }
                    public void visitCode() { super.visitCode(); add(count[id]?"visit":"enter"); }
                    public void visitInsn(int op) {
                        if(!count[id] && op>=Opcodes.IRETURN && op<=Opcodes.RETURN) add("exit");
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        return out.toByteArray();
    }
}

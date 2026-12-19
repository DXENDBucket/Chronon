package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;

/** Pinned to the 1.21.1 server verified by loader_depot. No additional RNG calls. */
public final class Cover implements ClassFileTransformer {
    private static final String SELF="chronon/live/Cover";
    private static final String[] fields=("holders ticking near inhabited spawned simulated sections draws block fluid rain "+
        "saveChecks submitted ready sent dropped tracked shifts promoted unloading "+
        "filter_ns census_ns shuffle_ns simulation_ns broadcast_ns tracking_ns distance_ns "+
        "order footprint").split(" ");
    private static final long[][] rows=new long[768][fields.length];
    private static final long[] values=new long[fields.length], begin=new long[7];
    private static final Map<String,Integer> calls=Map.ofEntries(
        Map.entry("aqb.d(Lapz;)Z",11),Map.entry("aqb.a(JLapz;)V",12),
        Map.entry("aqb.a(Ldvi;)V",13),Map.entry("arq.a(Laru;Laqu;Ldvi;)V",14),
        Map.entry("arq.a(Laqv;Ldcd;)V",15),Map.entry("aqt.a()V",16),
        Map.entry("aqb.e(Laqv;)V",17),Map.entry("aqb.f()Z",18),
        Map.entry("aqu.a(Ldvi;)V",19),Map.entry("aqb.l()V",25),Map.entry("aqs.s()Z",26));
    private static final boolean enabled=Boolean.getBoolean("cover219");
    private static final boolean moving=Boolean.getBoolean("move219");
    private static Thread main;
    private static boolean active;
    private static int phase=-1;
    private static final int[] depth=new int[7];

    public static void premain(Instrumentation jvm) {
        if(enabled) jvm.addTransformer(new Cover());
    }
    static void step(int index) {
        if(!enabled) return;
        if(main==null) main=Thread.currentThread();
        if(main!=Thread.currentThread() || phase!=-1 || depth[5]!=0 || depth[6]!=0)
            throw new IllegalStateException("coverage scope");
        if(index>0) System.arraycopy(values,0,rows[index-1],0,values.length);
        Arrays.fill(values,0);
        active=index<rows.length;
        if(active) {
            if(moving && index>0 && index%128==0) System.out.println("MOVE gate "+index);
            return;
        }
        try(var out=new PrintWriter("cover.csv","UTF-8")) {
            out.println("step,"+String.join(",",fields));
            for(int i=0;i<rows.length;i++) {
                out.print(i+1);
                for(long n:rows[i]) { out.print(','); out.print(n); }
                out.println();
            }
            if(out.checkError()) throw new IOException();
        } catch(IOException e) { throw new IllegalStateException(e); }
    }
    public static void count(int id) {
        if(Thread.currentThread()==main && active) values[id]++;
    }
    public static void promoted(boolean changed) { if(changed) count(18); }
    public static void position(long key) {
        if(Thread.currentThread()!=main || !active) return;
        // Fingerprints only. Neither the set nor its order proves RNG equivalence.
        key=(key^(key>>>30))*0xbf58476d1ce4e5b9L;
        key=(key^(key>>>27))*0x94d049bb133111ebL;
        key^=key>>>31;
        values[27]=values[27]*0x100000001b3L+key;
        values[28]+=key;
    }
    public static void split(int next) {
        if(Thread.currentThread()!=main || !active) return;
        long now=System.nanoTime();
        if(phase>=0) values[20+phase]+=now-begin[phase];
        phase=next;
        if(next>=0) begin[next]=now;
    }
    public static void region(int id) {
        if(Thread.currentThread()!=main || !active) return;
        int i=Math.abs(id)-20;
        if(id>0) {
            if(depth[i]++==0) begin[i]=System.nanoTime();
        } else if(--depth[i]==0) values[-id]+=System.nanoTime()-begin[i];
    }
    @Override public byte[] transform(ClassLoader loader,String owner,Class<?> type,ProtectionDomain domain,byte[] bytes) {
        if(owner==null || !switch(owner) {
            case "aqs","aqu","aqb","arq","aqt" -> true;
            default -> false;
        }) return null;
        var reader=new ClassReader(bytes);
        var writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        reader.accept(new ClassVisitor(Opcodes.ASM8,writer) {
            public MethodVisitor visitMethod(int flags,String key,String desc,String sig,String[] thrown) {
                var base=super.visitMethod(flags,key,desc,sig,thrown);
                String full=owner+"."+key+desc;
                boolean outer=full.equals("aqs.t()V"), inner=full.equals("aqu.a(Ldvi;I)V");
                int id=calls.getOrDefault(full,-1);
                if(!outer && !inner && id<0) return base;
                System.out.println("COVER site "+full);
                return new MethodVisitor(Opcodes.ASM8,base) {
                    void call(String name,String d) { super.visitMethodInsn(Opcodes.INVOKESTATIC,SELF,name,d,false); }
                    void emit(String name,int v) { super.visitLdcInsn(v); call(name,"(I)V"); }
                    public void visitCode() {
                        super.visitCode();
                        if(id>=25) emit("region",id);
                        else if(id>=0 && id!=18) emit("count",id);
                    }
                    public void visitLdcInsn(Object v) {
                        if(outer && v instanceof String tag) switch(tag) {
                            case "filteringLoadedChunks" -> emit("split",0);
                            case "naturalSpawnCount" -> emit("split",1);
                            case "spawnAndTick" -> emit("split",2);
                            case "broadcast" -> emit("split",4);
                        }
                        if(inner && "randomTick".equals(v)) emit("count",7);
                        super.visitLdcInsn(v);
                    }
                    public void visitMethodInsn(int op,String cls,String name,String d,boolean face) {
                        String m=cls+"."+name+d;
                        if(outer) switch(m) {
                            case "apz.d()Ldvi;" -> emit("count",0);
                            case "aqb.b(Ldcd;)Z" -> emit("count",2);
                            case "dvi.a(J)V" -> emit("count",3);
                            case "ddh.a(Laqu;Ldvi;Lddh$d;ZZZ)V" -> emit("count",4);
                            case "aqu.a(Ldvi;I)V" -> emit("count",5);
                            case "aqu.a(Ldcd;)Z" -> {
                                super.visitInsn(Opcodes.DUP);
                                super.visitMethodInsn(Opcodes.INVOKEVIRTUAL,"dcd","a","()J",false);
                                call("position","(J)V");
                            }
                        }
                        if(inner) switch(m) {
                            case "dvj.d()Z" -> emit("count",6);
                            case "dtc.b(Laqu;Ljd;Layw;)V" -> emit("count",8);
                            case "epe.b(Ldcw;Ljd;Layw;)V" -> emit("count",9);
                            case "aqu.a(Ljd;)V" -> emit("count",10);
                        }
                        super.visitMethodInsn(op,cls,name,d,face);
                        if(outer && m.equals("aqs$a.<init>(Ldvi;Lapz;)V")) emit("count",1);
                        if(outer && m.equals("ad.c(Ljava/util/List;Layw;)V")) emit("split",3);
                    }
                    public void visitInsn(int op) {
                        if(op>=Opcodes.IRETURN && op<=Opcodes.RETURN) {
                            if(outer) emit("split",-1);
                            if(id>=25) emit("region",-id);
                            if(id==18) { super.visitInsn(Opcodes.DUP); call("promoted","(Z)V"); }
                        }
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        return writer.toByteArray();
    }
}

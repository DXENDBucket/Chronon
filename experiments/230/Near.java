package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.lang.ref.WeakReference;
import java.security.ProtectionDomain;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Mojang dedicated 1.21.1 research JVM only. Always execute DistanceManager.f. */
public final class Near implements ClassFileTransformer {
    public interface Player { double dt(); double dz(); boolean R_(); }
    private static final String SELF="chronon/live/Near";
    private static final String mode=System.getProperty("near230","off");
    private static final boolean verify=mode.equals("verify"),live=mode.equals("live");
    private static volatile Thread main;
    private static volatile boolean unsafe;
    private static final int N=2048;
    private static final long[] keys=new long[N];
    private static final int[] epochs=new int[N];
    private static final boolean[] values=new boolean[N];
    private static int epoch=1,size=-1,expected=-1,depth;
    private static WeakReference<Set<?>> last=new WeakReference<>(null);
    private static int calls,hits,invalidations,membership,rejected,comparisons;
    private static final StringBuilder log=new StringBuilder();
    private static final Set<String> installed=java.util.concurrent.ConcurrentHashMap.newKeySet();

    public static void premain(Instrumentation inst) {
        if(verify||live) inst.addTransformer(new Near());
        else if(!mode.equals("off")) throw new IllegalArgumentException("near230");
    }
    static void step(int index) {
        if(!verify && !live) return;
        if(main==null) main=Thread.currentThread();
        if(main!=Thread.currentThread() || depth!=0 || expected!=-1) throw new IllegalStateException("near scope");
        if(index==0) log.setLength(0);
        else {
            if(unsafe || index==1 && !installed.containsAll(List.of("bsr","aqb","aqo","aqs","aqv","aqw")))
                throw new IllegalStateException("unsupported near230 environment "+installed);
            if(verify) {
                if(calls!=comparisons) throw new IllegalStateException("not compared");
                log.append(index).append(',').append(calls).append(',').append(hits).append(',').append(invalidations)
                    .append(',').append(membership).append(',').append(rejected).append(',').append(comparisons).append('\n');
                if(index==768) try(var file=new FileWriter("near230.csv",java.nio.charset.StandardCharsets.UTF_8)) {
                    file.write("step,calls,hits,invalidations,membership,rejected,comparisons\n");
                    file.write(log.toString());
                } catch(IOException e) { throw new UncheckedIOException(e); }
            }
            if(index==768) System.out.println("NEAR measured "+mode);
        }
        if(verify) calls=hits=invalidations=membership=rejected=comparisons=0;
    }

    public static void scope(int delta) {
        if(main!=null && Thread.currentThread()==main) depth+=delta;
    }
    static void bump() {
        if(++epoch==0) { Arrays.fill(epochs,0); epoch=1; }
    }
    public static void changed() {
        if(main==null) return;
        if(Thread.currentThread()!=main) { unsafe=true; return; }
        bump();
        if(verify) invalidations++;
    }
    public static void membership() {
        changed();
        if(main!=null && Thread.currentThread()==main) {
            size=-1;
            if(verify) membership++;
        }
    }
    public static void moved(Object entity) {
        if(entity instanceof Player) changed();
    }
    static int slot(int x,int z) { return (x+67*z)&(N-1); }

    static boolean distance(Set<?> players,int x,int z) {
        long key=((long)z<<32)|(x&0xffffffffL);
        int i=slot(x,z);
        if(epochs[i]==epoch && keys[i]==key) {
            if(verify) hits++;
            return values[i];
        }
        int before=epoch;
        boolean found=false;
        for(Object obj:players) {
            Player p=(Player)obj;
            if(p.R_()) continue;
            double dx=(x*16+8)-p.dt(),dz=(z*16+8)-p.dz();
            if(dx*dx+dz*dz<16384.0) { found=true; break; }
        }
        if(epoch==before) {
            values[i]=found;
            keys[i]=key;
            epochs[i]=before;
        }
        return found;
    }

    // -1 resumes the original iterator, with the same Set and no repeated graph update.
    public static int query(Set<?> players,int x,int z) {
        if(Thread.currentThread()!=main || depth!=1 || unsafe) return -1;
        if(last.get()!=players || size!=players.size()) {
            bump();
            for(Object obj:players) {
                if(!(obj instanceof Player) || !obj.getClass().getName().equals("aqv")) {
                    if(verify) rejected++;
                    size=-1;
                    return -1;
                }
            }
            if(last.get()!=players) last=new WeakReference<>(players);
            size=players.size();
        }
        int before=epoch;
        int result=distance(players,x,z)?1:0;
        if(before!=epoch || unsafe) return -1;
        if(verify) {
            if(expected!=-1) throw new IllegalStateException("nested predicate");
            expected=result;
            calls++;
        }
        return result;
    }
    public static void compare(boolean value) {
        if(Thread.currentThread()!=main || expected<0) return;
        if((expected!=0)!=value) throw new IllegalStateException("near230 disagreement");
        expected=-1;
        comparisons++;
    }

    @Override public byte[] transform(ClassLoader loader,String cls,Class<?> type,ProtectionDomain domain,byte[] bytes) {
        if(cls==null || !switch(cls){case "aqv","aqw","bsr","aqo","aqs","aqb"->true;default->false;}) return null;
        try {
            ClassReader r=new ClassReader(bytes);
            ClassWriter w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
            int[] sites={0};
            r.accept(new ClassVisitor(ASM8,w) {
                public void visit(int v,int f,String name,String sig,String sup,String[] interfaces) {
                    if(cls.equals("aqv")) {
                        interfaces=Arrays.copyOf(interfaces,interfaces.length+1);
                        interfaces[interfaces.length-1]=SELF+"$Player";
                        sites[0]++;
                    }
                    super.visit(v,f,name,sig,sup,interfaces);
                }
                public MethodVisitor visitMethod(int f,String n,String desc,String sig,String[] exceptions) {
                    var base=super.visitMethod(f,n,desc,sig,exceptions);
                    String k=cls+"."+n+desc;
                    boolean pass=k.equals("aqs.t()V"),ask=k.equals("aqb.b(Ldcd;)Z");
                    boolean position=k.equals("bsr.o(DDD)V"),game=k.equals("aqw.a(Ldct;Ldct;)V");
                    boolean members=k.equals("aqo.a(Laqv;Z)V")||k.equals("aqo.a(Laqv;)V");
                    if(!pass && !ask && !position && !game && !members) return base;
                    return new MethodVisitor(ASM8,base) {
                        void call(String name,String d) { super.visitMethodInsn(INVOKESTATIC,SELF,name,d,false); }
                        void enter(int delta) { super.visitLdcInsn(delta); call("scope","(I)V"); }
                        public void visitCode() {
                            super.visitCode();
                            if(pass) { enter(1); sites[0]++; }
                        }
                        public void visitFieldInsn(int op,String owner,String name,String d) {
                            super.visitFieldInsn(op,owner,name,d);
                            if(op!=PUTFIELD) return;
                            if(position && name.equals("s") && d.equals("Lexc;")) {
                                super.visitVarInsn(ALOAD,0); call("moved","(Ljava/lang/Object;)V"); sites[0]++;
                            }
                            if(game && name.equals("b") && d.equals("Ldct;")) { call("changed","()V"); sites[0]++; }
                        }
                        public void visitInsn(int op) {
                            if(op==RETURN) {
                                if(pass) enter(-1);
                                if(members) { call("membership","()V"); sites[0]++; }
                            }
                            if(ask && op==IRETURN && verify) { super.visitInsn(DUP); call("compare","(Z)V"); }
                            super.visitInsn(op);
                        }
                        public void visitMethodInsn(int op,String owner,String name,String d,boolean itf) {
                            super.visitMethodInsn(op,owner,name,d,itf);
                            if(!ask || !(owner+"."+name+d).equals("aqo.a()Ljava/util/Set;")) return;
                            // This point is downstream of the original coarse check, including its graph work.
                            sites[0]++;
                            super.visitInsn(DUP);
                            for(String field:new String[]{"e","f"}) {
                                super.visitVarInsn(ALOAD,1);
                                super.visitFieldInsn(GETFIELD,"dcd",field,"I");
                            }
                            call("query","(Ljava/util/Set;II)I");
                            if(verify) { super.visitInsn(POP); return; }
                            Label original=new Label();
                            super.visitInsn(DUP);
                            super.visitJumpInsn(IFLT,original);
                            super.visitInsn(SWAP); super.visitInsn(POP); super.visitInsn(IRETURN);
                            super.visitLabel(original);
                            super.visitFrame(F_FULL,2,new Object[]{"aqb","dcd"},2,new Object[]{"java/util/Set",INTEGER});
                            super.visitInsn(POP);
                        }
                    };
                }
            },0);
            if(sites[0]!=(cls.equals("aqo")?2:1)) throw new IllegalStateException(cls+" sites "+sites[0]);
            installed.add(cls);
            System.out.println("NEAR class "+cls+" "+mode);
            return w.toByteArray();
        } catch(Throwable error) {
            unsafe=true;
            error.printStackTrace();
            return new byte[0];
        }
    }
}

package chronon.live;

import java.lang.instrument.*;
import java.security.ProtectionDomain;
import it.unimi.dsi.fastutil.longs.Long2ObjectOpenHashMap;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Last complete server tick, only for the overworld chunks containing bound cores.
 * A send is a call to the server's full-chunk sender, not a client acknowledgement. */
public final class Activity implements ClassFileTransformer {
    static final int SIM=1,SPAWN=2,SEND=4;
    static final boolean enabled=!Boolean.getBoolean("chronon.noInspect");
    private static Activity current;
    private final Object world;
    private final Thread owner=Thread.currentThread();
    private final Long2ObjectOpenHashMap<Cell> cells=new Long2ObjectOpenHashMap<>();
    private long frame,complete,seen=-1;
    private boolean open;

    static final class Cell {
        int references;
        // Never expose partial results if a command is processed during tickServer.
        private long odd=-1,even=-1;
        private int oddFlags,evenFlags;

        void mark(long frame,int flag) {
            if((frame&1)==0) {
                if(even!=frame) { even=frame; evenFlags=0; }
                evenFlags|=flag;
            } else {
                if(odd!=frame) { odd=frame; oddFlags=0; }
                oddFlags|=flag;
            }
        }
        int flags(long frame) {
            if(even==frame) return evenFlags;
            return odd==frame?oddFlags:0;
        }
    }

    Activity(Object world) { this.world=world; }
    void start() {
        if(current!=null) throw new IllegalStateException("only one dedicated server");
        current=this;
    }
    static void begin() {
        var a=current;
        if(a!=null) {
            if(a.owner!=Thread.currentThread() || a.open) throw new IllegalStateException("tick order");
            a.frame++;
            a.open=true;
        }
    }
    void finish(long time) {
        if(open) {
            open=false;
            complete=frame;
            seen=time;
        }
    }
    static long key(Layout.Dock d) {
        return Integer.toUnsignedLong(d.x()>>4)|((long)(d.z()>>4)<<32);
    }
    void watch(Layout.Dock d) {
        long k=key(d);
        Cell c=cells.get(k);
        if(c==null) { c=new Cell(); cells.put(k,c); }
        c.references++;
    }
    void drop(Layout.Dock d) {
        long k=key(d);
        if(--cells.get(k).references==0) cells.remove(k);
    }
    long joined() { return frame; }
    long seen(long joined) { return complete>joined?seen:-1; }
    int flags(Layout.Dock d,long joined) {
        return complete>joined?cells.get(key(d)).flags(complete):0;
    }
    public static void mark(Object world,long key,int flag) {
        var a=current;
        if(a==null || a.world!=world || Thread.currentThread()!=a.owner || !a.open) return;
        var c=a.cells.get(key);
        if(c!=null) c.mark(a.frame,flag);
    }
    static void premain(Instrumentation jvm) {
        if(enabled) jvm.addTransformer(new Activity(null));
    }

    // Minecraft 1.21.1. Use the world and actual chunk parameters, never inferred
    // player positions, geometric coverage, or last-visited global coordinates.
    @Override public byte[] transform(ClassLoader loader,String name,Class<?> type,ProtectionDomain domain,byte[] bytes) {
        int flag="aqu".equals(name)?SIM:"ddh".equals(name)?SPAWN:"arq".equals(name)?SEND:0;
        if(flag==0) return null;
        String target=switch(flag) {
            case SIM -> "(Ldvi;I)V";
            case SPAWN -> "(Laqu;Ldvi;Lddh$d;ZZZ)V";
            default -> "(Laru;Laqu;Ldvi;)V";
        };
        try {
            int[] hits={0};
            var reader=new ClassReader(bytes);
            var writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
            reader.accept(new ClassVisitor(ASM8,writer) {
                public MethodVisitor visitMethod(int access,String id,String sig,String generic,String[] thrown) {
                    var base=super.visitMethod(access,id,sig,generic,thrown);
                    if(!"a".equals(id) || !target.equals(sig)) return base;
                    if(((access&ACC_STATIC)!=0)!=(flag!=SIM)) throw new IllegalStateException("unexpected call");
                    return new MethodVisitor(ASM8,base) {
                        public void visitCode() {
                            super.visitCode();
                            hits[0]++;
                            int level=flag==SEND?1:0;
                            super.visitVarInsn(ALOAD,level);
                            super.visitVarInsn(ALOAD,level+1);
                            super.visitMethodInsn(INVOKEVIRTUAL,"dvi","f","()Ldcd;",false);
                            super.visitMethodInsn(INVOKEVIRTUAL,"dcd","a","()J",false);
                            super.visitLdcInsn(flag);
                            super.visitMethodInsn(INVOKESTATIC,"chronon/live/Activity","mark","(Ljava/lang/Object;JI)V",false);
                        }
                    };
                }
            },0);
            if(hits[0]!=1) throw new IllegalStateException("unexpected sites "+name);
            System.out.println("LIVE activity="+name+" "+flag);
            return writer.toByteArray();
        } catch(Throwable e) {
            e.printStackTrace();
            return new byte[0];
        }
    }
}

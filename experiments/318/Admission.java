package chronon.live;

import java.lang.instrument.ClassFileTransformer;
import java.security.ProtectionDomain;
import java.util.IdentityHashMap;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Passive taps on the real PacketUtils -> TickTask -> server queue path. */
public final class Admission implements ClassFileTransformer {
    static final String SELF="chronon/live/Admission", O="Ljava/lang/Object;";
    static final ThreadLocal<Integer> packet=new ThreadLocal<>();
    static final IdentityHashMap<Object,Integer> pending=new IdentityHashMap<>();
    static volatile long polls;
    static int sites;
    public static void begin(Object p) {
        Integer id;
        synchronized(Arrival.class){id=Arrival.pending.get(p);}
        if(id!=null)packet.set(id);
    }
    public static void end(){packet.remove();}
    static void mark(String name,int id,int value) {
        Visit.event(name,id,polls,value,sites);
    }
    public static void submit(Object server,Object task) {
        if(server!=Loop.server)return;
        Integer id=packet.get();
        if(id==null)return;
        synchronized(pending){if(pending.put(task,id)!=null)throw new IllegalStateException("task reused");}
        mark("qOffer",id,0);
    }
    public static void added(boolean ok,Object server) {
        if(server!=Loop.server)return;
        Integer id=packet.get();
        if(id!=null)mark("qAdded",id,ok?1:0);
    }
    static Integer current(Object task) {
        synchronized(pending){return pending.get(task);}
    }
    public static void head(Object task,Object server,int depth) {
        if(server!=Loop.server)return;
        polls++;
        if(task==null)return;
        Integer id=current(task);
        if(id!=null)mark("qHead",id,depth);
    }
    public static void gate(boolean allowed,Object task,Object server) {
        if(server!=Loop.server)return;
        Integer id=current(task);
        if(id!=null)mark("qGate",id,allowed?1:0);
    }
    public static void take(Object task,Object server) {
        if(server!=Loop.server)return;
        Integer id=current(task);
        if(id!=null)mark("qTake",id,0);
    }
    static void run(Object task) {
        Integer id;
        synchronized(pending){id=pending.remove(task);}
        if(id!=null)mark("qRun",id,0);
    }
    public byte[] transform(ClassLoader loader,String name,Class<?> type,ProtectionDomain pd,byte[] bytes) {
        if(!"zj".equals(name) && !"bph".equals(name))return null;
        var reader=new ClassReader(bytes);
        var writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        reader.accept(new ClassVisitor(ASM8,writer){
            public MethodVisitor visitMethod(int f,String n,String d,String s,String[] ex){
                var base=super.visitMethod(f,n,d,s,ex);
                int k=switch(name+"."+n+d){
                    case "zj.a(Lzg;Lwf;Lbph;)V" -> 1;
                    case "bph.i(Ljava/lang/Runnable;)V" -> 2;
                    case "bph.B()Z" -> 3;
                    default -> 0;
                };
                if(k==0)return base;
                return new MethodVisitor(ASM8,base) {
                    void load(int i){mv.visitVarInsn(ALOAD,i);}
                    void call(String m,String sig){mv.visitMethodInsn(INVOKESTATIC,SELF,m,sig,false);sites++;}
                    public void visitMethodInsn(int op,String owner,String m,String sig,boolean face){
                        String key=owner+"."+m+sig;
                        boolean bind=k==1 && key.equals("bph.c(Ljava/lang/Runnable;)V");
                        boolean add=k==2 && key.equals("java/util/Queue.add("+O+")Z");
                        if(bind){load(0);call("begin","("+O+")V");}
                        if(add){load(0);load(1);call("submit","("+O+O+")V");}
                        super.visitMethodInsn(op,owner,m,sig,face);
                        if(bind)call("end","()V");
                        if(add){mv.visitInsn(DUP);load(0);call("added","(Z"+O+")V");}
                        if(k==3){
                            if(key.equals("java/util/Queue.peek()"+O)){
                                mv.visitInsn(DUP);load(0);load(0);mv.visitFieldInsn(GETFIELD,"bph","e","I");
                                call("head","("+O+O+"I)V");
                            }
                            if(key.equals("bph.e(Ljava/lang/Runnable;)Z")){
                                mv.visitInsn(DUP);load(1);load(0);call("gate","(Z"+O+O+")V");
                            }
                            if(key.equals("java/util/Queue.remove()"+O)){
                                mv.visitInsn(DUP);load(0);call("take","("+O+O+")V");
                            }
                        }
                    }
                };
            }
        },0);
        return writer.toByteArray();
    }
}

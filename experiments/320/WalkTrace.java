package chronon.live;

import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.nio.file.*;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Passive task observer. No Pace, experimental loader, retry, flush or dispatch changes. */
public final class WalkTrace implements ClassFileTransformer {
    static final String SELF="chronon/live/WalkTrace", SERVER="net/minecraft/server/MinecraftServer";
    static volatile Thread main;
    public static void premain(String s,Instrumentation vm) {
        vm.addTransformer(new Admission());
        vm.addTransformer(new WalkTrace());
        Runtime.getRuntime().addShutdownHook(new Thread(Visit::save));
    }
    public static void phase(Object server,int what) {
        Loop.server=server;
        main=Thread.currentThread();
        if(what==0)Visit.tick++;
        Visit.event(switch(what){case 0->"tick";case 1->"tickEnd";case 2->"wait";default->"waitEnd";},
                    0,Admission.polls,0,0);
    }
    public static void dispatch(Object task){Admission.run(task);}
    public static void observe(Object packet,int kind,int value) {
        synchronized(Arrival.class) {
            if(Thread.currentThread()!=main) {
                int id=++Arrival.serial;
                if(Arrival.pending.put(packet,id)!=null)throw new IllegalStateException("duplicate");
                Visit.event("posted",kind,id,value,0);
            } else {
                Integer id=Arrival.pending.remove(packet);
                Visit.event("runPacket",kind,id==null?-1:id,value,0);
            }
        }
    }
    public byte[] transform(ClassLoader loader,String name,Class<?> type,ProtectionDomain pd,byte[] bytes) {
        if(!SERVER.equals(name) && !"aru".equals(name))return null;
        var reader=new ClassReader(bytes);
        var writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        reader.accept(new ClassVisitor(ASM8,writer){
            public MethodVisitor visitMethod(int f,String n,String d,String s,String[] ex){
                var base=super.visitMethod(f,n,d,s,ex);
                int k=switch(name+"."+n+d){
                    case SERVER+".a(Ljava/util/function/BooleanSupplier;)V" -> 0;
                    case SERVER+".v_()V" -> 2;
                    case SERVER+".b(Laln;)V" -> 4;
                    case "aru.a(Lagk;)V" -> 5;
                    case "aru.a(Laie;)V" -> 6;
                    case "aru.a(Lahg;)V" -> 7;
                    default -> -1;
                };
                if(k<0)return base;
                return new MethodVisitor(ASM8,base){
                    void call(String n,String sig){mv.visitMethodInsn(INVOKESTATIC,SELF,n,sig,false);}
                    void phase(int k){
                        mv.visitVarInsn(ALOAD,0);mv.visitLdcInsn(k);
                        call("phase","(Ljava/lang/Object;I)V");
                    }
                    public void visitCode(){
                        super.visitCode();
                        if(k<4){phase(k);return;}
                        mv.visitVarInsn(ALOAD,1);
                        if(k==4){call("dispatch","(Ljava/lang/Object;)V");return;}
                        mv.visitLdcInsn(k-4);
                        if(k==7)mv.visitInsn(ICONST_0);
                        else {
                            mv.visitVarInsn(ALOAD,1);
                            mv.visitMethodInsn(INVOKEVIRTUAL,k==5?"agk":"aie",k==5?"b":"f","()I",false);
                        }
                        call("observe","(Ljava/lang/Object;II)V");
                    }
                    public void visitInsn(int op){
                        if(k<4 && op==RETURN)phase(k+1);
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        return writer.toByteArray();
    }
}

final class Loop { static volatile Object server; }
final class Arrival {
    static final IdentityHashMap<Object,Integer> pending=new IdentityHashMap<>();
    static int serial;
}
final class Visit {
    static volatile int tick;
    static final StringBuilder rows=new StringBuilder("step,ns,event,x,a,b,c\n");
    static synchronized void event(String event,int x,long a,long b,long c) {
        rows.append(tick).append(',').append(System.nanoTime()).append(',').append(event).append(',')
            .append(x).append(',').append(a).append(',').append(b).append(',').append(c).append('\n');
    }
    static synchronized void save() {
        try {Files.writeString(Path.of("walk-queue.csv"),rows,StandardOpenOption.CREATE_NEW);}
        catch(java.io.IOException e){throw new java.io.UncheckedIOException(e);}
    }
}

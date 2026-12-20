package chronon.probe;

import java.lang.instrument.*;
import java.lang.reflect.*;
import java.nio.file.*;
import java.security.ProtectionDomain;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

public final class Fixed implements ClassFileTransformer {
    static final Map<Long,List<String>> actions=new TreeMap<>();
    static Object dimension,source,manager,ticket;
    static Method time,execute;
    static long zero=-1,previous=-1;

    public static void premain(String arg,Instrumentation vm) throws Exception {
        for(String line:Files.readAllLines(Path.of(arg))) {
            var a=line.split(" ",2);
            actions.computeIfAbsent(Long.valueOf(a[0]),i->new ArrayList<>()).add(a[1]);
        }
        vm.addTransformer(new Fixed());
    }
    static void lease(boolean give) throws ReflectiveOperationException {
        var type=Class.forName("aqz");
        var pos=Class.forName("dcd");
        if(give)ticket=type.getMethod("a",String.class,Comparator.class)
            .invoke(null,"fixed257",Comparator.<Integer>naturalOrder());
        Object cache=dimension.getClass().getMethod("l").invoke(dimension);
        var f=Class.forName("aqs").getDeclaredField("c");f.setAccessible(true);
        Class.forName("aqk").getMethod(give?"a":"b",type,pos,int.class,Object.class)
            .invoke(f.get(cache),ticket,pos.getConstructor(int.class,int.class).newInstance(33,0),33,33);
        if(!give)ticket=null;
    }
    public static void after(Object server) throws ReflectiveOperationException {
        if(time==null) {
            var srv=Class.forName("net.minecraft.server.MinecraftServer");
            dimension=srv.getMethod("I").invoke(server);
            time=Class.forName("dcw").getMethod("Z");
            source=srv.getMethod("aI").invoke(server);
            manager=srv.getMethod("aH").invoke(server);
            execute=Class.forName("eu").getMethod("a",Class.forName("et"),String.class);
        }
        long now=(long)time.invoke(dimension);
        if(zero<0)zero=(now+7)&~7L;
        if(previous>=0 && previous+1!=now)throw new IllegalStateException("game clock");
        previous=now;
        var due=actions.remove(now-zero);
        if(due==null)return;
        for(String op:due) {
            var pair=op.split(" ",2);
            if(pair[1].equals("+"))lease(true);
            else if(pair[1].equals("-"))lease(false);
            else if(!pair[1].equals("."))execute.invoke(manager,source,pair[1]);
            System.out.println("FIXED "+pair[0]+" "+zero+" "+now+" "+time.invoke(dimension));
        }
        if(actions.isEmpty() && ticket!=null)throw new IllegalStateException("leak");
    }
    public byte[] transform(ClassLoader cl,String key,Class<?> type,ProtectionDomain domain,byte[] data) {
        if(!"chronon/live/Agent".equals(key))return null;
        var r=new ClassReader(data);
        var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w) {
            public MethodVisitor visitMethod(int flags,String n,String desc,String sign,String[] ex) {
                var mv=super.visitMethod(flags,n,desc,sign,ex);
                if(!(n+desc).equals("finish(Ljava/lang/Object;)V"))return mv;
                return new MethodVisitor(ASM8,mv) {
                    public void visitInsn(int op) {
                        if(op==RETURN) {
                            mv.visitVarInsn(ALOAD,0);
                            mv.visitMethodInsn(INVOKESTATIC,"chronon/probe/Fixed","after","(Ljava/lang/Object;)V",false);
                        }
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

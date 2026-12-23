package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.LongAdder;
import java.util.function.Function;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Only the host's Runnable factories on the bound main ports may use a direct reply. */
public final class Bridge implements ClassFileTransformer {
    static final String SELF="chronon/live/Bridge", DIRECT=SELF+"$Direct",O="Ljava/lang/Object;";
    static final String FN="Ljava/util/function/Function;",CF="Ljava/util/concurrent/CompletableFuture;";
    static final boolean enabled=Boolean.getBoolean("direct328"),trace=Boolean.getBoolean("inspect328");
    static final Object[] ports=new Object[3],queues=new Object[3];
    static volatile int count;
    static int sites;
    static final LongAdder ordinary=new LongAdder(),fast=new LongAdder();
    static void setup(Instrumentation vm) {
        vm.addTransformer(new Bridge());
        if(trace)Watch.setup(vm);
        Runtime.getRuntime().addShutdownHook(new Thread(()->{
            try(var out=new PrintWriter("bridge328.csv")) {
                out.println("enabled,trace,ports,sites,ordinary,fast");
                out.println((enabled?1:0)+","+(trace?1:0)+","+count+","+sites+","+ordinary.sum()+","+fast.sum());
            } catch(IOException e) {throw new UncheckedIOException(e);}
        }));
    }
    public static void bind(Object port,Object queue) {
        if(count==3 || index(ports,port)>=0 || index(queues,queue)>=0)throw new IllegalStateException("main port");
        ports[count]=port;queues[count]=queue;count++;
    }
    static int index(Object[] a,Object target) {
        for(int i=0,n=count;i<n;i++)if(a[i]==target)return i;
        return -1;
    }
    record Request(Runnable body,Function<Object,?> original) implements Function<Object,Object> {
        public Object apply(Object x){return original.apply(x);}
    }
    public static Function<?,?> tag(Function<Object,?> original,Runnable body) {
        return new Request(body,original);
    }
    public static boolean select(Object port,Object fn) {
        if(index(ports,port)<0)return false;
        if(enabled && fn instanceof Request){fast.increment();return true;}
        ordinary.increment();return false;
    }
    public static final class Direct implements Runnable {
        final Runnable body;
        final Object unit;
        public final CompletableFuture<Object> future=new CompletableFuture<>();
        Direct(Runnable r,Object unit){body=r;this.unit=unit;}
        public void run(){body.run();future.complete(unit);}
    }
    public static Direct build(Object fn,Object unit) {return new Direct(((Request)fn).body(),unit);}
    public byte[] transform(ClassLoader l,String name,Class<?> c,ProtectionDomain pd,byte[] data) {
        if(!"aqe".equals(name) && !"aqb".equals(name) && !"bpj".equals(name))return null;
        var reader=new ClassReader(data);
        var writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        reader.accept(new ClassVisitor(ASM8,writer){
            public MethodVisitor visitMethod(int f,String n,String d,String s,String[] ex) {
                var base=super.visitMethod(f,n,d,s,ex);
                String k=name+"."+n+d;
                return new MethodVisitor(ASM8,base){
                    void load(int i){mv.visitVarInsn(ALOAD,i);}
                    void call(String key,String sig){mv.visitMethodInsn(INVOKESTATIC,SELF,key,sig,false);}
                    public void visitFieldInsn(int op,String owner,String field,String desc) {
                        super.visitFieldInsn(op,owner,field,desc);
                        if(op==PUTFIELD && owner.equals("aqb") && field.equals("D")) {
                            load(19);load(6);call("bind","("+O+O+")V");sites++;
                        }
                    }
                    public void visitInvokeDynamicInsn(String key,String desc,Handle h,Object... args) {
                        super.visitInvokeDynamicInsn(key,desc,h,args);
                        if(k.equals("aqe.a(Ljava/lang/Runnable;JLjava/util/function/IntSupplier;)Laqe$a;")
                           && desc.equals("(Ljava/lang/Runnable;)"+FN)) {
                            if(enabled){load(0);call("tag","("+FN+"Ljava/lang/Runnable;)"+FN);}
                            sites++;
                        }
                    }
                    public void visitCode() {
                        super.visitCode();
                        if(!k.equals("bpj.b("+FN+")"+CF))return;
                        sites++;
                        load(0);load(1);call("select","("+O+O+")Z");
                        Label stock=new Label();
                        mv.visitJumpInsn(IFEQ,stock);
                        load(1);mv.visitFieldInsn(GETSTATIC,"azs","a","Lazs;");
                        call("build","("+O+O+")L"+DIRECT+";");
                        mv.visitVarInsn(ASTORE,3);
                        load(0);load(3);
                        mv.visitMethodInsn(INVOKEINTERFACE,"bpj","a","("+O+")V",true);
                        load(3);mv.visitFieldInsn(GETFIELD,DIRECT,"future",CF);mv.visitInsn(ARETURN);
                        mv.visitLabel(stock);mv.visitFrame(F_SAME,0,null,0,null);
                    }
                };
            }
        },0);
        return writer.toByteArray();
    }
}

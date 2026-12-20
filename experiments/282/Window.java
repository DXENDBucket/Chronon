package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Consumer;
import java.util.stream.Stream;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Research fixture only. All original visitor calls, mailbox turns, replies and interpretation. */
public final class Window implements ClassFileTransformer {
    static final String SELF="chronon/live/Window",OBJ="Ljava/lang/Object;",CF="Ljava/util/concurrent/CompletableFuture;";
    static final ThreadLocal<Run> scope=new ThreadLocal<>();
    static final ConcurrentLinkedQueue<Run> log=new ConcurrentLinkedQueue<>();
    static final ConcurrentHashMap<Region,AtomicInteger> writes=new ConcurrentHashMap<>();
    static volatile Runnable first; // deterministic adversary in the isolated storage test
    static volatile boolean lab,fault;
    public static void failInStorage(int x,int z)throws IOException{
        if(fault && x==31 && z==31){fault=false;throw new IOException("isolated slot failure");}
    }
    static int width;
    record Region(Object worker,int x,int z){}
    record Read(Object pos,Object visitor,CompletableFuture<?> future){}
    static final class Run {
        final Read[] pending=new Read[32];
        final Region region;
        final int before,depth;
        int submitted,done,peak,failed,after,bits;
        long elapsed;
        boolean draining;
        Read current;
        Run(Region r){
            region=r;
            before=count(r);
            depth=lab || (r.x>0 && r.x<=7 && (r.z==-1 || r.z==0) && before==0)?width:1;
        }
    }
    static void require(boolean value){if(!value)throw new IllegalStateException("scan window");}
    static int count(Region key){var x=writes.get(key);return x==null?0:x.get();}
    public static void edit(Object worker,int x,int z){
        if(x>=32 && x<256 && z>=-32 && z<32)
            writes.computeIfAbsent(new Region(worker,x>>5,z>>5),k->new AtomicInteger()).incrementAndGet();
    }
    public static boolean hold(CompletableFuture<?> reply,Object worker,Object pos,Object visitor,int x,int z){
        Run r=scope.get();
        if(r==null)return false;
        require(!r.draining && r.region.worker==worker && x==32*r.region.x+(r.submitted&31)
                && z==32*r.region.z+(r.submitted>>5) && r.submitted<1024);
        int at=r.submitted++-r.done;
        require(at<r.depth);
        r.peak=Math.max(r.peak,at+1);
        if(r.depth==1){r.current=new Read(pos,visitor,reply);return false;}
        r.pending[at]=new Read(pos,visitor,reply);
        return true;
    }
    public static Object resume(Object w,Object pos) {
        Run r=scope.get();
        if(r==null || !r.draining)return null;
        require(w==r.region.worker && r.current.pos==pos);
        return r.current.visitor;
    }
    public static CompletableFuture<?> reply(){return scope.get().current.future;}
    static void consumed(Run r){
        require(r.current!=null && r.current.future.isDone());
        if(r.current.future.isCompletedExceptionally())r.failed++;
        r.current=null;
        if(++r.done==1 && first!=null)first.run();
    }
    @SuppressWarnings({"unchecked","rawtypes"})
    public static void walk(Stream stream,Consumer fn,Object worker,int rx,int rz,BitSet result) {
        require(scope.get()==null);
        var r=new Run(new Region(worker,rx,rz));
        long start=System.nanoTime();
        scope.set(r);
        try {
            var it=stream.spliterator();
            while(r.done<1024){
                for(int i=0;i<r.depth;i++)require(it.tryAdvance(fn));
                if(r.depth==1)consumed(r);
                else{
                    r.draining=true;
                    for(int i=0;i<r.depth;i++){
                        r.current=r.pending[i];
                        r.pending[i]=null;
                        fn.accept(r.current.pos);
                        consumed(r);
                    }
                    r.draining=false;
                }
            }
            require(!it.tryAdvance(q->{}) && r.submitted==r.done);
        } finally {scope.remove();}
        r.elapsed=System.nanoTime()-start;
        r.after=count(r.region);
        r.bits=result.cardinality();
        log.add(r);
    }
    static void save(){
        try(var out=new PrintWriter("window.csv","UTF-8")){
            out.println("rx,rz,width,before,after,issued,done,peak,failed,bits,elapsed");
            for(Run r:log)out.println(r.region.x+","+r.region.z+","+r.depth+","+r.before+","+r.after+","+
                r.submitted+","+r.done+","+r.peak+","+r.failed+","+r.bits+","+r.elapsed);
            if(out.checkError())throw new IOException();
        }catch(IOException e){throw new UncheckedIOException(e);}
    }
    public static void premain(String arg,Instrumentation vm){lab=true;setup(vm,Integer.parseInt(arg));}
    static void setup(Instrumentation vm,int n){
        require(n==1 || n==32);
        width=n;
        vm.addTransformer(new Window());
        Runtime.getRuntime().addShutdownHook(new Thread(Window::save));
    }
    public byte[] transform(ClassLoader loader,String name,Class<?> c,ProtectionDomain pd,byte[] data){
        if(!name.equals("dwl"))return null;
        var reader=new ClassReader(data);
        var writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        int[] sites={0,0,0};
        reader.accept(new ClassVisitor(ASM8,writer){
            public MethodVisitor visitMethod(int f,String n,String d,String sig,String[] ex) {
                var mv=super.visitMethod(f,n,d,sig,ex);
                int k=switch(n+d) {
                    case "c(II)Ljava/util/BitSet;"->0;
                    case "a(Ljava/util/BitSet;Ldcd;)V"->1;
                    case "a(Ldcd;Lub;)"+CF->2;
                    case "b(Ldcd;Luv;)Lcom/mojang/datafixers/util/Either;"->3;
                    default->-1;
                };
                if(k<0)return mv;
                return new MethodVisitor(ASM8,mv){
                    final Label join=new Label();
                    void call(String n,String d){mv.visitMethodInsn(INVOKESTATIC,SELF,n,d,false);}
                    void xy(int pos){
                        for(String field:new String[]{"e","f"}){
                            mv.visitVarInsn(ALOAD,pos);mv.visitFieldInsn(GETFIELD,"dcd",field,"I");
                        }
                    }
                    public void visitCode(){
                        super.visitCode();
                        if(k==2){
                            sites[k]++;mv.visitVarInsn(ALOAD,0);xy(1);call("edit","("+OBJ+"II)V");
                        }
                        if(k!=1)return;
                        // A resumed slot starts at the original join, inside the original catch region.
                        Label fresh=new Label();
                        mv.visitVarInsn(ALOAD,0);mv.visitVarInsn(ALOAD,2);
                        call("resume","("+OBJ+OBJ+")"+OBJ);
                        mv.visitTypeInsn(CHECKCAST,"vf");mv.visitVarInsn(ASTORE,3);
                        mv.visitVarInsn(ALOAD,3);mv.visitJumpInsn(IFNULL,fresh);
                        call("reply","()"+CF);mv.visitJumpInsn(GOTO,join);
                        mv.visitLabel(fresh);
                        mv.visitFrame(F_NEW,4,new Object[]{"dwl","java/util/BitSet","dcd","vf"},0,null);
                    }
                    public void visitMethodInsn(int op,String o,String m,String desc,boolean itf){
                        if(k==3 && lab && o.equals("dwq") && m.equals("a") && desc.equals("(Ldcd;Luv;)V")){
                            xy(1);call("failInStorage","(II)V");
                        }
                        if(k==0 && o.equals("java/util/stream/Stream") && m.equals("forEach")){
                            sites[k]++;mv.visitVarInsn(ALOAD,0);mv.visitVarInsn(ILOAD,1);
                            mv.visitVarInsn(ILOAD,2);mv.visitVarInsn(ALOAD,5);
                            call("walk","(Ljava/util/stream/Stream;Ljava/util/function/Consumer;"+OBJ+"IILjava/util/BitSet;)V");
                            return;
                        }
                        super.visitMethodInsn(op,o,m,desc,itf);
                        if(k==1 && o.equals("dwl") && m.equals("a") && desc.equals("(Ldcd;Luv;)"+CF)){
                            sites[k]++;mv.visitInsn(DUP);mv.visitVarInsn(ALOAD,0);
                            mv.visitVarInsn(ALOAD,2);mv.visitVarInsn(ALOAD,3);xy(2);
                            call("hold","("+CF+OBJ+OBJ+OBJ+"II)Z");
                            mv.visitJumpInsn(IFEQ,join);mv.visitInsn(POP);mv.visitInsn(RETURN);
                            mv.visitLabel(join);
                            mv.visitFrame(F_NEW,4,new Object[]{"dwl","java/util/BitSet","dcd","vf"},1,
                                new Object[]{"java/util/concurrent/CompletableFuture"});
                        }
                    }
                };
            }
        },ClassReader.EXPAND_FRAMES);
        require(Arrays.equals(sites,new int[]{1,1,1}));
        return writer.toByteArray();
    }
}

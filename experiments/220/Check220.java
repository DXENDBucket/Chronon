package chronon.live;

import it.unimi.dsi.fastutil.longs.*;
import java.lang.instrument.Instrumentation;
import java.lang.invoke.MethodHandles;
import java.util.*;
import java.util.concurrent.CompletableFuture;
import java.util.function.BooleanSupplier;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Run only in a standalone JVM. Rebind selected local method bodies to a test fixture.
 * No server, registries, storage, network, or distribution of transformed game classes. */
public final class Check220 {
    private static final String self=Type.getInternalName(Check220.class);
    private static final String fixture=Type.getInternalName(Fixture.class);
    private static final String holder=Type.getInternalName(Holder.class);
    private static final boolean array=Set.of("array","both","verify").contains(System.getProperty("scan220"));
    private static final boolean verify="verify".equals(System.getProperty("scan220"));
    private static int cases;
    private static long clock;
    private static ArrayList<String> log;

    public static void premain(String args,Instrumentation inst) { Scan220.premain(inst); }
    public static long now() { log.add("clock "+clock); return clock; }
    private static void require(boolean ok) {
        if(!ok) throw new AssertionError("case "+cases);
    }

    public record Pos(long a) {}
    public static class Chunk {
        Pos pos;
        boolean dirty;
        public Pos f() { return pos; }
    }
    public static final class Full extends Chunk {}
    public static final class Wrapper extends Chunk {}
    public static final class Holder {
        final int id;
        final CompletableFuture<Void> ready=new CompletableFuture<>();
        final Chunk chunk;
        boolean accessible;
        Holder(int id,int key,boolean mixed) {
            this.id=id;
            int state=mixed?id%9:0;
            chunk=switch(state) {
                case 1 -> null;
                case 2 -> new Chunk();
                case 3 -> new Wrapper();
                default -> new Full();
            };
            if(chunk!=null) {
                chunk.pos=new Pos(key);
                chunk.dirty=state!=4;
            }
            accessible=state!=5;
            if(state!=6) ready.complete(null);
        }
        public int o() { return id%11==1?1:0; }
        public boolean k() { log.add("check "+id); return accessible; }
        public boolean h() { log.add("ready "+id); return ready.isDone(); }
        public Chunk p() { log.add("latest "+id); return chunk; }
        public void l() { log.add("refresh "+id); accessible=(id&1)==0; }
    }

    public static class Fixture {
        public final Long2ObjectLinkedOpenHashMap<Holder> o=new Long2ObjectLinkedOpenHashMap<>();
        public volatile Long2ObjectLinkedOpenHashMap<Holder> p=o.clone();
        public final Long2ObjectLinkedOpenHashMap<Holder> q=new Long2ObjectLinkedOpenHashMap<>();
        public final LongSet z=new LongOpenHashSet();
        public final Long2LongMap M=new Long2LongOpenHashMap();
        public final Queue<Runnable> N=new ArrayDeque<>();
        public boolean A;
        public Scan220.Order chronon$order220;
        boolean optimized;
        int successes;
        public boolean f() { throw new AssertionError(); }
        public void b(BooleanSupplier time) { throw new AssertionError(); }
        public Iterable<?> k() { throw new AssertionError(); }
        public Iterable<?> chronon$view220() { return k(); }
        public void a(long key,Holder h) { log.add("schedule "+key+" "+h.id); }
        public boolean a(Chunk c) {
            log.add("save "+c.pos.a+" "+c.dirty);
            if(!c.dirty) return false;
            successes++;
            c.dirty=false;
            return true;
        }

        void publish(int n,boolean mixed,int generation) {
            o.clear();
            for(int i=0;i<n;i++) {
                int key=(generation&1)==0?i:n-i-1;
                int id=generation*10000+key;
                o.put(key,new Holder(id,key,mixed));
                if(mixed && key%9==7) M.put(key,clock+1);
            }
            A=true;
            require(f() && chronon$order220==null && !f());
            log.add("publish "+n+" "+generation);
        }
        void filter() {
            if(optimized) Scan220.tickVisible(p.size());
            var previous=chronon$order220;
            var expected=p.values().iterator();
            var cursor=chronon$view220().iterator();
            if(optimized) require(chronon$order220!=null && (previous==null || previous==chronon$order220));
            while(expected.hasNext()) {
                var h=expected.next();
                require(cursor.hasNext() && cursor.next()==h);
                log.add("filter "+h.id+" "+h.ready.isDone());
            }
            require(!cursor.hasNext());
            try {
                cursor.next();
                throw new AssertionError("over-read");
            } catch(NoSuchElementException expectedEnd) { }
        }
        void scan(int limit,boolean replace) {
            int start=successes;
            int[] calls={0};
            var original=p;
            b(()->{
                int call=calls[0]++;
                log.add("budget "+call+" "+(call<limit));
                // Call zero checks the unload queue. Later calls are inside the visible scan.
                if(replace && call==2) {
                    publish(p.size(),true,1);
                    filter();
                }
                if(call==4 && original.size()>6) original.get(6).ready.complete(null);
                if(call==5) clock++;
                return call<limit;
            });
            require(successes-start<=20);
            log.add("end "+successes+" "+M+" "+z.size()+" "+q.size()+" "+N.size());
        }
    }

    private static String type(String cls) {
        return switch(cls) {
            case "apz" -> holder;
            case "dcd" -> self+"$Pos";
            case "duy" -> self+"$Chunk";
            case "dvi" -> self+"$Full";
            case "dvh" -> self+"$Wrapper";
            default -> cls;
        };
    }

    private static Class<? extends Fixture> model(byte[] code,String suffix) throws Exception {
        String name=self+suffix;
        var out=new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        out.visit(V21,ACC_PUBLIC,name,null,fixture,null);
        var init=out.visitMethod(ACC_PUBLIC,"<init>","()V",null,null);
        init.visitCode();
        init.visitVarInsn(ALOAD,0);
        init.visitMethodInsn(INVOKESPECIAL,fixture,"<init>","()V",false);
        init.visitInsn(RETURN);
        init.visitMaxs(0,0);
        init.visitEnd();
        new ClassReader(code).accept(new ClassVisitor(ASM8) {
            @Override public MethodVisitor visitMethod(int flags,String method,String desc,String sig,String[] thrown) {
                switch(method+desc) {
                    case "b(Ljava/util/function/BooleanSupplier;)V","f()Z","d(Lapz;)Z",
                            "k()Ljava/lang/Iterable;","chronon$view220()Ljava/lang/Iterable;" -> {}
                    default -> { return null; }
                }
                var methodOut=out.visitMethod(ACC_PUBLIC,method,desc.replace("Lapz;","L"+holder+";"),null,null);
                return new MethodVisitor(ASM8,methodOut) {
                    @Override public void visitTypeInsn(int op,String key) { super.visitTypeInsn(op,type(key)); }
                    @Override public void visitFieldInsn(int op,String cls,String key,String desc) {
                        super.visitFieldInsn(op,cls.equals("aqb")?fixture:cls,key,desc);
                    }
                    @Override public void visitMethodInsn(int op,String cls,String key,String desc,boolean face) {
                        if(cls.equals("java/lang/System") && key.equals("currentTimeMillis")) {
                            super.visitMethodInsn(INVOKESTATIC,self,"now","()J",false);
                            return;
                        }
                        for(String src:new String[]{"apz","dcd","duy"})
                            desc=desc.replace("L"+src+";","L"+type(src)+";");
                        super.visitMethodInsn(op,cls.equals("aqb")?name:type(cls),key,desc,face);
                    }
                };
            }
        },ClassReader.SKIP_FRAMES|ClassReader.SKIP_DEBUG);
        out.visitEnd();
        return MethodHandles.lookup().defineClass(out.toByteArray()).asSubclass(Fixture.class);
    }

    private static List<String> run(Class<? extends Fixture> type,boolean candidate,int n,
                                    int budget,boolean mixed,boolean replace) throws Exception {
        log=new ArrayList<>();
        clock=11_000;
        Fixture f=type.getConstructor().newInstance();
        f.optimized=candidate && array;
        f.publish(n,mixed,0);
        f.scan(0,false);
        require(f.successes==0 && f.chronon$order220==null);
        f.filter();
        f.filter();
        f.scan(budget,replace);
        if(!mixed) require(f.successes==Math.min(20,Math.min(n,Math.max(budget-1,0))));
        f.scan(10_000,false);
        f.publish(n,!mixed,2);
        f.scan(2,false);
        f.filter();
        // The cached order must not freeze later future completions, dirtiness or cooldowns.
        for(var h:f.p.values()) {
            h.ready.complete(null);
            if(h.chunk!=null) h.chunk.dirty=true;
        }
        clock+=10_000;
        f.scan(10_000,false);
        if(n==2201) {
            for(int i=0;i<n;i++) {
                f.z.add(i);
                int id=i;
                f.N.add(()->log.add("run "+id));
            }
            f.scan(0,false);
            require(f.N.size()==2000 && f.q.size()>=200);
            f.scan(10_000,false);
            require(f.N.isEmpty());
        }
        return log;
    }

    public static void main(String[] args) throws Exception {
        for(String cls:new String[]{"aqb","aqs"}) {
            Class<?> game=Class.forName(cls,false,Check220.class.getClassLoader());
            game.getDeclaredMethods(); // Link and verify the complete transformed classes without initialization.
            if(cls.equals("aqb") && array) game.getDeclaredField("chronon$order220");
        }
        byte[] bytes;
        try(var in=Check220.class.getResourceAsStream("/aqb.class")) { bytes=in.readAllBytes(); }
        var reference=model(bytes,"Reference");
        var transformed=model(new Scan220().transform(null,"aqb",null,null,bytes),"Patched");
        Scan220.step(0,1);
        for(int n:new int[]{0,1,7,19,20,21,64,257,2201})
            for(int limit:new int[]{0,1,2,7,20,21,22,10_000})
                for(int variant=0;variant<4;variant++) {
                    if(n==2201 && limit!=10_000) continue;
                    var a=run(reference,false,n,limit,(variant&1)!=0,(variant&2)!=0);
                    var b=run(transformed,true,n,limit,(variant&1)!=0,(variant&2)!=0);
                    require(a.equals(b));
                    cases++;
                }
        Scan220.step(1,1);
        if(verify) {
            Fixture f=transformed.getConstructor().newInstance();
            f.publish(1,false,0);
            f.filter();
            f.p.put(0,new Holder(1,0,false)); // Deliberate unsupported in-place replacement.
            try {
                f.chronon$view220().iterator().next();
                throw new AssertionError("missed identity mutation");
            } catch(IllegalStateException ex) {
                require(ex.getMessage().contains("order mismatch at 0"));
            }
        }
        System.out.println("CHECK220 mode="+System.getProperty("scan220")+" cases="+cases+" mutant="+verify);
    }
}

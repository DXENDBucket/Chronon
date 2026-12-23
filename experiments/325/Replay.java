package chronon.live;

import java.io.*;
import java.lang.invoke.*;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.util.*;
import java.util.zip.GZIPInputStream;
import java.util.stream.Stream;
import com.mojang.datafixers.util.Either;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Compare original and transformed game methods without booting registries or a world. */
public final class Replay extends ClassLoader {
    static final int LEVELS=48;
    final MethodHandle add,move,pick,cancel;
    static final Class<?> POS;
    static final MethodHandle position;
    static {
        try {
            POS=Class.forName("dcd");
            position=MethodHandles.lookup().findConstructor(POS,MethodType.methodType(void.class,long.class))
                .asType(MethodType.methodType(Object.class,long.class));
        } catch(ReflectiveOperationException e) {throw new ExceptionInInitializerError(e);}
    }
    static void check(boolean cond) {
        if(!cond)throw new AssertionError("priority order or membership");
    }
    Replay(byte[] code) throws Throwable {
        var cls=defineClass("aqd",code,0,code.length);
        var q=cls.getConstructor(String.class,int.class).newInstance("test",Integer.MAX_VALUE);
        var lookup=MethodHandles.privateLookupIn(cls,MethodHandles.lookup());
        add=lookup.findVirtual(cls,"a",MethodType.methodType(void.class,Optional.class,long.class,int.class)).bindTo(q);
        var m=lookup.findVirtual(cls,"a",MethodType.methodType(void.class,int.class,POS,int.class));
        move=m.bindTo(q).asType(MethodType.methodType(void.class,int.class,Object.class,int.class));
        cancel=lookup.findVirtual(cls,"a",MethodType.methodType(void.class,long.class,boolean.class)).bindTo(q);
        pick=lookup.findVirtual(cls,"a",MethodType.methodType(Stream.class)).bindTo(q);
    }
    void add(long k,int level,int id) throws Throwable {
        Optional<Integer> value=id<0?Optional.empty():Optional.of(id);
        add.invokeExact(value,k,level);
    }
    void shift(int from,long key,int to) throws Throwable {
        move.invokeExact(from,(Object)position.invokeExact(key),to);
    }
    @SuppressWarnings("unchecked")
    List<Integer> next() throws Throwable {
        Stream<Either<Integer,Runnable>> items=(Stream<Either<Integer,Runnable>>)pick.invokeExact();
        return items==null?List.of():items.map(e->e.left().orElseThrow()).toList();
    }
    static byte[] isolated() throws IOException {
        // Replace only the upper-bound read normally supplied by the game registries.
        try(var in=Replay.class.getResourceAsStream("/aqd.class")){
            var reader=new ClassReader(in);
            var writer=new ClassWriter(reader,0);
            reader.accept(new ClassVisitor(ASM8,writer) {
                public MethodVisitor visitMethod(int f,String n,String d,String s,String[] ex) {
                    var base=super.visitMethod(f,n,d,s,ex);
                    if(!n.equals("<clinit>"))return base;
                    return new MethodVisitor(ASM8,base) {
                        public void visitFieldInsn(int op,String owner,String key,String desc) {
                            if(op==GETSTATIC && owner.equals("aqa") && key.equals("b"))mv.visitIntInsn(BIPUSH,LEVELS-2);
                            else super.visitFieldInsn(op,owner,key,desc);
                        }
                    };
                }
            },0);
            return writer.toByteArray();
        }
    }
    void edges() throws Throwable {
        // Equal-rank removal and insertion must move the key to the end, even without a rank change.
        add(0,32,1);add(-1,32,2);shift(32,0,32);
        check(next().equals(List.of(2)) && next().equals(List.of(1)));
        add(1,33,3);add(1,32,4);add(1,32,5);shift(32,1,33);
        check(next().equals(List.of(3,4,5)));
        add(-7,31,6);add(-7,31,-1);shift(31,-7,32);cancel.invokeExact(-7L,false);
        check(next().equals(List.of(6)));
        add(-7,33,7);shift(33,-7,33);cancel.invokeExact(-7L,true);
        shift(44,1,35);shift(LEVELS,2,31);
        check(next().isEmpty());
    }
    static void replay(Replay baseline,Replay trial,Path file) throws Throwable {
        var coords=new HashMap<Long,Long>();
        var expected=new ArrayDeque<Integer>();
        long adds=0,moves=0,picks=0,asks=0;
        try(var in=new BufferedReader(new InputStreamReader(new GZIPInputStream(Files.newInputStream(file))))) {
            check(in.readLine().equals("step,ns,ch,event,id,a,b,c"));
            for(String line;(line=in.readLine())!=null;) {
                String[] c=line.split(",");
                long id=Long.parseLong(c[4]);
                int a=Integer.parseInt(c[5]), b=Integer.parseInt(c[6]);
                switch(c[3]) {
                    case "receive" -> coords.put(id,((long)b<<32)|(a&0xffffffffL));
                    case "add" -> {
                        check(a<LEVELS);
                        long key=coords.remove(id);
                        baseline.add(key,a,(int)id);trial.add(key,a,(int)id);adds++;
                    }
                    case "move" -> {
                        check(a<LEVELS && b<LEVELS);
                        baseline.shift(a,id,b);trial.shift(a,id,b);moves++;
                    }
                    case "pick" -> {
                        var original=baseline.next();
                        check(expected.isEmpty() && original.size()==b && original.equals(trial.next()));
                        expected.addAll(original);picks++;
                    }
                    case "ask" -> {check(expected.remove()==id);asks++;}
                    case "empty" -> check(baseline.next().isEmpty() && trial.next().isEmpty());
                }
            }
        }
        check(expected.isEmpty() && coords.isEmpty() && baseline.next().isEmpty() && trial.next().isEmpty() && asks==adds);
        System.out.printf("%s,%d,%d,%d,%d%n",file,adds,moves,picks,asks);
    }
    static final com.sun.management.ThreadMXBean BEAN=(com.sun.management.ThreadMXBean)ManagementFactory.getThreadMXBean();
    long allocation(int size,int rounds) throws Throwable {
        for(int i=0;i<size;i++)add(0,32,i);
        Object key=position.invokeExact(0L);
        long start=BEAN.getCurrentThreadAllocatedBytes();
        for(int i=0;i<rounds;i++)move.invokeExact(32+(i&1),key,33-(i&1));
        long delta=BEAN.getCurrentThreadAllocatedBytes()-start;
        check(next().size()==size && start>=0);
        return delta;
    }
    public static void main(String[] args) throws Throwable {
        check(Move.enabled);
        byte[] bytes=isolated();
        Replay raw=new Replay(bytes);
        Replay trial=new Replay(new Move().transform(null,"aqd",null,null,bytes));
        raw.edges();trial.edges();
        System.out.println("path,add,move,pick,ask");
        for(String s:args)replay(raw,trial,Path.of(s));
        System.out.printf("transferred %d appended %d%n",Move.moved.sum(),Move.copied.sum());
        for(int n:new int[]{1,8,32}) {
            raw.allocation(n,50000);trial.allocation(n,50000);
            for(int i=0;i<3;i++) {
                long first=(i==1?trial:raw).allocation(n,250000);
                long second=(i==1?raw:trial).allocation(n,250000);
                System.out.printf("items=%d loops=250000 raw_B=%d trial_B=%d%n",n,i==1?second:first,i==1?first:second);
            }
        }
    }
}

package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.lang.reflect.*;
import java.security.ProtectionDomain;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/**
 * The experimental contract is exclusive serialized IOWorker access, only on declared sites.
 * Enter after the existing pending-write lookup. Never retain or hand out a live chunk/tag.
 */
public final class Retain implements ClassFileTransformer {
    static final String SELF="chronon/live/Retain",O="Ljava/lang/Object;";
    static final String mode=System.getProperty("retain291","off");
    static final int limit=Integer.getInteger("retainLimit",2*1024*1024);
    static final IdentityHashMap<Object,Store> stores=new IdentityHashMap<>();
    static final List<Store> retired=new ArrayList<>();
    static int hooks;
    static volatile int tick;
    static volatile Runnable after;
    static volatile boolean fail;
    static final class Entry {
        final int size;
        final Object tag;
        Entry(int size,Object tag){this.size=size;this.tag=tag;}
    }
    static final class Store {
        final LinkedHashMap<Long,Entry> map=new LinkedHashMap<>(128,.75f,true);
        final Field x,z;
        final Method read,write,copy,size;
        final boolean chunk;
        final long[][] bins=new long[14][16];
        int held;
        long serial;
        boolean closed;
        Store(Object owner,Object pos)throws Exception{
            Class<?> storage=owner.getClass(), key=pos.getClass();
            Class<?> tag=Class.forName("ub",false,storage.getClassLoader());
            Object info=storage.getMethod("b").invoke(owner);
            chunk=info.getClass().getMethod("c").invoke(info).equals("chunk");
            x=key.getField("e");z=key.getField("f");
            read=storage.getMethod("a",key);
            write=storage.getDeclaredMethod("a",key,tag);write.setAccessible(true);
            copy=tag.getMethod("i");
            size=tag.getMethod("a");
        }
        long[] bin(){int t=tick;return bins[t<=0?0:Math.min(13,(t+127)/128)];}
        long key(Object p)throws Exception{
            int a=x.getInt(p),b=z.getInt(p);
            // Seven fixed workshop centres, one-column halo. No ticket or access change.
            if(!chunk || a<31 || a>225 || ((a+1)&31)>2 || b< -1 || b>1)return -1;
            return ((long)a<<32)|(b&0xffffffffL);
        }
        void drop(long key){
            Entry e=map.remove(key);
            if(e!=null)held-=e.size;
        }
        void clear(){
            serial++;map.clear();held=0;
        }
        void remember(long id,long key,int size,Object copy,long[] b){
            if(id!=serial || closed){b[10]++;return;}
            if(size<=0 || size>limit){b[11]++;return;}
            while(held>limit-size){drop(map.keySet().iterator().next());b[9]++;}
            map.put(key,new Entry(size,copy));held+=size;
            b[6]++;b[7]+=size;b[8]=Math.max(b[8],held);
        }
        Object get(Object owner,Object p)throws Throwable{
            long key=key(p);
            if(key<0)return read.invoke(owner,p);
            long[] b=bin();
            b[0]++;
            Entry e=map.get(key);
            if(e!=null){
                long t=System.nanoTime();
                Object tag=copy.invoke(e.tag);
                b[1]++;b[2]+=System.nanoTime()-t;b[12]+=e.size;
                if(mode.equals("live"))return tag;
                Object fromDisk=read.invoke(owner,p);
                if(!tag.equals(fromDisk))b[13]++;
                return fromDisk;
            }
            long t=System.nanoTime();
            Object tag=read.invoke(owner,p);
            b[3]+=System.nanoTime()-t;
            return tag;
        }
        void put(Object owner,Object p,Object tag)throws Throwable{
            long key=key(p);
            if(key<0){write.invoke(owner,p,tag);return;}
            long[] b=bin();b[4]++;
            long id=++serial;
            drop(key);
            if(fail){fail=false;throw new IOException("injected write");}
            long start=System.nanoTime();
            write.invoke(owner,p,tag);
            b[14]+=System.nanoTime()-start;
            if(tag==null || mode.equals("off"))return;
            long t=System.nanoTime();
            int weight=(int)size.invoke(tag);
            Object snapshot=weight>0 && weight<=limit?copy.invoke(tag):null;
            var action=after;
            if(action!=null){after=null;action.run();}
            remember(id,key,weight,snapshot,b);
            long cost=System.nanoTime()-t;b[5]+=cost;b[15]=Math.max(b[15],cost);
        }
    }
    static synchronized Store store(Object owner,Object p)throws Exception{
        Store s=stores.get(owner);
        if(s==null)stores.put(owner,s=new Store(owner,p));
        return s;
    }
    public static Object get(Object o,Object p)throws Throwable{
        try{return store(o,p).get(o,p);}catch(InvocationTargetException ex){throw ex.getCause();}
    }
    public static void put(Object o,Object p,Object tag)throws Throwable{
        try{store(o,p).put(o,p,tag);}catch(InvocationTargetException ex){throw ex.getCause();}
    }
    public static synchronized void close(Object owner){
        Store s=stores.remove(owner);
        if(s!=null){s.closed=true;s.clear();retired.add(s);}
    }
    static synchronized void finish(){
        try(var out=new PrintWriter("retain.csv","UTF-8")){
            out.println("mode,hooks,limit,store,closed,held,phase,reads,hits,copy,miss,writes,prepare,retained,weight,peak,evict,late,oversize,returned,mismatch,write_ns,max_prepare");
            int idx=0;
            ArrayList<Store> all=new ArrayList<>(retired);
            all.addAll(stores.values());
            for(Store s:all){
                if(!s.chunk)continue;
                ++idx;
                for(int i=0;i<s.bins.length;i++){
                    out.print(mode+","+hooks+","+limit+","+idx+","+(s.closed?1:0)+","+s.held+","+(i-1));
                    for(long v:s.bins[i])out.print(","+v);
                    out.println();
                }
            }
            if(out.checkError())throw new IOException();
        }catch(IOException e){throw new UncheckedIOException(e);}
    }
    public static void premain(String args,Instrumentation vm){setup(vm);}
    static void setup(Instrumentation vm){
        if(!Set.of("off","shadow","live").contains(mode))throw new IllegalArgumentException(mode);
        vm.addTransformer(new Retain());
        Runtime.getRuntime().addShutdownHook(new Thread(Retain::finish));
    }
    public byte[] transform(ClassLoader cl,String name,Class<?> type,ProtectionDomain pd,byte[] data){
        if(!"dwl".equals(name))return null;
        var r=new ClassReader(data);var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w){
            public MethodVisitor visitMethod(int flags,String n,String d,String sig,String[] ex){
                return new MethodVisitor(ASM8,super.visitMethod(flags,n,d,sig,ex)){
                    public void visitMethodInsn(int op,String owner,String m,String desc,boolean face){
                        if(owner.equals("dwq")){
                            switch(m+desc){
                                case "a(Ldcd;)Lub;" -> {
                                    mv.visitMethodInsn(INVOKESTATIC,SELF,"get","("+O+O+")"+O,false);
                                    mv.visitTypeInsn(CHECKCAST,"ub");hooks++;return;
                                }
                                case "a(Ldcd;Lub;)V" -> {
                                    mv.visitMethodInsn(INVOKESTATIC,SELF,"put","("+O+O+O+")V",false);
                                    hooks++;return;
                                }
                                case "close()V" -> {
                                    mv.visitInsn(DUP);mv.visitMethodInsn(INVOKESTATIC,SELF,"close","("+O+")V",false);
                                    hooks++;
                                }
                            }
                        }
                        super.visitMethodInsn(op,owner,m,desc,face);
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

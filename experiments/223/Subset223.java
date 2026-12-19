package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.*;
import java.util.concurrent.*;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Mojang 1.21.1 only. Omit only the already-completed shared unloaded future.
 * Other futures may change their result without a holder or map assignment. */
public final class Subset223 implements ClassFileTransformer {
    private static final String mode=System.getProperty("subset223","off");
    private static final boolean verify=mode.equals("verify");
    private static final boolean array=mode.equals("array") || verify;
    private static final boolean trace=mode.equals("trace") || verify;
    private static final String self="chronon/live/Subset223",view="L"+self+"$View;";
    private static final String map="it/unimi/dsi/fastutil/longs/Long2ObjectLinkedOpenHashMap";
    private static final String values="Lit/unimi/dsi/fastutil/objects/ObjectCollection;";
    private static final String future="Ljava/util/concurrent/CompletableFuture;";
    private static final String field="chronon$subset223",access="chronon$view223";

    // The pinned public apz.a() is the direct volatile getter used by apz.d().
    public interface Holder { CompletableFuture<?> a(); }
    private static CompletableFuture<?> unloaded;
    private static Object missing;
    private static volatile Object revision=new Object();
    private static volatile Thread owner;
    private static volatile boolean disabled;

    public static void register(CompletableFuture<?> shared,Object result) {
        if(unloaded!=null) disabled=true;
        unloaded=shared;
        missing=result;
    }
    public static void changed() {
        if(owner!=null && owner!=Thread.currentThread()) disabled=true;
        revision=new Object(); // All dimensions invalidate conservatively.
        if(trace) bins[3]++;
    }
    private static boolean normal() {
        if(disabled || unloaded==null || missing==null) return false;
        try {
            return unloaded.getNow(null)==missing;
        } catch(CompletionException | CancellationException e) {
            // Let the original code throw only if it actually encounters this future.
            return false;
        }
    }

    public static View select(Collection<?> source,View old) {
        Thread here=Thread.currentThread();
        if(owner==null) owner=here;
        if(owner!=here) disabled=true;
        Object stamp=revision;
        if(!normal()) {
            if(trace) bins[8]++;
            return new View(source,null);
        }
        if(old!=null && old.source==source && old.stamp==stamp) {
            if(trace) bins[7]++;
            return old;
        }
        return new View(source,stamp);
    }

    public static final class View implements Iterable<Object> {
        final Collection<?> source;
        final Object stamp;
        final Object[] kept;
        final int[] indices;
        final int count;

        View(Collection<?> source,Object stamp) {
            this.source=source;
            this.stamp=stamp;
            if(stamp==null) {
                kept=null;
                indices=null;
                count=0;
                return;
            }
            int n=source.size(),used=0,i=0;
            kept=new Object[n];
            indices=new int[n];
            for(Object item:source) {
                if(((Holder)item).a()!=unloaded) {
                    kept[used]=item;
                    indices[used++]=i;
                }
                i++;
            }
            count=used;
            if(trace) { bins[4]++; bins[5]+=n; bins[6]+=used; }
        }

        @Override public Iterator<Object> iterator() { return new Cursor(); }

        private final class Cursor implements Iterator<Object> {
            private int pos,checked;
            private Iterator<?> full=stamp==null?source.iterator():null;
            private final Iterator<?> reference=verify?source.iterator():null;

            private void resume() {
                int start=pos==0?0:indices[pos-1]+1;
                full=source.iterator();
                for(int i=0;i<start;i++) full.next();
                if(trace) bins[9]++;
            }
            private void omitted(int until) {
                while(checked<until) {
                    if(!reference.hasNext() || ((Holder)reference.next()).a()!=unloaded || !normal()) fail();
                    checked++;
                    bins[10]++;
                    bins[11]++;
                }
            }
            private void fail() { throw new IllegalStateException("SUBSET223 mismatch at "+checked); }

            @Override public boolean hasNext() {
                if(full==null && (revision!=stamp || !normal())) resume();
                boolean more=full==null?pos<count:full.hasNext();
                if(verify && !more) {
                    if(full==null) omitted(source.size());
                    if(reference.hasNext()) fail();
                }
                return more;
            }
            @Override public Object next() {
                if(!hasNext()) throw new NoSuchElementException();
                if(verify && full==null) omitted(indices[pos]);
                Object next=full==null?kept[pos++]:full.next();
                if(verify) {
                    if(!reference.hasNext() || reference.next()!=next) fail();
                    checked++;
                    bins[10]++;
                }
                return next;
            }
        }
    }

    private static final String header="step,visible,queries,ticking,updates,builds,examined,selected,"
            +"reused,raw,resumed,verified,skipped";
    private static final long[] bins=new long[12];
    private static long[][] rows;
    public static void visible(int n) { bins[0]+=n; }
    public static void result(Object item) { bins[1]++; if(item!=null) bins[2]++; }
    static void step(int index) { step(index,768); }
    static void step(int index,int length) {
        if(!trace) return;
        if(verify && (bins[10]!=bins[0] || bins[1]+bins[11]!=bins[0]))
            throw new IllegalStateException("incomplete subset verification");
        if(rows==null) rows=new long[length][bins.length];
        if(index>0) System.arraycopy(bins,0,rows[index-1],0,bins.length);
        Arrays.fill(bins,0);
        if(index!=length) return;
        try(var out=new PrintWriter("subset223.csv","UTF-8")) {
            out.println(header);
            for(int i=0;i<rows.length;i++) {
                out.print(i+1);
                for(long v:rows[i]) out.print(","+v);
                out.println();
            }
            if(out.checkError()) throw new IOException("subset223.csv");
        } catch(IOException ex) { throw new UncheckedIOException(ex); }
        System.out.println("SUBSET223 measured "+length);
    }

    public static void premain(Instrumentation inst) {
        if(trace || array) inst.addTransformer(new Subset223());
        else if(!mode.equals("off")) throw new IllegalArgumentException("subset223="+mode);
    }
    @Override public byte[] transform(ClassLoader loader,String cls,Class<?> prior,ProtectionDomain domain,byte[] bytes) {
        if(!"apz".equals(cls) && !"aqb".equals(cls) && !"aqs".equals(cls)) return null;
        try {
            ClassReader in=new ClassReader(bytes);
            ClassWriter out=new ClassWriter(in,ClassWriter.COMPUTE_MAXS);
            in.accept(new Patch(out,cls),0);
            System.out.println("SUBSET223 "+cls+" "+mode);
            return out.toByteArray();
        } catch(Throwable ex) {
            ex.printStackTrace();
            return new byte[0];
        }
    }
    private static final class Patch extends ClassVisitor {
        final String cls;
        int init,updates,registrations,getters,maps,views,counts,results;
        Patch(ClassWriter out,String cls) { super(ASM8,out); this.cls=cls; }
        @Override public void visit(int version,int flags,String name,String sig,String parent,String[] interfaces) {
            if(array && cls.equals("apz")) {
                interfaces=Arrays.copyOf(interfaces,interfaces.length+1);
                interfaces[interfaces.length-1]=self+"$Holder";
            }
            super.visit(version,flags,name,sig,parent,interfaces);
        }
        private void accessor() {
            super.visitField(ACC_PRIVATE|ACC_SYNTHETIC,field,view,null,null).visitEnd();
            var m=super.visitMethod(ACC_FINAL|ACC_SYNTHETIC,access,"()Ljava/lang/Iterable;",null,null);
            m.visitCode();
            m.visitVarInsn(ALOAD,0);
            m.visitInsn(DUP);
            m.visitFieldInsn(GETFIELD,"aqb","p","L"+map+";");
            m.visitMethodInsn(INVOKEVIRTUAL,map,"values","()"+values,false);
            m.visitVarInsn(ALOAD,0);
            m.visitFieldInsn(GETFIELD,"aqb",field,view);
            m.visitMethodInsn(INVOKESTATIC,self,"select","(Ljava/util/Collection;"+view+")"+view,false);
            m.visitInsn(DUP_X1);
            m.visitFieldInsn(PUTFIELD,"aqb",field,view);
            m.visitInsn(ARETURN);
            m.visitMaxs(0,0);
            m.visitEnd();
        }
        @Override public void visitEnd() {
            if(cls.equals("apz") && (init!=1 || updates!=2 || registrations!=1 || getters!=1))
                throw new IllegalStateException("ChunkHolder hook");
            if(cls.equals("aqb")) {
                if(maps!=2) throw new IllegalStateException("ChunkMap hook");
                if(array) accessor();
            }
            if(cls.equals("aqs") && (counts!=1 || views!=1 || results!=1))
                throw new IllegalStateException("tickChunks hook");
            super.visitEnd();
        }
        @Override public MethodVisitor visitMethod(int flags,String name,String desc,String sig,String[] thrown) {
            var mv=super.visitMethod(flags,name,desc,sig,thrown);
            boolean holder=cls.equals("apz");
            boolean tick=cls.equals("aqs") && name.equals("t") && desc.equals("()V");
            if(holder && name.equals("a") && desc.equals("()"+future) && (flags&ACC_PUBLIC)!=0) getters++;
            if(cls.equals("aqs") && !tick) return mv;
            return new MethodVisitor(ASM8,mv) {
                void call(String k,String d) { super.visitMethodInsn(INVOKESTATIC,self,k,d,false); }
                @Override public void visitFieldInsn(int op,String owner,String key,String type) {
                    super.visitFieldInsn(op,owner,key,type);
                    if(op!=PUTFIELD || !cls.equals(owner)) return;
                    if(holder && key.equals("h") && type.equals(future)) {
                        if(name.equals("<init>")) init++;
                        else {
                            if(!(name+desc).equals("a(Laqb;Ljava/util/concurrent/Executor;)V"))
                                throw new IllegalStateException("unknown future transition");
                            updates++;
                            call("changed","()V");
                        }
                    }
                    if(cls.equals("aqb") && key.equals("p") && type.equals("L"+map+";")) {
                        maps++;
                        if(array) {
                            super.visitVarInsn(ALOAD,0);
                            super.visitInsn(ACONST_NULL);
                            super.visitFieldInsn(PUTFIELD,"aqb",field,view);
                        }
                    }
                }
                @Override public void visitInsn(int op) {
                    if(holder && name.equals("<clinit>") && op==RETURN) {
                        registrations++;
                        if(array) {
                            super.visitFieldInsn(GETSTATIC,"apz","e",future);
                            super.visitFieldInsn(GETSTATIC,"apz","a","Laqc;");
                            call("register","("+future+"Ljava/lang/Object;)V");
                        }
                    }
                    super.visitInsn(op);
                }
                @Override public void visitMethodInsn(int op,String owner,String key,String type,boolean face) {
                    if(tick && (owner+"."+key+type).equals("aqb.k()Ljava/lang/Iterable;")) {
                        views++;
                        if(array) key=access;
                    }
                    super.visitMethodInsn(op,owner,key,type,face);
                    if(tick && (owner+"."+key+type).equals("aqb.i()I")) {
                        counts++;
                        if(trace) { super.visitInsn(DUP); call("visible","(I)V"); }
                    }
                    if(tick && (owner+"."+key+type).equals("apz.d()Ldvi;")) {
                        results++;
                        if(trace) { super.visitInsn(DUP); call("result","(Ljava/lang/Object;)V"); }
                    }
                }
            };
        }
    }
}

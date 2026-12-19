package chronon.live;

import it.unimi.dsi.fastutil.objects.ObjectCollection;
import it.unimi.dsi.fastutil.objects.ObjectIterator;
import java.io.IOException;
import java.io.PrintWriter;
import java.io.UncheckedIOException;
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.security.ProtectionDomain;
import java.util.Arrays;
import java.util.NoSuchElementException;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Isolated Mojang 1.21.1 server. Cache only a published map's iteration order. */
public final class Scan220 implements ClassFileTransformer {
    private static final String mode=System.getProperty("scan220","off");
    private static final boolean verify=mode.equals("verify");
    private static final boolean array=mode.equals("array") || mode.equals("both") || verify;
    private static final boolean trace=mode.equals("trace") || mode.equals("both") || verify;
    private static final String self="chronon/live/Scan220",order="L"+self+"$Order;";
    private static final String visible="it/unimi/dsi/fastutil/longs/Long2ObjectLinkedOpenHashMap";
    private static final String objects="it/unimi/dsi/fastutil/objects/";
    private static final String values="L"+objects+"ObjectCollection;",iterator="L"+objects+"ObjectIterator;";
    private static final String cache="chronon$order220",view="chronon$view220";

    /** One field on the owning ChunkMap. A cursor that is already in flight retains
     * its own original order even if a nested call promotes a different map. */
    public static final class Order implements Iterable<Object> {
        private final ObjectCollection<?> source;
        private final Object[] entries;

        Order(ObjectCollection<?> source) {
            this.source=source;
            entries=source.toArray();
        }

        @Override public ObjectIterator<Object> iterator() {
            return cursor(18);
        }

        private ObjectIterator<Object> cursor(int column) {
            ObjectIterator<?> reference=verify?source.iterator():null;
            return new ObjectIterator<>() {
                int pos;
                @Override public boolean hasNext() {
                    boolean more=pos<entries.length;
                    if(verify && reference.hasNext()!=more) fail();
                    return more;
                }
                @Override public Object next() {
                    if(!hasNext()) throw new NoSuchElementException();
                    if(verify) {
                        if(reference.next()!=entries[pos]) fail();
                        bins[column]++;
                    }
                    return entries[pos++];
                }
                private void fail() {
                    throw new IllegalStateException("SCAN220 order mismatch at "+pos+
                            (column==18?" in tickChunks":" in processUnloads"));
                }
            };
        }
    }

    // The tickChunks caller consumes all entries, including non-ticking holders.
    public static Order ticking(ObjectCollection<?> source,Order previous) {
        if(previous!=null && previous.source==source) return previous;
        Order fresh=new Order(source);
        if(trace) { bins[15]++; bins[16]+=fresh.entries.length; }
        return fresh;
    }

    // Don't pay for a copy when the budget can be false even before the first holder.
    public static ObjectIterator<?> unload(ObjectCollection<?> source,Order previous) {
        if(previous==null || previous.source!=source) return source.iterator();
        if(trace) bins[17]++;
        return previous.cursor(19);
    }

    private static final String header="step,tick_visible,unloads,drop_seen,scheduled,queued,drained,"
            +"visible,budget,denied,checks,accessible,ready,timed,attempted,saved,builds,copied,reused,"
            +"verified_tick,verified_scan";
    private static final long[] bins=new long[20];
    private static long[][] rows;
    private static int checking;

    public static void tickVisible(int n) { bins[0]+=n; }
    public static void drop() { bins[2]++; }
    public static void schedule() { bins[3]++; }
    public static void queue(int n) { bins[4]+=n; }
    public static void drain() { bins[5]++; }
    public static void scan(ObjectCollection<?> source) { bins[1]++; bins[6]+=source.size(); }
    public static void budget(boolean ok) { bins[7]++; if(!ok) bins[8]++; }
    public static void before() { checking++; bins[9]++; }
    public static void check(int i) { if(checking>0) bins[i]++; }
    public static void after(boolean ok) { checking--; if(ok) bins[14]++; }

    static void step(int index) { step(index,768); }
    static void step(int index,int length) {
        if(!trace) return;
        if(checking!=0) throw new IllegalStateException("unfinished saveChunkIfNeeded");
        if(verify && (bins[18]!=bins[0] || bins[17]==bins[1] && bins[19]!=bins[9]))
            throw new IllegalStateException("incomplete scan verification");
        if(rows==null) rows=new long[length][bins.length];
        if(index>0) System.arraycopy(bins,0,rows[index-1],0,bins.length);
        Arrays.fill(bins,0);
        if(index!=length) return;
        try(var out=new PrintWriter("scan220.csv","UTF-8")) {
            out.println(header);
            for(int i=0;i<rows.length;i++) {
                out.print(i+1);
                for(long value:rows[i]) out.print(","+value);
                out.println();
            }
            if(out.checkError()) throw new IOException("scan220.csv");
        } catch(IOException ex) { throw new UncheckedIOException(ex); }
        System.out.println("SCAN220 measured "+length);
    }

    public static void premain(Instrumentation jvm) {
        if(array || trace) jvm.addTransformer(new Scan220());
        else if(!mode.equals("off")) throw new IllegalArgumentException("scan220="+mode);
    }

    @Override public byte[] transform(ClassLoader loader,String owner,Class<?> prior,
                                      ProtectionDomain domain,byte[] bytes) {
        if(!"aqb".equals(owner) && !"aqs".equals(owner)) return null;
        try {
            ClassReader reader=new ClassReader(bytes);
            ClassWriter writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
            reader.accept(new Patch(writer,owner.equals("aqb")),0);
            System.out.println("SCAN220 "+owner+" "+mode);
            return writer.toByteArray();
        } catch(Throwable ex) {
            ex.printStackTrace();
            return new byte[0]; // Transformation exceptions alone do not stop class loading.
        }
    }

    private static final class Patch extends ClassVisitor {
        final boolean map;
        int assignments,views,counts,cursors,budgets,saves;
        int drops,schedules,queues,drains,tests;

        Patch(ClassWriter w,boolean map) { super(ASM8,w); this.map=map; }

        // A separate accessor keeps getChunks(), its public callers and save-all untouched.
        void accessor() {
            super.visitField(ACC_PRIVATE|ACC_SYNTHETIC,cache,order,null,null).visitEnd();
            var m=super.visitMethod(ACC_FINAL|ACC_SYNTHETIC,view,"()Ljava/lang/Iterable;",null,null);
            m.visitCode();
            m.visitVarInsn(ALOAD,0);
            m.visitInsn(DUP);
            m.visitFieldInsn(GETFIELD,"aqb","p","L"+visible+";");
            m.visitMethodInsn(INVOKEVIRTUAL,visible,"values","()"+values,false);
            m.visitVarInsn(ALOAD,0);
            m.visitFieldInsn(GETFIELD,"aqb",cache,order);
            m.visitMethodInsn(INVOKESTATIC,self,"ticking","("+values+order+")"+order,false);
            m.visitInsn(DUP_X1);
            m.visitFieldInsn(PUTFIELD,"aqb",cache,order);
            m.visitInsn(ARETURN);
            m.visitMaxs(0,0);
            m.visitEnd();
        }

        @Override public void visitEnd() {
            if(map) {
                if(assignments!=2 || cursors!=1 || budgets!=3 || saves!=1 || drops!=1 ||
                        schedules!=1 || queues!=1 || drains!=1 || tests!=4)
                    throw new IllegalStateException("unexpected ChunkMap bytecode");
                if(array) accessor();
            } else if(views!=1 || counts!=1) throw new IllegalStateException("unexpected tickChunks");
            super.visitEnd();
        }

        @Override public MethodVisitor visitMethod(int flags,String name,String desc,String sig,String[] thrown) {
            var mv=super.visitMethod(flags,name,desc,sig,thrown);
            boolean tick=!map && name.equals("t") && desc.equals("()V");
            boolean unload=map && name.equals("b") && desc.equals("(Ljava/util/function/BooleanSupplier;)V");
            boolean save=map && name.equals("d") && desc.equals("(Lapz;)Z");
            if(!map && !tick) return mv;
            return new MethodVisitor(ASM8,mv) {
                void call(String key,String signature) {
                    super.visitMethodInsn(INVOKESTATIC,self,key,signature,false);
                }
                void copy(String key,String signature) {
                    super.visitInsn(DUP);
                    call(key,signature);
                }
                @Override public void visitFieldInsn(int op,String cls,String field,String type) {
                    super.visitFieldInsn(op,cls,field,type);
                    if(map && op==PUTFIELD && cls.equals("aqb") && field.equals("p") && type.equals("L"+visible+";")) {
                        if(!name.equals("<init>") && !name.equals("f")) throw new IllegalStateException("publish site");
                        assignments++;
                        if(array) {
                            super.visitVarInsn(ALOAD,0);
                            super.visitInsn(ACONST_NULL);
                            super.visitFieldInsn(PUTFIELD,"aqb",cache,order);
                        }
                    }
                }
                @Override public void visitMethodInsn(int op,String cls,String key,String args,boolean face) {
                    String target=cls+"."+key+args;
                    boolean saveCall=unload && target.equals("aqb.d(Lapz;)Z");
                    if(tick && target.equals("aqb.k()Ljava/lang/Iterable;")) {
                        views++;
                        if(array) key=view;
                    }
                    if(unload && target.equals(objects+"ObjectCollection.iterator()"+iterator)) {
                        cursors++;
                        if(trace) copy("scan","("+values+")V");
                        if(array) {
                            super.visitVarInsn(ALOAD,0);
                            super.visitFieldInsn(GETFIELD,"aqb",cache,order);
                            call("unload","("+values+order+")"+iterator);
                            return;
                        }
                    }
                    if(saveCall) {
                        saves++;
                        if(trace) call("before","()V");
                    }
                    if(save) {
                        int test=switch(target) {
                            case "apz.h()Z" -> 10;
                            case "apz.p()Lduy;" -> 11;
                            case "java/lang/System.currentTimeMillis()J" -> 12;
                            case "aqb.a(Lduy;)Z" -> 13;
                            default -> 0;
                        };
                        if(test!=0) {
                            tests++;
                            if(trace) { super.visitLdcInsn(test); call("check","(I)V"); }
                        }
                    }
                    super.visitMethodInsn(op,cls,key,args,face);
                    if(tick && target.equals("aqb.i()I")) {
                        counts++;
                        if(trace) copy("tickVisible","(I)V");
                    }
                    if(saveCall && trace) copy("after","(Z)V");
                    if(unload) switch(target) {
                        case "it/unimi/dsi/fastutil/longs/LongIterator.nextLong()J" -> {
                            drops++; if(trace) call("drop","()V");
                        }
                        case "aqb.a(JLapz;)V" -> {
                            schedules++; if(trace) call("schedule","()V");
                        }
                        case "java/util/Queue.size()I" -> {
                            queues++; if(trace) copy("queue","(I)V");
                        }
                        case "java/lang/Runnable.run()V" -> {
                            drains++; if(trace) call("drain","()V");
                        }
                        case "java/util/function/BooleanSupplier.getAsBoolean()Z" -> {
                            budgets++; if(trace && budgets==3) copy("budget","(Z)V");
                        }
                    }
                }
            };
        }
    }
}

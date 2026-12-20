package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.nio.ByteBuffer;
import java.security.ProtectionDomain;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Read the actual tickChunks decision stream. Only in the isolated diagnostic JVM. */
public final class Witness implements ClassFileTransformer {
    public interface Player { double dt(); double dz(); boolean R_(); }
    private static final String SELF="chronon/live/Witness";
    private static final int MAX=768*1024;
    private static final ByteBuffer data=ByteBuffer.allocate(MAX*16);
    private static final StringBuilder events=new StringBuilder(1<<20);
    private static Thread main;
    private static long key,revision;
    private static int step,rows,flags,draws,blocks,fluids,tested,phase;
    private static boolean present,asking,record;
    private static final Player[] order=new Player[8];
    private static final double[] x=new double[8],z=new double[8];
    private static final boolean[] spec=new boolean[8];
    private static int size;
    private static Object map;
    private static final IdentityHashMap<Object,Integer> ids=new IdentityHashMap<>();

    static int id(Object o) { return ids.computeIfAbsent(o,k->ids.size()+1); }
    static boolean on() { return record && Thread.currentThread()==main; }

    static void event(String kind,int who,double a,double b,long v) {
        events.append(step).append(',').append(rows).append(',').append(System.nanoTime()).append(',')
              .append(kind).append(',').append(who).append(',').append(a).append(',').append(b).append(',').append(v).append('\n');
    }
    static void flush() {
        if(!present) return;
        if(asking || draws>255 || blocks>255 || fluids>255 || (int)key!=(short)key ||
           (int)(key>>32)!=(short)(key>>32)) throw new IllegalStateException("invalid row");
        data.putShort((short)step).putShort((short)key).putShort((short)(key>>32)).put((byte)flags)
            .put((byte)tested).put((byte)draws).put((byte)blocks).put((byte)fluids).put((byte)phase)
            .putInt(Math.toIntExact(revision));
        rows++;
        present=false;
    }
    static void step(int index,long now) {
        if(main==null) main=Thread.currentThread();
        flush();
        if(index==0) {
            rows=0; data.clear(); events.setLength(0); ids.clear(); revision=0;
            events.append("step,row,clock,kind,id,x,z,value\n");
        }
        record=index<768;
        if(record) {
            step=index+1; phase=0;
            event("start",0,0,0,now);
            return;
        }
        event("stop",0,0,0,now);
        try(var out=new BufferedOutputStream(new FileOutputStream("points226.bin"));
            var log=new BufferedWriter(new FileWriter("events226.csv",java.nio.charset.StandardCharsets.UTF_8))) {
            out.write(data.array(),0,data.position()); log.write(events.toString());
        } catch(IOException e) { throw new UncheckedIOException(e); }
        System.out.println("WITNESS measured "+rows);
    }
    public static void begin() {
        if(!on()) return;
        flush(); map=null; phase++;
        event("filter",phase,0,0,0);
    }
    public static void end() { if(on()) flush(); }
    public static void position(long pos) {
        if(!on()) return;
        flush(); key=pos; present=true;
        flags=draws=blocks=fluids=tested=0;
    }
    public static void count(int k) {
        if(!present || !on()) return;
        switch(k) {
            case 2 -> { flags|=1; asking=true; }
            case 3 -> flags|=8;
            case 4 -> flags|=16;
            case 5 -> flags|=64;
            case 7 -> draws++;
            case 8 -> blocks++;
            case 9 -> fluids++;
        }
    }
    public static void roster(boolean coarse,Object source,Set<?> players) {
        if(!asking || !on()) return;
        if(coarse) flags|=2;
        if(map!=source) {
            if(map!=null) throw new IllegalStateException("nested worlds");
            map=source; size=0; revision++;
            event("roster",phase,players.size(),0,revision);
            for(Object obj:players) {
                var p=(Player)obj;
                order[size]=p; x[size]=p.dt(); z[size]=p.dz(); spec[size]=p.R_();
                event("player",id(p),x[size],z[size],spec[size]?1:0);
                size++;
            }
        }
        if(players.size()!=size) throw new IllegalStateException("in-pass membership");
    }
    public static void predicate(boolean value,Object person) {
        if(!asking || !on()) return;
        int i=tested++;
        var p=(Player)person;
        if(i>=size || order[i]!=p || x[i]!=p.dt() || z[i]!=p.dz() || spec[i]!=p.R_() || (flags&4)!=0)
            throw new IllegalStateException("changed player at "+step+" / "+rows);
        if(value) flags|=4;
    }
    public static void nearby(boolean accepted) {
        if(!on()) return;
        if(!present || !asking || accepted!=((flags&4)!=0)) throw new IllegalStateException("nearby");
        asking=false;
    }
    public static void ticking(boolean value) { if(on() && present && value) flags|=32; }
    public static void moved(Object obj,double a,double b) {
        if(on() && obj instanceof Player p) event("position",id(p),a,b,0);
    }
    public static void source(Object obj,long pos,int sign) {
        if(on()) event("source",id(obj),(int)pos,(int)(pos>>32),sign);
    }
    public static void graph(boolean changed) {
        if(on() && changed) event("graph",0,0,0,0);
    }
    public static void holder(long pos,int kind) {
        if(on()) event(switch(kind) {case 1->"promote"; case 2->"demote"; case 3->"ready"; default->"sendable";},
                       0,(int)pos,(int)(pos>>32),0);
    }
    public static void premain(Instrumentation jvm) { jvm.addTransformer(new Witness()); }

    @Override public byte[] transform(ClassLoader loader,String owner,Class<?> type,ProtectionDomain domain,byte[] bytes) {
        if(owner==null || !Set.of("aqv","bsr","aqb","aqk","aqs","apz").contains(owner)) return null;
        var r=new ClassReader(bytes);
        var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w) {
            public void visit(int version,int flags,String name,String sig,String sup,String[] interfaces) {
                if(owner.equals("aqv")) {
                    interfaces=Arrays.copyOf(interfaces,interfaces.length+1);
                    interfaces[interfaces.length-1]=SELF+"$Player";
                }
                super.visit(version,flags,name,sig,sup,interfaces);
            }
            public MethodVisitor visitMethod(int flags,String name,String desc,String sig,String[] thrown) {
                var base=super.visitMethod(flags,name,desc,sig,thrown);
                String k=owner+"."+name+desc;
                boolean pass=k.equals("aqs.t()V"), ask=k.equals("aqb.b(Ldcd;)Z");
                boolean add=k.equals("aqk.a(Lkf;Laqv;)V"),remove=k.equals("aqk.b(Lkf;Laqv;)V");
                return new MethodVisitor(ASM8,base) {
                    int switches;
                    void call(String name,String d) { super.visitMethodInsn(INVOKESTATIC,SELF,name,d,false); }
                    void pos() { super.visitMethodInsn(INVOKEVIRTUAL,"dcd","a","()J",false); }
                    void mark(int i) { super.visitLdcInsn(i); call("holder","(JI)V"); }
                    void load(int i) { super.visitVarInsn(ALOAD,i); }
                    public void visitCode() {
                        super.visitCode();
                        if(pass) call("begin","()V");
                        if(k.equals("aqb.a(Lapz;Ldvi;)V")) {
                            load(2); super.visitMethodInsn(INVOKEVIRTUAL,"dvi","f","()Ldcd;",false); pos(); mark(3);
                        }
                        if(add||remove) {
                            load(2); load(1); super.visitMethodInsn(INVOKEVIRTUAL,"kf","r","()Ldcd;",false);
                            pos(); super.visitLdcInsn(add?1:-1); call("source","(Ljava/lang/Object;JI)V");
                        }
                        if(k.equals("aqb.a(Ldvi;)V")) {
                            load(1); super.visitMethodInsn(INVOKEVIRTUAL,"dvi","f","()Ldcd;",false); pos(); mark(4);
                        }
                    }
                    public void visitFieldInsn(int op,String c,String n,String d) {
                        super.visitFieldInsn(op,c,n,d);
                        if(op!=PUTFIELD) return;
                        if(k.equals("bsr.o(DDD)V") && n.equals("s") && d.equals("Lexc;")) {
                            load(0); super.visitVarInsn(DLOAD,1); super.visitVarInsn(DLOAD,5);
                            call("moved","(Ljava/lang/Object;DD)V");
                        }
                        if(owner.equals("apz") && !name.equals("<init>") && n.equals("h")
                              && d.equals("Ljava/util/concurrent/CompletableFuture;")) {
                            load(0); super.visitMethodInsn(INVOKEVIRTUAL,"apz","r","()Ldcd;",false);
                            pos(); mark(++switches);
                        }
                    }
                    public void visitMethodInsn(int op,String cls,String n,String d,boolean itf) {
                        super.visitMethodInsn(op,cls,n,d,itf);
                        String m=cls+"."+n+d;
                        if(ask && m.equals("aqb$a.f(J)Z")) {
                            super.visitInsn(DUP); load(0); load(0); super.visitFieldInsn(GETFIELD,"aqb","J","Laqo;");
                            super.visitMethodInsn(INVOKEVIRTUAL,"aqo","a","()Ljava/util/Set;",false);
                            call("roster","(ZLjava/lang/Object;Ljava/util/Set;)V");
                        }
                        if(ask && m.equals("aqb.c(Laqv;Ldcd;)Z")) {
                            super.visitInsn(DUP); load(3); call("predicate","(ZLjava/lang/Object;)V");
                        }
                        if(pass && m.equals("aqb.b(Ldcd;)Z")) { super.visitInsn(DUP); call("nearby","(Z)V"); }
                        if(pass && m.equals("aqu.a(J)Z")) { super.visitInsn(DUP); call("ticking","(Z)V"); }
                    }
                    public void visitInsn(int op) {
                        if(op==RETURN && pass) call("end","()V");
                        if(op==IRETURN && k.equals("aqk.a(Laqb;)Z")) {
                            super.visitInsn(DUP); call("graph","(Z)V");
                        }
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        System.out.println("WITNESS class "+owner);
        return w.toByteArray();
    }
}

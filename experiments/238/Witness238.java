package chronon.probe;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodHandle;
import java.security.ProtectionDomain;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Test instance only. No chunk requests, extra ticket or player-list lookup. */
public final class Witness238 implements ClassFileTransformer {
    private static final String OWNER="chronon/probe/Witness238";
    private static Object manager;
    private static MethodHandle time;
    private static long start;
    public static void premain(String unused,Instrumentation vm) { vm.addTransformer(new Witness238()); }
    public static void begin() { start=System.nanoTime(); }
    public static void end() { System.out.println("LIVE handler="+(System.nanoTime()-start)); }
    private static boolean watched(long key) { return key==0 || key==1 || key==32 || key==33; }
    public static void home(Object dim,Object main,Object level,Object m) throws ReflectiveOperationException {
        if(dim==main) {
            time=MethodHandles.lookup().unreflect(level.getClass().getMethod("Z")).bindTo(level);
            manager=m;
        }
    }
    public static void ticket(Object m,long key,Object t,String op) throws Throwable {
        if(m!=manager || !watched(key)) return;
        String name=t.toString();
        if(name.contains("player")) System.out.println("LIVE playerTicket="+(long)time.invokeExact()+","+key+","+op+","+name);
    }
    public static void event(Object dim,Object main,long tick,long key,String action,String player) {
        if(dim==main && watched(key)) {
            if(!player.equals("-") && !player.equals("ChrononTest") && !player.equals("ChrononTwo"))
                throw new IllegalStateException("isolated QA only");
            System.out.println("LIVE site="+tick+","+key+","+action+","+player);
        }
    }
    @Override public byte[] transform(ClassLoader loader,String name,Class<?> type,ProtectionDomain domain,byte[] bytes) {
        int expected=switch(name==null?"":name) {
            case "aqb","arq","aqs","chronon/live/Insight" -> 1;
            case "aqu","aqk" -> 2;
            default -> 0;
        };
        if(expected==0) return null;
        try {
            var r=new ClassReader(bytes);
            var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
            int[] hits={0};
            r.accept(new ClassVisitor(ASM8,w) {
                public MethodVisitor visitMethod(int access,String id,String desc,String signature,String[] exceptions) {
                    var out=super.visitMethod(access,id,desc,signature,exceptions);
                    String event=switch(name+":"+id+desc) {
                        case "aqb:a(Ldvi;)V" -> "readyToSend";
                        case "arq:a(Laru;Laqu;Ldvi;)V" -> "send";
                        case "aqu:a(Ldvi;I)V" -> "simulate";
                        case "aqu:a(Ldvi;)V" -> "unload";
                        case "aqk:a(JLaqy;)V" -> "add";
                        case "aqk:b(JLaqy;)V" -> "remove";
                        case "chronon/live/Insight:inspect(Ljava/lang/Object;IIZ)I" -> "observe";
                        default -> name.equals("aqs") && id.equals("<init>")?"source":"";
                    };
                    if(event.isEmpty()) return out;
                    hits[0]++;
                    return new MethodVisitor(ASM8,out) {
                        private void world() {
                            super.visitVarInsn(ALOAD,event.equals("send")?1:0);
                            if(event.equals("readyToSend")) super.visitFieldInsn(GETFIELD,"aqb","s","Laqu;");
                            if(event.equals("source")) super.visitFieldInsn(GETFIELD,"aqs","d","Laqu;");
                        }
                        private void report() {
                            world();
                            super.visitMethodInsn(INVOKEVIRTUAL,"dcw","af","()Lakq;",false);
                            super.visitFieldInsn(GETSTATIC,"dcw","h","Lakq;");
                            world();
                            if(event.equals("source")) {
                                super.visitVarInsn(ALOAD,0);
                                super.visitFieldInsn(GETFIELD,"aqs","c","Laqk;");
                                super.visitMethodInsn(INVOKESTATIC,OWNER,"home",
                                    "(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)V",false);
                                return;
                            }
                            super.visitMethodInsn(INVOKEVIRTUAL,"dcw","Z","()J",false);
                            super.visitVarInsn(ALOAD,event.equals("send")?2:1);
                            super.visitMethodInsn(INVOKEVIRTUAL,"dvi","f","()Ldcd;",false);
                            super.visitMethodInsn(INVOKEVIRTUAL,"dcd","a","()J",false);
                            super.visitLdcInsn(event);
                            if(event.equals("send")) {
                                super.visitVarInsn(ALOAD,0);
                                super.visitMethodInsn(INVOKEVIRTUAL,"aru","o","()Laqv;",false);
                                super.visitMethodInsn(INVOKEVIRTUAL,"cmx","cB","()Ljava/lang/String;",false);
                            } else super.visitLdcInsn("-");
                            super.visitMethodInsn(INVOKESTATIC,OWNER,"event",
                                "(Ljava/lang/Object;Ljava/lang/Object;JJLjava/lang/String;Ljava/lang/String;)V",false);
                        }
                        public void visitCode() {
                            super.visitCode();
                            switch(event) {
                                case "observe" -> super.visitMethodInsn(INVOKESTATIC,OWNER,"begin","()V",false);
                                case "simulate","send","readyToSend" -> report();
                                case "add","remove" -> {
                                    // At a return aqk.b has already dropped local 3 in its stack map.
                                    super.visitVarInsn(ALOAD,0);
                                    super.visitVarInsn(LLOAD,1);
                                    super.visitVarInsn(ALOAD,3);
                                    super.visitLdcInsn(event);
                                    super.visitMethodInsn(INVOKESTATIC,OWNER,"ticket",
                                        "(Ljava/lang/Object;JLjava/lang/Object;Ljava/lang/String;)V",false);
                                }
                            }
                        }
                        public void visitInsn(int op) {
                            if(op==IRETURN && event.equals("observe"))
                                super.visitMethodInsn(INVOKESTATIC,OWNER,"end","()V",false);
                            if(op==RETURN && (event.equals("source") || event.equals("unload"))) report();
                            super.visitInsn(op);
                        }
                    };
                }
            },0);
            if(hits[0]!=expected) throw new IllegalStateException("unmatched "+name+" got="+hits[0]);
            return w.toByteArray();
        } catch(Throwable e) {
            e.printStackTrace();
            return new byte[0];
        }
    }
}

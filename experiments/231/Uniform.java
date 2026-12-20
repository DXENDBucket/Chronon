package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** 1.21.1 dedicated server experiment. Retain the original lock, palette builder and output codec. */
public final class Uniform implements ClassFileTransformer {
    private static final String SELF="chronon/live/Uniform";
    private static final String PACK="(Ljr;Ldvq$d;)Ldvr$a;";
    private static final String mode=System.getProperty("uniform231","off");
    private static final boolean verify=mode.equals("verify"),live=mode.equals("live");
    private static volatile boolean installed,failed;
    private static Thread main;
    private static int blocks,biomes,mixed,checks;
    private static final StringBuilder table=new StringBuilder();
    public static int cursor;

    public static void premain(Instrumentation jvm) {
        if(!verify && !live && !mode.equals("off")) throw new IllegalArgumentException(mode);
        if(verify || live) jvm.addTransformer(new Uniform());
        if(verify) System.out.println("PACK array "+jvm.getObjectSize(new int[4096])+" "+jvm.getObjectSize(new int[64]));
    }
    public static void step(int i) {
        if(failed || (verify||live) && !installed) throw new IllegalStateException("pack unavailable");
        if(main==null) main=Thread.currentThread();
        if(verify) {
            if(i==0) table.setLength(0);
            else {
                if(checks!=blocks+biomes) throw new IllegalStateException("pack count");
                table.append(i).append(',').append(blocks).append(',').append(biomes).append(',')
                    .append(mixed).append(',').append(checks).append('\n');
            }
            checks=blocks=biomes=mixed=0;
            if(i==768) try(var writer=new PrintWriter("uniform231.csv","UTF-8")) {
                writer.println("step,blocks,biomes,mixed,checks");
                writer.print(table);
                if(writer.checkError()) throw new IOException();
            } catch(IOException e) { throw new UncheckedIOException(e); }
        } else if(i>0 && i<768 && i%128==0) System.out.println("MOVE gate "+i);
        if(i==768) System.out.println("PACK measured "+mode);
    }

    public static boolean uniform(Object storage,Class<?> zero,Object strategy,Object blocksId,Object biomesId,int n) {
        boolean accepted=storage.getClass()==zero && ((n==4096 && strategy==blocksId) || (n==64 && strategy==biomesId));
        if(verify && !accepted && Thread.currentThread()==main) mixed++;
        return accepted;
    }
    public static void equal(Object candidate,Object reference,int n) {
        // A single-entry palette and no stream. Record equality also rejects two present, distinct streams.
        if(!candidate.equals(reference)) {
            failed=true;
            throw new IllegalStateException("different packed data");
        }
        if(Thread.currentThread()==main) {
            if(n==4096) blocks++; else biomes++;
            checks++;
        }
    }

    @Override public byte[] transform(ClassLoader loader,String cls,Class<?> type,ProtectionDomain domain,byte[] bytes) {
        if(!"dvq".equals(cls)) return null;
        try {
            ClassReader reader=new ClassReader(bytes);
            ClassWriter writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
            // Verification calls the reference after release. No duplicated world reads or writes.
            if(verify) reader.accept(new ClassVisitor(ASM8) {
                public MethodVisitor visitMethod(int flags,String name,String desc,String sig,String[] exceptions) {
                    return name.equals("a") && desc.equals(PACK)?
                        writer.visitMethod(ACC_PRIVATE,"chronon$reference",desc,sig,exceptions):null;
                }
            },0);
            int[] count=new int[4];
            reader.accept(new ClassVisitor(ASM8,writer) {
                public MethodVisitor visitMethod(int flags,String name,String desc,String sig,String[] exceptions) {
                    MethodVisitor out=super.visitMethod(flags,name,desc,sig,exceptions);
                    if(!name.equals("a") || !desc.equals(PACK)) return out;
                    return new MethodVisitor(ASM8,out) {
                        final Label slow=new Label(),done=new Label();
                        final Object[] locals={"dvq","jr","dvq$d","dvg",INTEGER,"[I"};
                        // Vanilla marks the arguments and buffer dead at both joins.
                        // The diagnostic comparison after unlock still needs them.
                        public void visitFrame(int type,int n,Object[] values,int s,Object[] stack) {
                            if(verify && s==0 && type==F_FULL && (n==4 || n==8)) {
                                var extended=java.util.Arrays.copyOf(values,Math.max(n,6));
                                System.arraycopy(locals,0,extended,0,6);
                                super.visitFrame(type,extended.length,extended,s,stack);
                            } else super.visitFrame(type,n,values,s,stack);
                        }
                        void storage() {
                            mv.visitVarInsn(ALOAD,0);
                            mv.visitFieldInsn(GETFIELD,"dvq","d","Ldvq$c;");
                            mv.visitFieldInsn(GETFIELD,"dvq$c","b","Laxc;");
                        }
                        public void visitVarInsn(int op,int slot) {
                            super.visitVarInsn(op,slot);
                            if(op!=ISTORE || slot!=4) return;
                            count[0]++;
                            storage();
                            mv.visitLdcInsn(Type.getObjectType("azu"));
                            mv.visitVarInsn(ALOAD,2);
                            for(String k:new String[]{"d","e"}) mv.visitFieldInsn(GETSTATIC,"dvq$d",k,"Ldvq$d;");
                            mv.visitVarInsn(ILOAD,4);
                            mv.visitMethodInsn(INVOKESTATIC,SELF,"uniform",
                                "(Ljava/lang/Object;Ljava/lang/Class;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;I)Z",false);
                            mv.visitJumpInsn(IFEQ,slow);
                            storage();
                            mv.visitMethodInsn(INVOKEINTERFACE,"axc","b","()I",true);
                            mv.visitVarInsn(ILOAD,4);
                            mv.visitJumpInsn(IF_ICMPNE,slow);
                            // All indices are 0. Vanilla remaps only the first index of each run.
                            mv.visitVarInsn(ALOAD,0);
                            mv.visitVarInsn(ALOAD,3);
                            mv.visitInsn(ICONST_0);
                            mv.visitMethodInsn(INVOKEVIRTUAL,"dvq","a","(Ldvg;I)I",false);
                            mv.visitInsn(POP);
                            mv.visitInsn(ACONST_NULL);
                            mv.visitVarInsn(ASTORE,5);
                            mv.visitJumpInsn(GOTO,done);
                            mv.visitLabel(slow);
                            mv.visitFrame(F_FULL,5,locals,0,null);
                        }
                        public void visitIntInsn(int op,int arg) {
                            if(op==NEWARRAY && arg==T_INT) count[1]++;
                            super.visitIntInsn(op,arg);
                        }
                        public void visitMethodInsn(int op,String owner,String name,String d,boolean itf) {
                            super.visitMethodInsn(op,owner,name,d,itf);
                            if(op==INVOKESTATIC && owner.equals("dvq") && name.equals("a")
                                     && d.equals("([ILjava/util/function/IntUnaryOperator;)V")) {
                                count[2]++;
                                mv.visitLabel(done);
                                mv.visitFrame(F_FULL,6,locals,0,null);
                            }
                        }
                        public void visitInsn(int op) {
                            if(op==ARETURN) {
                                count[3]++;
                                if(verify) {
                                    Label pass=new Label();
                                    mv.visitVarInsn(ALOAD,5);
                                    mv.visitJumpInsn(IFNONNULL,pass);
                                    mv.visitInsn(DUP);
                                    for(int index=0;index<3;index++) mv.visitVarInsn(ALOAD,index);
                                    mv.visitMethodInsn(INVOKESPECIAL,"dvq","chronon$reference",PACK,false);
                                    mv.visitVarInsn(ILOAD,4);
                                    mv.visitMethodInsn(INVOKESTATIC,SELF,"equal","(Ljava/lang/Object;Ljava/lang/Object;I)V",false);
                                    mv.visitLabel(pass);
                                    mv.visitFrame(F_FULL,6,locals,1,new Object[]{"dvr$a"});
                                }
                            }
                            super.visitInsn(op);
                        }
                    };
                }
            },0);
            for(int n:count) if(n!=1) throw new IllegalStateException("pack sites");
            byte[] updated=writer.toByteArray();
            installed=true;
            System.out.println("PACK installed "+mode);
            return updated;
        } catch(Throwable error) {
            failed=true;
            error.printStackTrace();
            return new byte[0];
        }
    }
}

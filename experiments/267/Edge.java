package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.nio.file.*;
import java.util.*;
import java.util.zip.GZIPOutputStream;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

public final class Edge implements ClassFileTransformer {
    public static void premain(String arg,Instrumentation vm) {
        Seam.premain(arg,vm);
        vm.addTransformer(new Edge());
    }
    public static void record(Object chunk,int x,int z) throws ReflectiveOperationException,IOException {
        if(x<510 || x>512 || z<0 || z>2 || x==511 && z==1)return;
        var sections=(Object[])Class.forName("duy").getMethod("d").invoke(chunk);
        if(sections.length!=24)throw new IllegalStateException("height");
        var section=Class.forName("dvj");
        var block=section.getMethod("a",int.class,int.class,int.class);
        var biome=section.getMethod("c",int.class,int.class,int.class);
        var id=Class.forName("dfy").getMethod("i",Class.forName("dtc"));
        var unwrap=Class.forName("jm").getMethod("e");
        var location=Class.forName("akq").getMethod("a");
        var states=new IdentityHashMap<Object,Integer>();
        var file=Path.of("edge-"+x+"-"+z+".gz");
        try(var out=new DataOutputStream(new GZIPOutputStream(Files.newOutputStream(file,StandardOpenOption.CREATE_NEW)))) {
            out.writeInt(x);out.writeInt(z);
            for(var layer:sections) {
                for(int i=0;i<4096;i++) {
                    Object v=block.invoke(layer,i&15,i>>8,(i>>4)&15);
                    Integer n=states.get(v);
                    if(n==null){n=(Integer)id.invoke(null,v);states.put(v,n);}
                    out.writeInt(n);
                }
                for(int i=0;i<64;i++) {
                    Object h=biome.invoke(layer,i&3,i>>4,(i>>2)&3);
                    Object key=((Optional<?>)unwrap.invoke(h)).orElseThrow();
                    out.writeUTF(location.invoke(key).toString());
                }
            }
        }
    }
    public byte[] transform(ClassLoader loader,String name,Class<?> cls,ProtectionDomain domain,byte[] data) {
        if(!"dvi".equals(name))return null;
        var r=new ClassReader(data);
        var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w) {
            public MethodVisitor visitMethod(int flags,String n,String d,String sign,String[] ex) {
                var mv=super.visitMethod(flags,n,d,sign,ex);
                if(!(n+d).equals("<init>(Laqu;Ldvs;Ldvi$c;)V"))return mv;
                return new MethodVisitor(ASM8,mv) {
                    public void visitInsn(int op) {
                        if(op==RETURN) {
                            mv.visitVarInsn(ALOAD,0);
                            for(String axis:new String[]{"e","f"}) {
                                mv.visitVarInsn(ALOAD,0);
                                mv.visitMethodInsn(INVOKEVIRTUAL,"dvi","f","()Ldcd;",false);
                                mv.visitFieldInsn(GETFIELD,"dcd",axis,"I");
                            }
                            mv.visitMethodInsn(INVOKESTATIC,"chronon/live/Edge","record","(Ljava/lang/Object;II)V",false);
                        }
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

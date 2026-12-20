package chronon.live;

import java.lang.instrument.ClassFileTransformer;
import java.security.ProtectionDomain;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

public final class Use implements ClassFileTransformer {
    public static void equip(Object server) throws ReflectiveOperationException {
        Class<?> type=Class.forName("net.minecraft.server.MinecraftServer");
        Object manager=type.getMethod("aH").invoke(server),source=type.getMethod("aI").invoke(server);
        Class.forName("eu").getMethod("a",Class.forName("et"),String.class)
            .invoke(manager,source,"item replace entity ChrononTwo weapon.mainhand with minecraft:stone_bricks 7");
        Visit.event("equipped",0,7,0,0);
    }
    record Request(Object hit,Object player,Object stack) {}
    static final ThreadLocal<java.util.ArrayDeque<Request>> active=ThreadLocal.withInitial(java.util.ArrayDeque::new);
    public static void begin(Object hit,Object player,Object stack) {
        active.get().push(new Request(hit,player,stack));
    }
    public static void report(Enum<?> result) throws ReflectiveOperationException {
        var input=active.get().pop();
        Object hit=input.hit(),player=input.player();
        int count=(int)input.stack().getClass().getMethod("H").invoke(input.stack());
        Object pos=hit.getClass().getMethod("a").invoke(hit);
        int x=(int)pos.getClass().getMethod("u").invoke(pos);
        int y=(int)pos.getClass().getMethod("v").invoke(pos);
        int z=(int)pos.getClass().getMethod("w").invoke(pos);
        if(x%16!=11 || y!=-61 || z!=3)throw new IllegalStateException("wrong face");
        double px=(double)player.getClass().getMethod("dt").invoke(player);
        Visit.event("placed",x>>4,(long)(px*2),count,result.ordinal());
    }
    public byte[] transform(ClassLoader cl,String name,Class<?> c,ProtectionDomain domain,byte[] data){
        if(!"aqw".equals(name))return null;
        var r=new ClassReader(data);
        var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w) {
            public MethodVisitor visitMethod(int flags,String n,String d,String sign,String[] ex) {
                var mv=super.visitMethod(flags,n,d,sign,ex);
                if(!(n+d).equals("a(Laqv;Ldcw;Lcuq;Lbqq;Lewy;)Lbqr;"))return mv;
                return new MethodVisitor(ASM8,mv) {
                    public void visitCode(){
                        super.visitCode();
                        mv.visitVarInsn(ALOAD,5);mv.visitVarInsn(ALOAD,1);mv.visitVarInsn(ALOAD,3);
                        mv.visitMethodInsn(INVOKESTATIC,"chronon/live/Use","begin",
                            "(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)V",false);
                    }
                    public void visitInsn(int op) {
                        if(op==ARETURN) {
                            mv.visitInsn(DUP);
                            mv.visitMethodInsn(INVOKESTATIC,"chronon/live/Use","report","(Ljava/lang/Enum;)V",false);
                        }
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

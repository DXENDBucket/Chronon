package chronon.live;

import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Only the server thread owns a sender. Inspect the actual set mutations, not requests. */
public final class Dispatch implements ClassFileTransformer {
    static final String SELF="chronon/live/Dispatch";
    static final boolean live=Boolean.getBoolean("dispatch295");
    static final IdentityHashMap<Object,State> clients=new IdentityHashMap<>();
    static final class State {
        Object sender,player;
        int id,unacked,limit,normal=-1;
        float credit;
        boolean dirty,spent,inPass,eligible;
        State(Object s){sender=s;id=Door.id(s);}
    }
    static State extra;
    static State state(Object s) {return clients.computeIfAbsent(s,State::new);}
    static void emit(String key,State v,int x,int z,long data) {
        Visit.event(key,x,z,v.id,data);
    }
    public static boolean mutation(long key,boolean changed,Object s,int k) {
        if(Visit.tick<=0)return changed;
        State v=state(s);
        int x=(int)key,z=(int)(key>>32);
        emit(k==1?"offer":k==2?"forget":"take",v,x,z,changed?1:0);
        if(changed && k==1 && z==0 && x>=32 && x<=224 && x%32==0)v.dirty=true;
        return changed;
    }
    public static void pass(Object s,Object player,int x,int z,int k,int unacked,int cap,float quota,float rate,int size) {
        if(Visit.tick<=0)return;
        State v=state(s);
        if(k==0){
            if(v.inPass)throw new IllegalStateException("reentry");
            v.inPass=true;
            if(extra==null){
                v.normal=Visit.tick;
                v.eligible=unacked<cap;
                v.spent=false;
            }
        } else if(k==1) {
            if(!v.inPass)throw new IllegalStateException("exit");
            v.inPass=false;
            if(unacked>v.unacked)v.spent=true;
        }
        if(player!=null)v.player=player;
        v.unacked=unacked;v.limit=cap;v.credit=quota;
        emit(k==2?"feedback":k==1?"finish":extra==null?"regular":"extra",v,x,z,
              ((long)size<<32)|((long)unacked<<16)|cap);
        Visit.event("tokens",v.id,Float.floatToRawIntBits(quota),Float.floatToRawIntBits(rate),k);
    }
    // Preserve the exact original balance on a continuation. Do not refill a second time.
    public static float refill(float proposed,Object sender,float actual) {
        if(extra==null)return proposed;
        if(sender!=extra.sender || actual!=extra.credit)throw new IllegalStateException("balance");
        return actual;
    }
    public static void track(Object sender,int x,int z,int done) {
        if(Visit.tick>0)emit(done==0?"tracking":"tracked",state(sender),x,z,0);
    }
    public static void boundary(int phase) throws ReflectiveOperationException {
        if(Visit.tick<=0 || clients.isEmpty())return;
        for(State v:clients.values()){
            if(!v.dirty)continue;
            v.dirty=false;
            if(v.player==null || v.normal<0 || v.inPass || extra!=null)continue;
            Object p=v.player,s=v.sender;
            Object loc=p.getClass().getMethod("dq").invoke(p);
            int x=loc.getClass().getField("e").getInt(loc),z=loc.getClass().getField("f").getInt(loc);
            if(x<32 || x>224 || x%32!=0 || z!=0)continue;
            Object view=p.getClass().getMethod("X").invoke(p);
            if(!(boolean)Class.forName("aqg").getMethod("a",int.class,int.class).invoke(view,x,z) ||
               !(boolean)s.getClass().getMethod("a",long.class).invoke(s,(long)x))continue;
            int why= v.unacked>=v.limit?1:v.credit<1?2:!v.eligible?3:v.spent?4:0;
            emit("chance",v,x,z,(long)phase*100+why);
            if(!live || why!=0 || Visit.tick>768)continue;
            if(Thread.currentThread()!=PlayerWait.main || clients.size()!=2)throw new IllegalStateException("owner");
            extra=v;
            try {s.getClass().getMethod("a",Class.forName("aqv")).invoke(s,p);}
            finally {extra=null;}
        }
    }
    public byte[] transform(ClassLoader cl,String name,Class<?> c,ProtectionDomain pd,byte[] data) {
        if(!name.equals("arq") && !name.equals("aqb"))return null;
        var r=new ClassReader(data);
        var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w) {
            public MethodVisitor visitMethod(int flags,String n,String d,String sign,String[] ex) {
                var mv=super.visitMethod(flags,n,d,sign,ex);
                int k=switch(name+"."+n+d){
                    case "arq.a(Ldvi;)V" -> 1;
                    case "arq.a(Laqv;Ldcd;)V" -> 2;
                    case "arq.a(Laqb;Ldcd;)Ljava/util/List;" -> 3;
                    case "arq.a(Laqv;)V" -> 4;
                    case "arq.a(F)V" -> 5;
                    case "aqb.a(Laqv;Laqg;)V" -> 6;
                    case "aqb.a(Ldvi;)V" -> 7;
                    default -> 0;
                };
                if(k==0)return mv;
                return new MethodVisitor(ASM8,mv){
                    void call(String func,String desc){mv.visitMethodInsn(INVOKESTATIC,SELF,func,desc,false);}
                    void field(String key,String type){
                        mv.visitVarInsn(ALOAD,0);mv.visitFieldInsn(GETFIELD,"arq",key,type);
                    }
                    void location(){
                        mv.visitVarInsn(ALOAD,1);mv.visitMethodInsn(INVOKEVIRTUAL,"aqv","dq","()Ldcd;",false);
                        mv.visitInsn(DUP);mv.visitFieldInsn(GETFIELD,"dcd","e","I");mv.visitInsn(SWAP);
                        mv.visitFieldInsn(GETFIELD,"dcd","f","I");
                    }
                    void inspect(int phase){
                        mv.visitVarInsn(ALOAD,0);
                        if(phase!=0){mv.visitInsn(ACONST_NULL);mv.visitInsn(ICONST_0);mv.visitInsn(ICONST_0);}
                        else {mv.visitVarInsn(ALOAD,1);location();}
                        mv.visitLdcInsn(phase);field("j","I");field("k","I");field("i","F");field("h","F");
                        field("f","Lit/unimi/dsi/fastutil/longs/LongSet;");
                        mv.visitMethodInsn(INVOKEINTERFACE,"it/unimi/dsi/fastutil/longs/LongSet","size","()I",true);
                        call("pass","(Ljava/lang/Object;Ljava/lang/Object;IIIIIFFI)V");
                    }
                    void tracking(int phase){
                        mv.visitVarInsn(ALOAD,1);mv.visitFieldInsn(GETFIELD,"aqv","c","Laru;");
                        mv.visitFieldInsn(GETFIELD,"aru","g","Larq;");location();
                        mv.visitLdcInsn(phase);call("track","(Ljava/lang/Object;III)V");
                    }
                    public void visitCode(){
                        super.visitCode();
                        if(k==4)inspect(0);
                        if(k==6)tracking(0);
                    }
                    public void visitInsn(int op){
                        if(op==RETURN){
                            if(k==4 || k==5)inspect(k==4?1:2);
                            if(k==6)tracking(1);
                            if(k>=6){mv.visitLdcInsn(k);call("boundary","(I)V");}
                        }
                        super.visitInsn(op);
                    }
                    public void visitMethodInsn(int op,String o,String m,String sig,boolean itf){
                        boolean edit=k<=3 && o.equals("it/unimi/dsi/fastutil/longs/LongSet") &&
                          sig.equals("(J)Z") && m.equals(k==1?"add":"remove");
                        if(edit)mv.visitInsn(DUP2_X1);
                        super.visitMethodInsn(op,o,m,sig,itf);
                        if(edit){
                            mv.visitVarInsn(ALOAD,0);mv.visitLdcInsn(k);
                            call("mutation","(JZLjava/lang/Object;I)Z");
                        }
                        if(k==4 && (o+"."+m+sig).equals("java/lang/Math.min(FF)F")){
                            mv.visitVarInsn(ALOAD,0);field("i","F");call("refill","(FLjava/lang/Object;F)F");
                        }
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

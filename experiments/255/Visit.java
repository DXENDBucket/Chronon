package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.lang.management.ManagementFactory;
import java.lang.reflect.*;
import java.security.ProtectionDomain;
import java.time.Instant;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Entry/exit events at real positions. The probes never call getChunk or attach a future. */
public final class Visit implements ClassFileTransformer {
    static final String SELF="chronon/live/Visit";
    static final String mode=System.getProperty("visit255");
    static final StringBuilder rows=new StringBuilder(1<<20);
    static final long zero=System.nanoTime();
    static volatile int tick;
    static int sites,lastPlayer,lastFluid,lastFull;
    static long syncAt;
    static int x,requestLevel;
    static Object cache,manager,ticket,full;
    static Method lookup,raw,legal,level,status,index,add,remove;
    static Constructor<?> coord;
    static final Set<Integer> held=new HashSet<>();
    static final long[] lastSim=new long[8];
    static void premain(Instrumentation vm){ vm.addTransformer(new Visit()); }
    static synchronized void event(String key,int cx,long a,long b,long c) {
        if(tick<=0)return;
        long t=System.nanoTime();
        Instant date=Instant.now();
        long wall=date.getEpochSecond()*1_000_000_000L+date.getNano();
        rows.append(tick).append(',').append(t-zero).append(',').append(wall).append(',').append(key)
            .append(',').append(cx).append(',').append(a).append(',').append(b).append(',').append(c).append('\n');
    }
    static void align() {
        var rt=ManagementFactory.getRuntimeMXBean();
        long a=System.nanoTime();
        long ms=rt.getUptime();
        event("clock",0,a-zero,ms,System.nanoTime()-zero);
    }
    static void init(Object server) throws ReflectiveOperationException {
        Object world=server.getClass().getMethod("I").invoke(server);
        cache=world.getClass().getMethod("l").invoke(world);
        var cc=Class.forName("aqs");
        var f=cc.getDeclaredField("c"); f.setAccessible(true);manager=f.get(cache);
        lookup=cc.getDeclaredMethod("b",long.class);lookup.setAccessible(true);
        var type=Class.forName("aqz");
        var k=Class.forName("dcd");
        coord=k.getConstructor(int.class,int.class);
        ticket=type.getMethod("a",String.class,Comparator.class).invoke(null,"visit255",Comparator.<Integer>naturalOrder());
        var dm=Class.forName("aqk");
        add=dm.getMethod("a",type,k,int.class,Object.class);
        remove=dm.getMethod("b",type,k,int.class,Object.class);
        var holder=Class.forName("aqn");
        var stage=Class.forName("dvz");
        full=stage.getField("n").get(null);
        level=holder.getMethod("j");raw=holder.getMethod("a",stage);legal=holder.getMethod("b",stage);
        status=holder.getMethod("u");index=stage.getMethod("b");
        if((int)index.invoke(full)!=11)throw new IllegalStateException("FULL");
    }
    static void state(int cx) throws ReflectiveOperationException {
        Object h=lookup.invoke(cache,(long)cx);
        Object s=h==null?null:status.invoke(h);
        int flags=h==null?0:1+(raw.invoke(h,full)!=null?2:0)+(legal.invoke(h,full)!=null?4:0);
        event("state",cx,flags,h==null?-1:(int)level.invoke(h),s==null?-1:(int)index.invoke(s));
    }
    static void lease(int cx,boolean give) throws ReflectiveOperationException {
        if(!(give?held.add(cx):held.remove(cx)))throw new IllegalStateException("ticket");
        (give?add:remove).invoke(manager,ticket,coord.newInstance(cx,0),33,cx);
        event(give?"grant":"drop",cx,33,held.size(),0);
    }
    static void control(Object server,int i) throws ReflectiveOperationException {
        if(i<1 || i>=768)return;
        if(cache==null)init(server);
        if(i==8 && mode.equals("H"))for(int c=32;c<=224;c+=32)lease(c,true);
        if(i==244 && mode.equals("H"))for(int c=32;c<=224;c+=32)lease(c,false);
        if(i==760 && !held.isEmpty())throw new IllegalStateException("leak");
    }
    static void step(int i) {
        tick=i==0?0:i+1;
        if(i==1 || i>0 && i%32==0)align();
        if(i==1)event("mode",0,mode.charAt(0),0,0);
    }
    static void tail(int n) {
        tick=769+n;
        if(n==768) {
            align();
            synchronized(Visit.class) {
                event("end",0,sites,held.size(),0);
                tick=0;
                try(var out=new PrintWriter("visit.csv","UTF-8")) {
                    out.println("step,ns,epoch,event,x,a,b,c");out.print(rows);
                    if(out.checkError())throw new IOException();
                } catch(IOException e){throw new UncheckedIOException(e);}
            }
        }
    }
    static void atPlayer(double px,double pz) {
        if(tick<2 || tick>768 || px==12.5)return;
        x=(int)Math.floor(px/16);
        if(pz!=3.5 || px!=x*16+10.5 || (x&31)!=0)throw new IllegalStateException("position");
        lastPlayer=tick;
        event("player",x,(long)(px*2),(long)(pz*2),0);
    }
    static void push(int cx,int cz,int s,boolean want) {
        if(tick==lastPlayer && tick>0 && lastFull!=tick && cx==x && cz==0 && s==11 && want) {
            lastFull=tick;
            requestLevel=PlayerWait.depth+1;
            event("get",x,requestLevel,0,0);
            syncAt=System.nanoTime();
        }
    }
    static void pop() {
        if(tick==lastFull && tick>0 && requestLevel==PlayerWait.depth) {
            requestLevel=0;
            event("got",x,System.nanoTime()-syncAt,0,0);
        }
    }
    public static void fluid() {
        if(PlayerWait.inside && Thread.currentThread()==PlayerWait.main && lastPlayer==tick && lastFluid!=tick) {
            lastFluid=tick;
            event("fluid",x,0,0,0);
        }
    }
    public static void mark(int cx,int cz,int kind,int phase) {
        if(cz!=0 || cx<0 || cx>224 || (cx&31)!=0 || tick==0)return;
        if(kind==2) {
            if(lastSim[cx>>5]==tick)return;
            lastSim[cx>>5]=tick;
        }
        event(kind==0?"publish":kind==1?"send":kind==2?"simulate":kind==3?"unload":"start",
              cx,phase,Thread.currentThread()==PlayerWait.main?1:0,0);
    }
    public byte[] transform(ClassLoader cl,String name,Class<?> c,ProtectionDomain pd,byte[] data) {
        if(!Set.of("aqn","arq","aqu","dcw").contains(name))return null;
        var r=new ClassReader(data);
        var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w) {
            public MethodVisitor visitMethod(int flags,String n,String d,String sign,String[] ex) {
                var mv=super.visitMethod(flags,n,d,sign,ex);
                int kind=switch(name+"."+n+d) {
                    case "aqn.a(Ldvz;Lduy;)V" -> 0;
                    case "arq.a(Laru;Laqu;Ldvi;)V" -> 1;
                    case "aqu.a(Ldvi;I)V" -> 2;
                    case "aqu.a(Ldvi;)V" -> 3;
                    case "aqn.a(Ldwc;Laqm;Lazi;)Ljava/util/concurrent/CompletableFuture;" -> 4;
                    case "dcw.b_(Ljd;)Lepe;" -> 5;
                    default -> -1;
                };
                if(kind<0)return mv;
                sites++;
                return new MethodVisitor(ASM8,mv) {
                    public void visitCode() {
                        super.visitCode();
                        if(kind==5)return;
                        boolean holder=kind==0 || kind==4;
                        mv.visitVarInsn(ALOAD,holder?0:kind==1?2:1);
                        mv.visitMethodInsn(INVOKEVIRTUAL,holder?"aqn":"dvi",holder?"r":"f","()Ldcd;",false);
                        mv.visitInsn(DUP);
                        mv.visitFieldInsn(GETFIELD,"dcd","e","I");mv.visitInsn(SWAP);
                        mv.visitFieldInsn(GETFIELD,"dcd","f","I");mv.visitLdcInsn(kind);
                        if(holder) {
                            mv.visitVarInsn(ALOAD,1);
                            if(kind==4)mv.visitMethodInsn(INVOKEVIRTUAL,"dwc","a","()Ldvz;",false);
                            mv.visitMethodInsn(INVOKEVIRTUAL,"dvz","b","()I",false);
                        } else mv.visitInsn(ICONST_0);
                        mv.visitMethodInsn(INVOKESTATIC,SELF,"mark","(IIII)V",false);
                    }
                    public void visitInsn(int op) {
                        if(kind==5 && op==ARETURN)mv.visitMethodInsn(INVOKESTATIC,SELF,"fluid","()V",false);
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

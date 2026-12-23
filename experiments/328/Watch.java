package chronon.live;

import java.io.*;
import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Passive queue observations. Never issue our own peek, time check or completion. */
public final class Watch implements ClassFileTransformer {
    static final String SELF="chronon/live/Watch", MC="net/minecraft/server/MinecraftServer", O=Bridge.O;
    static final class Group {
        int id,ch,step,n;
        long picked,listen,all;
    }
    static final class Item {
        Group group;
        long mainBefore,mainAfter;
        int runStep,pos,stamp,observed,depth,allow=-1,fast;
        long send,offer,added,head,gate,take,run,previous,previousEmpty,scans,main,lastMain,lastUpdate;
        long passed,denied,switched,normal,extra,lastNormal,lastExtra,gateClock;
        int selection,lastSelection,denyChoice;
        long denyRead,denyNormal,denyExtra;
    }
    static final class QueueState {
        Group group;
        long previous,empty,checks,update;
    }
    static final QueueState[] lanes={new QueueState(),new QueueState(),new QueueState()};
    static final List<Item> records=new ArrayList<>();
    static final IdentityHashMap<Object,Item> active=new IdentityHashMap<>();
    static int serial,sites;
    static long main,lastMain,passed,denied,switched,normal,extra,lastNormal,lastExtra,gateClock,clock;
    static int selection,lastSelection,denyChoice;
    static long denyRead,denyNormal,denyExtra;
    static boolean reading;
    static final ThreadLocal<Item> sending=new ThreadLocal<>();
    static void setup(Instrumentation vm) {
        vm.addTransformer(new Watch());
        Runtime.getRuntime().addShutdownHook(new Thread(Watch::save));
    }
    static long now(){return System.nanoTime()-Visit.zero;}
    static synchronized void save() {
        try(var out=new PrintWriter(new BufferedWriter(new FileWriter("watch328.csv"),1<<20))) {
            out.println("batch,ch,pickStep,pos,n,pick,listen,all,fast,step,send,offer,added,seen,head,depth,allow,gate,take,run,previous,empty,scans,main,lastMain,update,passed,denied,switched,normal,extra,selection,gateClock,lastNormal,lastExtra,lastSelection,runStep,mainBefore,mainAfter,denyRead,denyNormal,denyExtra,denyChoice,sites,left");
            for(Item e:records) {
                Group g=e.group;
                out.println(g.id+","+g.ch+","+g.step+","+e.pos+","+g.n+","+g.picked+","+g.listen+","+g.all+
                    ","+e.fast+","+e.stamp+","+e.send+","+e.offer+","+e.added+","+e.observed+","+e.head+
                    ","+e.depth+","+e.allow+","+e.gate+","+e.take+","+e.run+","+e.previous+","+e.previousEmpty+
                    ","+e.scans+","+e.main+","+e.lastMain+","+e.lastUpdate+","+e.passed+","+e.denied+","+e.switched+
                    ","+e.normal+","+e.extra+","+e.selection+","+e.gateClock+","+e.lastNormal+","+e.lastExtra+
                    ","+e.lastSelection+","+e.runStep+","+e.mainBefore+","+e.mainAfter+
                    ","+e.denyRead+","+e.denyNormal+","+e.denyExtra+","+e.denyChoice+","+sites+","+active.size());
            }
            if(out.checkError())throw new IOException();
        } catch(IOException e){throw new UncheckedIOException(e);}
    }
    public static synchronized void pick(Object stream,Object port) {
        int ch=Bridge.index(Bridge.ports,port);
        if(ch<0 || stream==null)return;
        var q=lanes[ch];
        if(q.group!=null)throw new IllegalStateException("overlapping batch");
        var g=new Group();g.id=++serial;g.ch=ch+1;g.step=Visit.tick;g.picked=now();q.group=g;
    }
    public static synchronized void batch(Object port,int phase) {
        int ch=Bridge.index(Bridge.ports,port);
        if(ch<0)return;
        var q=lanes[ch];
        if(phase==0)q.group.listen=now();
        else {q.group.all=now();q.group=null;}
    }
    public static synchronized void send(Object port,Object r) {
        int ch=Bridge.index(Bridge.ports,port);
        if(ch<0)return;
        Item e=new Item();
        e.group=lanes[ch].group;e.pos=++e.group.n;e.fast=r instanceof Bridge.Direct?1:0;
        if(active.put(r,e)!=null || sending.get()!=null)throw new IllegalStateException("duplicate task");
        sending.set(e);records.add(e);e.stamp=Visit.tick;e.send=now();
    }
    public static void offer(Object queue,Object r) {
        Item e=sending.get();
        if(e==null)return;
        synchronized(Watch.class) {
            if(active.get(r)!=e || Bridge.queues[e.group.ch-1]!=queue)throw new IllegalStateException("wrong lane");
        }
        e.mainBefore=Admission.polls;e.offer=now();
    }
    public static void added(boolean ok) {
        Item e=sending.get();
        if(e==null)return;
        e.added=now();sending.remove();
        if(!ok)throw new IllegalStateException("queue rejected");
    }
    public static void head(Object task,Object queue,int depth) {
        int ch=Bridge.index(Bridge.queues,queue);
        if(ch<0)return;
        long at=now();
        var q=lanes[ch];q.checks++;
        if(task==null)q.empty=at;
        else synchronized(Watch.class) {
            Item e=active.get(task);
            if(e!=null) {
                if(e.head!=0)throw new IllegalStateException("duplicate head");
                e.mainAfter=Admission.polls;e.observed=Visit.tick;e.head=at;e.depth=depth;e.previous=q.previous;e.previousEmpty=q.empty;
                e.scans=q.checks;e.main=main;e.lastMain=lastMain;e.lastUpdate=q.update;
                e.passed=passed;e.denied=denied;e.switched=switched;e.normal=normal;e.extra=extra;
                e.denyRead=denyRead;e.denyNormal=denyNormal;e.denyExtra=denyExtra;e.denyChoice=denyChoice;
                e.selection=selection;e.gateClock=gateClock;e.lastNormal=lastNormal;
                e.lastExtra=lastExtra;e.lastSelection=lastSelection;
            }
        }
        q.previous=at;
    }
    public static void eligible(boolean allowed,Object task,Object queue) {
        if(Bridge.index(Bridge.queues,queue)<0)return;
        synchronized(Watch.class) {
            Item e=active.get(task);
            if(e!=null){e.gate=now();e.allow=allowed?1:0;}
        }
    }
    public static void seen(Object task,Object queue,int phase) {
        if(Bridge.index(Bridge.queues,queue)<0)return;
        synchronized(Watch.class) {
            Item e=phase==0?active.get(task):active.remove(task);
            if(e!=null){if(phase==0)e.take=now();else {e.runStep=Visit.tick;e.run=now();}}
        }
    }
    public static void update(boolean yes,Object queue) {
        if(!yes)return;
        int ch=Bridge.index(Bridge.queues,queue);
        if(ch>=0)lanes[ch].update=now();
    }
    public static void regular(boolean ok) {if(ok){main++;lastMain=now();}}
    public static void arm(){reading=true;clock=0;}
    public static void read(long n){if(reading)clock=n;}
    public static void time(boolean ok,boolean ap,long an,long ao) {
        reading=false;
        long stamp=now();
        if(ok)passed=stamp;else denied=stamp;
        gateClock=clock==0?0:clock-Visit.zero;
        lastNormal=an-Visit.zero;lastExtra=ao-Visit.zero;lastSelection=ap?1:0;
        if(!ok){denyRead=gateClock;denyNormal=lastNormal;denyExtra=lastExtra;denyChoice=lastSelection;}
    }
    public static void returned(boolean ok,boolean ap,long an,long ao) {
        if(!ok && ap){switched=now();normal=an-Visit.zero;extra=ao-Visit.zero;selection=lastSelection;}
    }

    public byte[] transform(ClassLoader l,String name,Class<?> c,ProtectionDomain pd,byte[] data) {
        if(!"aqe".equals(name) && !"bpj".equals(name) && !"bph".equals(name)
           && !"aqs$b".equals(name) && !MC.equals(name))return null;
        var reader=new ClassReader(data);
        var writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        reader.accept(new ClassVisitor(ASM8,writer){
            public MethodVisitor visitMethod(int f,String n,String d,String s,String[] ex) {
                var base=super.visitMethod(f,n,d,s,ex);
                String k=name+"."+n+d;
                return new MethodVisitor(ASM8,base){
                    void load(int i){mv.visitVarInsn(ALOAD,i);}
                    void call(String key,String sig){mv.visitMethodInsn(INVOKESTATIC,SELF,key,sig,false);sites++;}
                    void dup(){mv.visitInsn(DUP);}
                    void batch(int phase){load(2);mv.visitInsn(phase);call("batch","("+O+"I)V");}
                    void timing(String fn){
                        dup();load(0);mv.visitFieldInsn(GETFIELD,MC,"ap","Z");
                        load(0);mv.visitFieldInsn(GETFIELD,MC,"an","J");
                        load(0);mv.visitFieldInsn(GETFIELD,MC,"ao","J");
                        call(fn,"(ZZJJ)V");
                    }
                    public void visitCode(){
                        super.visitCode();
                        if(k.equals("aqe.a(Laqd;Lbpj;Ljava/lang/Void;)V"))batch(ICONST_1);
                    }
                    public void visitMethodInsn(int op,String owner,String m,String sig,boolean face){
                        String key=owner+"."+m+sig;
                        boolean poll=k.equals("aqe.b(Laqd;Lbpj;)V");
                        boolean add=k.equals("bph.i(Ljava/lang/Runnable;)V") && key.equals("java/util/Queue.add("+O+")Z");
                        boolean gate=k.equals(MC+".bv()Z") && key.equals(MC+".bu()Z");
                        if(poll && owner.equals("java/util/concurrent/CompletableFuture") && m.equals("thenAccept"))batch(ICONST_0);
                        if(k.equals("bpj.b("+Bridge.FN+")"+Bridge.CF) && key.equals("bpj.a("+O+")V")){
                            load(0);load(3);call("send","("+O+O+")V");
                        }
                        if(add){load(0);load(1);call("offer","("+O+O+")V");}
                        if(k.equals("bph.d(Ljava/lang/Runnable;)V") && key.equals("java/lang/Runnable.run()V")){
                            load(1);load(0);mv.visitInsn(ICONST_1);call("seen","("+O+O+"I)V");
                        }
                        if(gate)call("arm","()V");
                        super.visitMethodInsn(op,owner,m,sig,face);
                        if(poll && key.equals("aqd.a()Ljava/util/stream/Stream;")){
                            dup();load(2);call("pick","("+O+O+")V");
                        }
                        if(add){dup();call("added","(Z)V");}
                        if(k.equals("bph.B()Z")){
                            if(key.equals("java/util/Queue.peek()"+O)){
                                dup();load(0);load(0);mv.visitFieldInsn(GETFIELD,"bph","e","I");
                                call("head","("+O+O+"I)V");
                            }
                            if(key.equals("bph.e(Ljava/lang/Runnable;)Z")){
                                dup();load(1);load(0);call("eligible","(Z"+O+O+")V");
                            }
                            if(key.equals("java/util/Queue.remove()"+O)){
                                dup();load(0);mv.visitInsn(ICONST_0);call("seen","("+O+O+"I)V");
                            }
                        }
                        if(k.equals("aqs$b.B()Z") && key.equals("aqs.s()Z")){
                            dup();load(0);call("update","(Z"+O+")V");
                        }
                        if(k.equals(MC+".bv()Z") && key.equals("bpl.B()Z")){dup();call("regular","(Z)V");}
                        if(k.equals(MC+".bu()Z") && key.equals("ad.d()J")){mv.visitInsn(DUP2);call("read","(J)V");}
                        if(gate)timing("time");
                        if(k.equals(MC+".B()Z") && key.equals(MC+".bv()Z"))timing("returned");
                    }
                };
            }
        },0);
        return writer.toByteArray();
    }
}

package chronon.live;

import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.util.concurrent.ConcurrentLinkedQueue;
import jdk.internal.org.objectweb.asm.*;
import static jdk.internal.org.objectweb.asm.Opcodes.*;

/** Isolated server, one travelling connection. Change only the flush bit of its extra batch end. */
public final class BatchFlush implements ClassFileTransformer {
    static final String SELF="chronon/live/BatchFlush", BUFFER="io/netty/channel/ChannelOutboundBuffer";
    static final boolean early=Boolean.getBoolean("early314"), trace=Boolean.getBoolean("trace314");
    record Mark(Object packet,int id,boolean flush){}
    static final ConcurrentLinkedQueue<Mark> fifo=new ConcurrentLinkedQueue<>();
    static int sent,batch;
    static volatile Object owner;
    // Single event loop from here on. An addFlush covers the entire preceding stream.
    static volatile Object channel;
    static Thread loop;
    static int current,first,last,pending,older;
    static long bytes;

    public static boolean submit(boolean flush,Object listener,Object packet,Object connection) {
        if(Visit.tick<=0 || Thread.currentThread()!=PlayerWait.main || listener!=Frontier.link)return flush;
        String kind=packet.getClass().getName();
        if(!kind.equals("aci") && !kind.equals("adg"))return flush;
        if(owner==null)owner=connection;
        if(owner!=connection)throw new IllegalStateException("new connection");
        int count=Frontier.progress.count();
        if(kind.equals("adg")){
            if(sent==count)return flush;
            if(count!=sent+1 || batch!=0)throw new IllegalStateException("centre count");
            batch=sent=count;
            Visit.event("submitted",count,flush?1:0,Dispatch.extra!=null?1:0,0);
            if(trace)fifo.add(new Mark(packet,count,flush));
            return flush;
        }
        if(batch==0)return flush;
        boolean extra=Dispatch.extra!=null;
        boolean actual=flush || (early && extra && Dispatch.extra.inPass);
        Visit.event("cut",batch,flush?1:0,actual?1:0,extra?1:0);
        if(trace)fifo.add(new Mark(packet,-batch,actual));
        batch=0;
        return actual;
    }

    public static void enter(Object connection,Object ch,Object packet,boolean flush) {
        if(connection!=owner)return;
        if(channel==null){channel=ch;loop=Thread.currentThread();}
        if(ch!=channel || loop!=Thread.currentThread() || current!=0)throw new IllegalStateException("event loop");
        if(packet.getClass().getName().equals("acj"))older=pending;
        Mark mark=fifo.peek();
        if(mark==null || mark.packet()!=packet)return;
        if(mark.flush()!=flush)throw new IllegalStateException("flush changed");
        current=fifo.remove().id();
        Visit.event("netWrite",current,flush?1:0,older,pending);
    }
    public static void added(Object ch,int size) {
        if(ch!=channel)return;
        pending++;
        bytes+=size;
        if(current==0)return;
        if(current>0){
            if(first==0)first=current;
            last=current;
        }
        Visit.event("buffered",current,size,pending,bytes);
        current=0;
    }
    public static void flush(Object ch) {
        if(ch!=channel)return;
        if(first!=0)Visit.event("flushEdge",first,last,pending,bytes);
        first=last=pending=0;
        bytes=0;
    }
    public byte[] transform(ClassLoader cl,String name,Class<?> c,ProtectionDomain pd,byte[] data) {
        if(!"arr".equals(name) && !(trace && ("vt".equals(name) || BUFFER.equals(name))))return null;
        var r=new ClassReader(data);
        var w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
        r.accept(new ClassVisitor(ASM8,w) {
            public MethodVisitor visitMethod(int f,String n,String d,String s,String[] ex) {
                var mv=super.visitMethod(f,n,d,s,ex);
                int k=switch(name+"."+n+d){
                    case "arr.a(Lzg;Lwg;)V" -> 1;
                    case "vt.c(Lzg;Lwg;Z)V" -> 2;
                    case BUFFER+".addMessage(Ljava/lang/Object;ILio/netty/channel/ChannelPromise;)V" -> 3;
                    case BUFFER+".addFlush()V" -> 4;
                    default -> 0;
                };
                if(k==0)return mv;
                return new MethodVisitor(ASM8,mv){
                    void obj(int slot){mv.visitVarInsn(ALOAD,slot);}
                    void call(String m,String sig){mv.visitMethodInsn(INVOKESTATIC,SELF,m,sig,false);}
                    void ch(){obj(0);mv.visitFieldInsn(GETFIELD,BUFFER,"channel","Lio/netty/channel/Channel;");}
                    public void visitMethodInsn(int op,String o,String m,String sig,boolean itf){
                        if(k==1 && (o+"."+m+sig).equals("vt.a(Lzg;Lwg;Z)V")){
                            obj(0);obj(1);obj(0);mv.visitFieldInsn(GETFIELD,"arr","e","Lvt;");
                            call("submit","(ZLjava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)Z");
                        }
                        super.visitMethodInsn(op,o,m,sig,itf);
                    }
                    public void visitCode(){
                        super.visitCode();
                        if(k==2){
                            obj(0);obj(0);mv.visitFieldInsn(GETFIELD,"vt","n","Lio/netty/channel/Channel;");
                            obj(1);mv.visitVarInsn(ILOAD,3);
                            call("enter","(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Z)V");
                        }
                        if(k==4){ch();call("flush","(Ljava/lang/Object;)V");}
                    }
                    public void visitInsn(int op){
                        if(op==RETURN && k==3){ch();mv.visitVarInsn(ILOAD,2);call("added","(Ljava/lang/Object;I)V");}
                        super.visitInsn(op);
                    }
                };
            }
        },0);
        return w.toByteArray();
    }
}

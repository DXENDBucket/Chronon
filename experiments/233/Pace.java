package chronon.live;

import java.io.*;
import java.lang.reflect.Method;

final class Pace {
    private static final int islands=Integer.getInteger("islands233",0);
    private static final long[] nanos=new long[768];
    private static final int[] targets=new int[768];
    private static int sent;
    private static Method manager,source,command;
    static void move(Object server,int index) throws ReflectiveOperationException {
        if(index<128 || index>=768) return;
        int interval=32>>(index/128);
        if(index%interval!=0) return;
        long start=System.nanoTime();
        if(manager==null) {
            Class<?> srv=Class.forName("net.minecraft.server.MinecraftServer");
            manager=srv.getMethod("aH");
            source=srv.getMethod("aI");
            command=Class.forName("eu").getMethod("a",Class.forName("et"),String.class);
        }
        int x=10+(++sent%islands)*(islands==1?0:512);
        if(islands==1 && (sent&1)==1) x=2;
        command.invoke(manager.invoke(server),source.invoke(server),"tp ChrononTwo "+x+".5 -60 3.5 0 39");
        targets[index]=x;
        nanos[index]=System.nanoTime()-start;
    }
    static void step(int i) {
        if(i!=768) return;
        if(sent!=248) throw new IllegalStateException("sent="+sent);
        try(var f=new PrintWriter("pace233.csv","UTF-8")) {
            f.println("step,x,ns");
            for(int k=0;k<768;k++) f.println((k+1)+","+targets[k]+","+nanos[k]);
            if(f.checkError()) throw new IOException();
        } catch(IOException e) { throw new UncheckedIOException(e); }
    }
}

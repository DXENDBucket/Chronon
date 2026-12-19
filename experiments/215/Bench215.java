import chronon.ticks.WaveQueue;
import com.sun.management.ThreadMXBean;
import java.io.*;
import java.lang.management.ManagementFactory;
import java.util.Arrays;
import net.minecraft.server.MinecraftServer;

/** Vanilla 1.21.1 names from the exact server mapping pinned by ticks215_runs. */
public final class Bench215 {
    static final ThreadMXBean CPU=(ThreadMXBean)ManagementFactory.getThreadMXBean();
    static final int W=Integer.getInteger("warm",128), N=Integer.getInteger("sample",256);
    static final String KEYS="i,time,begin,work,injection,scheduled,cpu,alloc,heap,blocks,fluids,powered,"+
        "order,blockQueue,fluidQueue,tasks,waves,fallback,replay,scopes";
    static final long[][] rows=new long[3*(W+N)][KEYS.split(",").length];
    static final jd[] sand=new jd[16384], water=new jd[3600], caps=new jd[1024], bases=new jd[1024];
    static int count,phase,blocks,fluids,powered,scopes;
    static boolean running;
    static MinecraftServer active;
    static long begin,stamp,scheduled,inject,cpu,alloc,order,fifo,fallback,replay;
    static {
        int s=0,f=0;
        for(int x0=0;x0<32;x0+=16) for(int z0=0;z0<32;z0+=16)
            for(int y=-60;y<=-40;y++) for(int z=z0;z<z0+16;z++) for(int x=x0;x<x0+16;x++) {
                if(y<=-45) sand[s++]=new jd(x,y,z);
                if(y>=-43 && x>0 && x<31 && z>0 && z<31) water[f++]=new jd(x,y,z);
            }
        for(int i=0;i<caps.length;i++) {
            caps[i]=new jd(32+(i&15),1+4*(i>>8),(i>>4)&15);
            bases[i]=new jd(32+(i&15),4*(i>>8),(i>>4)&15);
        }
    }

    static void require(boolean ok) {
        if(!ok) throw new IllegalStateException("tick="+count+" blocks="+blocks+" fluids="+fluids+
            " powered="+powered+" phase="+phase);
    }

    static long allocated() { return CPU.getThreadAllocatedBytes(Thread.currentThread().threadId()); }
    public static void start(MinecraftServer server) {
        if(count==rows.length || !server.aQ().a() || server.I().Z()<128) return;
        require(!running && server.bx());
        blocks=fluids=powered=scopes=0;
        order=scheduled=stamp=0;
        fifo=WaveQueue.completed;
        fallback=WaveQueue.converted;
        replay=WaveQueue.replayed;
        phase=count/(W+N);
        aqu world=server.I();
        if(count==0) {
            require(world.Z()==128);
            verifyTank(world);
            require(world.m().a()==0 && world.n().a()==0);
        }
        running=true;
        active=server;
        cpu=CPU.getCurrentThreadCpuTime();
        alloc=allocated();
        begin=System.nanoTime();
        if(phase<2) {
            for(int i=0;i<sand.length;i++) world.a(sand[i],dga.I,1,priority(i));
            for(int i=0;i<water.length;i++) world.a(water[i],epf.c,1,priority(i));
        } else if(count==2*(W+N)) {
            // Complete 1024 face-to-face observer clocks. The blocks schedule
            // all further pulses themselves via normal neighbor updates.
            dtc top=dga.kO.o().a(dib.a,ji.a);
            for(jd p:caps) require(world.a(p,top,3));
        }
        inject=System.nanoTime()-begin;
    }

    static eyx priority(int i) { return phase==1 && (i&1)!=0 ? eyx.c : eyx.d; }
    static int step() { return (count-2*(W+N))%6; }
    static void verifyTank(aqu world) {
        for(jd p:sand) require(world.a_(p).b()==dga.I);
        for(jd p:water) require(world.b_(p).a()==epf.c);
    }
    static int expected(int i,int length) {
        return phase!=1 ? i : i<length/2 ? i*2+1 : (i-length/2)*2;
    }
    public static void block(aqu world,jd p,dfy type) {
        if(!running) return;
        if(phase<2) require(type==dga.I && p.equals(sand[expected(blocks,sand.length)]));
        else {
            int step=step();
            int i=step==3 ? blocks/2 : blocks;
            boolean top=step==5 || (step==3 && (blocks&1)==0);
            require(type==dga.kO && p.equals(top ? caps[i] : bases[i]));
            dtc state=world.a_(p);
            boolean on=state.c(dlj.c);
            require(state.b()==type && on==(step==5 || (step==3 && !top)));
            if(on) powered++;
        }
        blocks++;
        order=order*1000003+p.a();
    }
    public static void fluid(aqu world,jd p,epd type) {
        if(!running) return;
        require(phase<2 && type==epf.c && p.equals(water[expected(fluids,water.length)]));
        fluids++;
        order=order*1000003+p.a();
    }
    public static void startTicks() {
        if(!running) return;
        require(stamp==0);
        stamp=System.nanoTime();
    }
    public static void stopTicks() {
        if(!running) return;
        scheduled+=System.nanoTime()-stamp;
        stamp=0;
        scopes++;
    }
    public static void stop() {
        if(!running) return;
        long work=System.nanoTime()-begin;
        long bytes=allocated()-alloc;
        long elapsed=CPU.getCurrentThreadCpuTime()-cpu;
        running=false;
        MinecraftServer server=active;
        active=null;
        aqu world=server.I();
        int b=world.m().a(), f=world.n().a();
        require(stamp==0 && scopes==6 && f==0);
        if(phase<2) require(blocks==sand.length && fluids==water.length && b==0);
        else {
            int r=step();
            require(blocks==(r%2==0 ? 0 : r==3 ? 2048 : 1024));
            require(b==(r==1 || r==2 ? 2048 : 1024));
        }
        Runtime rt=Runtime.getRuntime();
        rows[count]=new long[]{count,world.Z(),begin,work,inject,scheduled,elapsed,bytes,
            rt.totalMemory()-rt.freeMemory(),blocks,fluids,powered,order,b,f,server.by(),
            WaveQueue.completed-fifo,WaveQueue.converted-fallback,WaveQueue.replayed-replay,scopes};
        if(++count==rows.length) {
            verifyTank(world);
            for(int i=0;i<bases.length;i++) {
                require(!world.a_(bases[i]).c(dlj.c));
                require(!world.a_(caps[i]).c(dlj.c));
            }
            try(var out=new PrintWriter("rows.csv")) {
                out.println(KEYS);
                for(long[] row:rows) out.println(Arrays.toString(row).replace(" ","").replace("[","").replace("]",""));
                if(out.checkError()) throw new IOException("rows");
            } catch(IOException e) { throw new UncheckedIOException(e); }
            System.out.println("FINISHED215 "+count);
        }
    }
}

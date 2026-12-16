package research.deadlines;

import java.io.*;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.zip.DeflaterOutputStream;

/** Private probe. A span belongs to one target write on one mailbox carrier. */
public final class Probe35 {
    static final String order=System.getProperty("chronon.measure");
    static final Span[] spans=new Span[Save15.WINDOWS*Save15.COUNT*Save15.SIZE];
    static int count;

    static final class Span {
        int phase,row,x,z,index;
        long thread;
        final long[] stamp=new long[6],cpu=new long[6],alloc=new long[6];
        int calls,tailCalls,finishes,channels;
        long bytes,inTag,inTail,finish,deflateCpu,finishCpu;
        final long[] begin=new long[2],end=new long[2],pos=new long[2],length=new long[2],channelCpu=new long[2];
    }

    static void init() {
        if (order.length()!=Save15.WINDOWS) throw new AssertionError("phase count");
        for (int i=0;i<spans.length;i++) spans[i]=new Span();
    }

    static void attach(Save15.Write w) {
        if (order.charAt(Save15.phase)!='1') return;
        Span s=spans[count++];
        w.span=s;
        s.row=w.row;
        s.phase=Save15.phase;
        s.x=w.pos.x;
        s.z=w.pos.z;
    }

    static Span target() {
        var w=Save15.worker.get();
        return w==null ? null : w.span;
    }

    static long cpu() { return Save15.bean.getCurrentThreadCpuTime(); }
    static long now() { return System.nanoTime()-Save15.origin; }

    public static void mark(int stage) {
        Span s=target();
        if (s==null) return;
        if (s.index++!=stage) throw new AssertionError("unexpected boundary "+stage);
        if (stage==0) s.thread=Thread.currentThread().threadId();
        s.stamp[stage]=now();
        s.cpu[stage]=cpu();
        s.alloc[stage]=Save15.bean.getCurrentThreadAllocatedBytes();
    }

    static final class Deflate extends DeflaterOutputStream {
        final Span span;
        Deflate(OutputStream out,Span span) {
            super(out);
            this.span=span;
        }

        @Override public void write(byte[] data,int offset,int size) throws IOException {
            long c=cpu(),a=now();
            super.write(data,offset,size);
            long ns=now()-a;
            span.deflateCpu+=cpu()-c;
            if (span.index==3) {
                span.inTag+=ns;
                span.calls++;
            } else if (span.index==4) {
                span.inTail+=ns;
                span.tailCalls++;
            } else throw new AssertionError("unexpected DEFLATE position");
            span.bytes+=size;
        }

        @Override public void finish() throws IOException {
            long c=cpu(),a=now();
            super.finish();
            span.finish+=now()-a;
            span.finishCpu+=cpu()-c;
            if (span.index!=4 || ++span.finishes!=1) throw new AssertionError("unexpected finish");
        }
    }

    public static DeflaterOutputStream create(OutputStream out) {
        var s=target();
        return s==null ? new DeflaterOutputStream(out) : new Deflate(out,s);
    }

    public static int write(FileChannel file,ByteBuffer data,long offset) throws IOException {
        var s=target();
        if (s==null) return file.write(data,offset);
        int i=s.channels++;
        if (s.index!=5 || i>=2) throw new AssertionError("unexpected channel write");
        long c=cpu();
        s.begin[i]=now();
        int n=file.write(data,offset);
        s.end[i]=now();
        s.channelCpu[i]=cpu()-c;
        s.pos[i]=offset;
        s.length[i]=n;
        return n;
    }

    static void dump() throws IOException {
        var csv=new StringBuilder("phase,row,x,z,thread,calls,tail_calls,bytes,in_tag,in_tail,finish,deflate_cpu,finish_cpu");
        for (String name:new String[]{"stream","opened","tag","written","file","returned"})
            csv.append(",").append(name).append(",").append(name).append("_cpu,").append(name).append("_alloc");
        csv.append(",data_begin,data_end,data_pos,data_bytes,data_cpu,head_begin,head_end,head_pos,head_bytes,head_cpu\n");
        for (int j=0;j<count;j++) {
            var s=spans[j];
            if (s.index!=6 || s.finishes!=1 || s.channels!=2 || s.calls==0 || s.thread==0)
                throw new AssertionError("incomplete detail "+j);
            csv.append(s.phase+","+s.row+","+s.x+","+s.z+","+s.thread+","+s.calls+","+s.tailCalls+","+s.bytes+","+
                    s.inTag+","+s.inTail+","+s.finish+","+s.deflateCpu+","+s.finishCpu);
            for (int i=0;i<6;i++) csv.append(","+s.stamp[i]+","+s.cpu[i]+","+s.alloc[i]);
            for (int i=0;i<2;i++) csv.append(","+s.begin[i]+","+s.end[i]+","+s.pos[i]+","+s.length[i]+","+s.channelCpu[i]);
            csv.append('\n');
        }
        if (count!=order.chars().filter(c->c=='1').count()*Save15.COUNT*Save15.SIZE)
            throw new AssertionError("unexpected detailed coverage");
        Files.writeString(Path.of("probe.csv"),csv);
        System.out.println("PROBE35_OK "+count);
    }
}

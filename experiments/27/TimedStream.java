package research.deadlines;

import java.io.IOException;
import java.io.OutputStream;

/** Pass each call to the same overload once. No retries, new flushes or buffering. */
public final class TimedStream extends OutputStream {
    public static final class Capture {
        final byte[] copy=new byte[8192];
        final long[] start=new long[2],end=new long[2];
        final int[] lengths=new int[2];
        int writes,bytes;
        long calls;
        boolean overflow;

        void written(long begin,long finish,int n) {
            if (writes<start.length) {
                start[writes]=begin;
                end[writes]=finish;
                lengths[writes]=n;
            } else overflow=true;
            writes++;
            if (n>copy.length-bytes) overflow=true;
        }
    }

    private final OutputStream out;
    private final Capture c;

    public TimedStream(OutputStream out,Capture capture) {
        this.out=out;
        this.c=capture;
    }

    @Override public void write(int b) throws IOException {
        c.calls=c.calls*10+1;
        long start=System.nanoTime();
        out.write(b);
        c.written(start,System.nanoTime(),1);
        if (!c.overflow) c.copy[c.bytes++]=(byte)b;
    }

    @Override public void write(byte[] b) throws IOException {
        c.calls=c.calls*10+2;
        long start=System.nanoTime();
        out.write(b);
        copy(start,System.nanoTime(),b,0,b.length);
    }

    @Override public void write(byte[] b,int off,int len) throws IOException {
        c.calls=c.calls*10+3;
        long start=System.nanoTime();
        out.write(b,off,len);
        copy(start,System.nanoTime(),b,off,len);
    }

    private void copy(long start,long stop,byte[] b,int off,int len) {
        c.written(start,stop,len);
        if (!c.overflow) {
            System.arraycopy(b,off,c.copy,c.bytes,len);
            c.bytes+=len;
        }
    }

    @Override public void flush() throws IOException {
        c.calls=c.calls*10+4;
        out.flush();
    }

    @Override public void close() throws IOException {
        c.calls=c.calls*10+5;
        out.close();
    }
}

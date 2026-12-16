import java.io.*;
import java.util.*;

/** Deliberately expose the failure and visibility differences of the two I/O shapes. */
public final class FrameCheck {
    static final class Sink extends OutputStream {
        final ByteArrayOutputStream data=new ByteArrayOutputStream();
        final IOException writeFailure=new IOException("write");
        final IOException closeFailure=new IOException("close");
        int calls,closes,flushes;
        int failWrite,partial;
        boolean failClose;
        @Override public void write(int value) { throw new AssertionError(); }
        @Override public void write(byte[] b,int off,int n) throws IOException {
            if (++calls==failWrite) {
                data.write(b,off,Math.min(partial,n));
                throw writeFailure;
            }
            data.write(b,off,n);
        }
        @Override public void close() throws IOException {
            if (++closes==1 && failClose) throw closeFailure;
        }
        @Override public void flush() { flushes++; }
    }

    static void check(boolean ok) {
        if (!ok) throw new AssertionError();
    }

    static IOException attempt(Sink sink,Sync32.Input input,int mode) {
        try {
            Sync32.emit(sink,input,mode);
            return null;
        } catch (IOException e) {
            return e;
        }
    }

    public static void main(String[] args) throws IOException {
        var input=Sync32.Input.load(args[0]);
        for (int m=0;m<4;m++) {
            var sink=new Sink();
            check(attempt(sink,input,m)==null && Arrays.equals(input.packed(),sink.data.toByteArray()));
            check(sink.calls==(m%2==0?2:1) && sink.flushes==(m==2?3:0) && sink.closes==(m==2?2:1));
        }
        for (int m:new int[]{1,3}) {
            for (int partial:new int[]{0,5,input.packed().length}) {
                for (boolean close:new boolean[]{false,true}) {
                    var sink=new Sink();
                    sink.failWrite=1;
                    sink.partial=partial;
                    sink.failClose=close;
                    IOException e=attempt(sink,input,m);
                    check(e==sink.writeFailure && sink.calls==1 && sink.closes==1);
                    check(e.getSuppressed().length==(close?1:0));
                    if (close) check(e.getSuppressed()[0]==sink.closeFailure);
                    check(Arrays.equals(sink.data.toByteArray(),Arrays.copyOf(input.packed(),partial)));
                }
            }
            var sink=new Sink();
            sink.failClose=true;
            check(attempt(sink,input,m)==sink.closeFailure && sink.calls==1 && sink.closes==1);
        }
        // A fault keyed to the second physical call cannot fire with one write.
        var split=new Sink();
        var joined=new Sink();
        split.failWrite=joined.failWrite=2;
        check(attempt(split,input,2)==split.writeFailure);
        check(attempt(joined,input,3)==null && joined.calls==1);
        byte[] noise=new byte[32768];
        new Random(32).nextBytes(noise);
        var overflow=new Sink();
        IOException ex=attempt(overflow,new Sync32.Input(new byte[0],noise),3);
        check(ex!=null && "frame full".equals(ex.getMessage()) && overflow.calls==0 && overflow.closes==1);
        var frame=new Sync32.Frame();
        frame.write(new byte[Sync32.CAPACITY-1]);
        frame.write(123);
        try {
            frame.write(1);
            throw new AssertionError("overflow");
        } catch (IOException expected) {
            check(frame.used==Sync32.CAPACITY && frame.data[frame.used-1]==123);
        }
        System.out.println("FRAME_OK shape, bytes, failures, overflow. Second-call fault split failed after "+
                split.calls+" calls and "+split.data.size()+" bytes, joined succeeded");
    }
}

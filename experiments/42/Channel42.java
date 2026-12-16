import java.io.*;
import java.nio.*;
import java.nio.channels.*;
import java.util.concurrent.CountDownLatch;

/** Forward only operations exercised by this isolated 1.21.1 fixture, after the constructor. */
final class Channel42 extends FileChannel {
    enum Fault { NONE, BEFORE_DATA, AFTER_DATA, BEFORE_HEAD, AFTER_HEAD, SHORT_DATA, SHORT_HEAD, FORCE }
    final FileChannel file;
    Fault fault=Fault.NONE;
    CountDownLatch entered,proceed;
    boolean closing;
    int data,heads,forces;
    long bytes,dataTime,headTime,forceTime;

    Channel42(FileChannel file) { this.file=file; }

    @Override public int write(ByteBuffer b,long at) throws IOException {
        if (closing) return file.write(b,at);
        if (entered!=null) {
            entered.countDown();
            try { proceed.await(); } catch (InterruptedException ex) { throw new IOException(ex); }
            entered=null;
        }
        boolean head=at==0;
        int size=b.remaining();
        if (head?size!=8192:at<8192 || size<6) throw new IOException("unexpected record");
        if (fault==(head?Fault.BEFORE_HEAD:Fault.BEFORE_DATA)) throw new IOException(fault.name());
        if (fault==(head?Fault.SHORT_HEAD:Fault.SHORT_DATA)) b.limit(b.limit()-1);
        long begin=System.nanoTime();
        int n=file.write(b,at);
        long dt=System.nanoTime()-begin;
        if (head) { heads++; headTime+=dt; }
        else { data++; dataTime+=dt; }
        bytes+=n;
        if (n!=size) throw new IOException("short write");
        if (fault==(head?Fault.AFTER_HEAD:Fault.AFTER_DATA)) throw new IOException(fault.name());
        return n;
    }
    @Override public void force(boolean sync) throws IOException {
        if (!closing && fault==Fault.FORCE) throw new IOException("force");
        long begin=System.nanoTime();
        file.force(sync);
        forceTime+=System.nanoTime()-begin;
        forces++;
    }
    void reset() {
        data=heads=forces=0;
        bytes=dataTime=headTime=forceTime=0;
    }
    @Override public int read(ByteBuffer b,long p) throws IOException { return file.read(b,p); }
    @Override public long size() throws IOException { return file.size(); }
    @Override protected void implCloseChannel() throws IOException { file.close(); }
    // Deliberately narrow. Any unexpected operation after initialization must fail the trial.
    @Override public long position() { throw new AssertionError(); }
    @Override public FileChannel position(long p) { throw new AssertionError(); }
    @Override public FileChannel truncate(long n) { throw new AssertionError(); }
    @Override public int write(ByteBuffer b) { throw new AssertionError(); }
    @Override public long write(ByteBuffer[] b,int off,int n) { throw new AssertionError(); }
    @Override public int read(ByteBuffer b) { throw new AssertionError(); }
    @Override public long read(ByteBuffer[] b,int off,int n) { throw new AssertionError(); }
    @Override public long transferTo(long p,long n,WritableByteChannel dest) { throw new AssertionError(); }
    @Override public long transferFrom(ReadableByteChannel src,long p,long n) { throw new AssertionError(); }
    @Override public MappedByteBuffer map(MapMode m,long p,long n) { throw new AssertionError(); }
    @Override public FileLock lock(long p,long n,boolean shared) { throw new AssertionError(); }
    @Override public FileLock tryLock(long p,long n,boolean shared) { throw new AssertionError(); }
}

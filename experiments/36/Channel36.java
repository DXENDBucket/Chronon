import java.io.*;
import java.nio.*;
import java.nio.channels.*;

/** Installed only on disposable test copies. Unobserved windows use the original channel. */
final class Channel36 extends FileChannel {
    enum Fault { NONE, BEFORE_DATA, BEFORE_HEAD, AFTER_DATA, AFTER_HEAD, ZERO_DATA, ZERO_HEAD }
    final FileChannel file;
    final Fault fault;
    final int[] lengths=new int[Region36.N*2];
    final long[] offsets=new long[lengths.length],begin=new long[lengths.length],end=new long[lengths.length];
    int calls;
    boolean recording=true;

    Channel36(FileChannel file,Fault fault) {
        this.file=file;
        this.fault=fault;
    }

    @Override public int write(ByteBuffer b,long at) throws IOException {
        if (!recording) return file.write(b,at);
        int i=calls++;
        if ((i==0 && fault==Fault.BEFORE_DATA) || (i==1 && fault==Fault.BEFORE_HEAD))
            throw new IOException(fault.name());
        if ((i==0 && fault==Fault.ZERO_DATA) || (i==1 && fault==Fault.ZERO_HEAD)) return 0;
        begin[i]=Sync32.now();
        int n=file.write(b,at);
        end[i]=Sync32.now();
        offsets[i]=at;
        lengths[i]=n;
        if ((i==0 && fault==Fault.AFTER_DATA) || (i==1 && fault==Fault.AFTER_HEAD))
            throw new IOException(fault.name());
        return n;
    }

    void check(int i,Duet33.Entry e) throws IOException {
        int j=2*i;
        if (offsets[j]!=e.at() || lengths[j]!=e.payload().limit() ||
            offsets[j+1]!=0 || lengths[j+1]!=8192) throw new IOException("channel mismatch "+i);
    }

    @Override public long size() throws IOException { return file.size(); }
    @Override public void force(boolean sync) throws IOException { file.force(sync); }
    @Override protected void implCloseChannel() throws IOException { file.close(); }

    // Deliberately narrow. Any unexpected operation after initialization must fail the trial.
    @Override public long position() { throw new AssertionError(); }
    @Override public FileChannel position(long p) { throw new AssertionError(); }
    @Override public FileChannel truncate(long n) { throw new AssertionError(); }
    @Override public int write(ByteBuffer b) { throw new AssertionError(); }
    @Override public long write(ByteBuffer[] b,int off,int n) { throw new AssertionError(); }
    @Override public int read(ByteBuffer b,long p) { throw new AssertionError(); }
    @Override public int read(ByteBuffer b) { throw new AssertionError(); }
    @Override public long read(ByteBuffer[] b,int off,int n) { throw new AssertionError(); }
    @Override public long transferTo(long p,long n,WritableByteChannel dest) { throw new AssertionError(); }
    @Override public long transferFrom(ReadableByteChannel src,long p,long n) { throw new AssertionError(); }
    @Override public MappedByteBuffer map(MapMode m,long p,long n) { throw new AssertionError(); }
    @Override public FileLock lock(long p,long n,boolean shared) { throw new AssertionError(); }
    @Override public FileLock tryLock(long p,long n,boolean shared) { throw new AssertionError(); }
}

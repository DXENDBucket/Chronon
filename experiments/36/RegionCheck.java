import java.io.*;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.nio.file.*;

/** Disposable copies only. Check each published header, then model distinct failure boundaries. */
public final class RegionCheck {
    static void check(boolean ok,String msg) {
        if (!ok) throw new AssertionError(msg);
    }

    static ByteBuffer read(FileChannel file,long at,int n) throws IOException {
        var buf=ByteBuffer.allocate(n);
        check(file.read(buf,at)==n,"incomplete readback");
        return buf.flip();
    }

    static void steps(Path dir,Region36.Plan plan,int mode) throws Exception {
        Path path=Files.copy(plan.before,dir.resolve("r.6.6.mca"));
        int start=Region36.stamp();
        try (var store=new Region36.Store(path,plan,mode+3,Channel36.Fault.NONE);
             var file=FileChannel.open(path)) {
            var header=read(file,0,8192);
            for (int i=0;i<Region36.N;i++) {
                var e=plan.input.entries[i];
                int lo=Region36.stamp();
                store.commit(i);
                int hi=Region36.stamp();
                check(store.trace.calls==2*i+2,"call order");
                store.trace.check(i,e);
                var next=read(file,0,8192);
                int stamp=next.getInt(e.slot()+4096);
                check(stamp>=lo && stamp<=hi,"current timestamp");
                header.putInt(e.slot(),e.offset()).putInt(e.slot()+4096,stamp);
                check(header.equals(next),"unexpected header change "+i);
                check(read(file,e.at(),e.payload().limit()).equals(e.payload().duplicate().rewind()),"payload");
            }
        }
        plan.check(path,start,Region36.stamp());
        Files.delete(path);
    }

    static void exercise(Path dir,Region36.Plan plan,int mode,Channel36.Fault fault,boolean blocked,
                         StringBuilder log) throws Exception {
        var pos=plan.positions[0];
        var e=plan.input.entries[0];
        Path path=Files.copy(plan.before,dir.resolve("r.6.6.mca"));
        Path external=dir.resolve("c."+pos.x+"."+pos.z+".mcc");
        if (blocked) Files.createFile(Files.createDirectory(external).resolve("marker"));
        else Files.createFile(external);
        boolean failed=false;
        String outcome="ok";
        int calls;
        boolean published,data;
        try (var store=new Region36.Store(path,plan,mode+3,fault); var file=FileChannel.open(path)) {
            int old=read(file,e.slot(),4).getInt();
            check(old!=e.offset(),"indistinguishable offsets");
            try {
                store.commit(0);
            } catch (IOException ex) {
                failed=true;
                outcome=ex.getClass().getSimpleName();
            }
            calls=store.trace.calls;
            int actual=read(file,e.slot(),4).getInt();
            check(actual==old || actual==e.offset(),"bad pointer");
            published=actual==e.offset();
            data=file.size()>=e.at()+e.payload().limit() &&
                read(file,e.at(),e.payload().limit()).equals(e.payload().duplicate().rewind());
        }
        boolean present=Files.exists(external);
        boolean zero=fault==Channel36.Fault.ZERO_DATA || fault==Channel36.Fault.ZERO_HEAD;
        boolean normal=fault==Channel36.Fault.NONE;
        boolean hostZero=mode==2 && zero;
        check(failed==(normal ? blocked && mode!=0 : !hostZero),"exception boundary");
        check(published==(normal || fault==Channel36.Fault.AFTER_HEAD ||
                (hostZero && fault==Channel36.Fault.ZERO_DATA)),"publication boundary");
        check(data==(fault!=Channel36.Fault.BEFORE_DATA && fault!=Channel36.Fault.ZERO_DATA),"payload boundary");
        check(calls==((fault==Channel36.Fault.BEFORE_DATA || fault==Channel36.Fault.AFTER_DATA ||
                (fault==Channel36.Fault.ZERO_DATA && !hostZero)) ? 1 : 2),"unexpected retry");
        check(present==(blocked || mode==0 || failed),"cleanup boundary");
        log.append(mode+","+fault+","+blocked+","+outcome+","+calls+","+data+","+published+","+present+"\n");
        if (blocked) Files.delete(external.resolve("marker"));
        Files.deleteIfExists(external);
        Files.delete(path);
    }

    public static void main(String[] args) throws Exception {
        var plan=new Region36.Plan(Path.of(args[0]));
        var dir=Files.createTempDirectory(Path.of(args[0]),"contracts-");
        var log=new StringBuilder("mode,fault,blocked,outcome,calls,data,published,external\n");
        for (int mode=0;mode<3;mode++) {
            steps(dir,plan,mode);
            for (var fault:Channel36.Fault.values()) exercise(dir,plan,mode,fault,false,log);
            exercise(dir,plan,mode,Channel36.Fault.NONE,true,log);
        }
        Files.delete(dir);
        Files.writeString(Path.of(args[1]),log,StandardOpenOption.CREATE_NEW);
        System.out.println("REGION_CHECK 1440 24");
    }
}

import java.io.*;
import java.nio.file.*;
import java.nio.file.attribute.*;
import java.util.*;
import java.util.concurrent.*;
import net.neoforged.neoforge.common.IOUtilities;

/** Destructive variants run only on fresh throwaway files, never on the world. */
public final class Atomic46 {
    static byte[] a,b;

    static void write(Path file,byte[] bytes) throws IOException {
        IOUtilities.atomicWrite(file,out->out.write(bytes));
    }
    static String value(Path file) throws IOException {
        if (Files.notExists(file)) return "missing";
        byte[] bytes=Files.readAllBytes(file);
        return Arrays.equals(bytes,a)?"A":Arrays.equals(bytes,b)?"B":"unknown";
    }
    static void run(Path dir,String scenario,boolean skip) throws Exception {
        Path file=dir.resolve("data.dat");
        write(file,a);
        // BasicFileAttributes.fileKey() can be null on this JDK. Keep a witness link.
        Path first=Files.createLink(dir.resolve("witness"),file);
        if (scenario.equals("external")) {
            FileTime stamp=Files.getLastModifiedTime(file);
            Files.write(file,b,StandardOpenOption.WRITE,StandardOpenOption.TRUNCATE_EXISTING);
            Files.setLastModifiedTime(file,stamp);
            if (!stamp.equals(Files.getLastModifiedTime(file)) || !Files.isSameFile(first,file))
                throw new AssertionError("identity");
        }
        if (scenario.equals("deleted")) Files.delete(file);
        boolean denied=scenario.equals("readonly");
        if (denied) Files.setAttribute(file,"dos:readonly",true);
        boolean pending=scenario.equals("inflight");
        var gate=new CountDownLatch(1);
        var entered=new CountDownLatch(1);
        var order=new StringBuffer("A");
        var queue=Executors.newSingleThreadExecutor();
        String before=value(file),failure="none";
        try {
            Future<Void> prior=null;
            if (pending) {
                prior=queue.submit(()->{
                    IOUtilities.atomicWrite(file,out->{
                        out.write(b);
                        entered.countDown();
                        try {
                            if (!gate.await(10,TimeUnit.SECONDS)) throw new IOException("gate timeout");
                        } catch (InterruptedException ex) { throw new IOException(ex); }
                    });
                    order.append("B");
                    return null;
                });
                if (!entered.await(10,TimeUnit.SECONDS)) throw new AssertionError("no writer");
                before=value(file);
            }
            // Freeze the unsound decision at submission. Keep the same FIFO and barrier.
            var done=queue.submit(()->{
                if (skip) { order.append("S"); return "none"; }
                try {
                    write(file,a);
                    order.append("A");
                    return "none";
                } catch (IOException ex) {
                    order.append("E");
                    return ex.getClass().getSimpleName();
                }
            });
            if (pending && (prior.isDone() || done.isDone())) throw new AssertionError("early return");
            gate.countDown();
            if (pending) prior.get(10,TimeUnit.SECONDS);
            failure=done.get(10,TimeUnit.SECONDS);
        } finally {
            gate.countDown();
            queue.shutdownNow();
            if (denied) Files.setAttribute(file,"dos:readonly",false);
        }
        boolean same=Files.exists(file) && Files.isSameFile(first,file);
        try (var files=Files.list(dir)) {
            long residue=files.filter(p->p.toString().endsWith(".neoforge-tmp")).count();
            System.out.println(scenario+","+(skip?"skip":"host")+","+before+","+order+","+failure+","+
                               value(file)+","+same+","+residue);
        }
    }
    public static void main(String[] args) throws Exception {
        a=Files.readAllBytes(Path.of("a.gz"));
        b=Files.readAllBytes(Path.of("b.gz"));
        if (a.length!=b.length || Arrays.equals(a,b)) throw new AssertionError("size");
        System.out.println("scenario,path,before,order,error,after,same_file,no_cleanup");
        for (String name:List.of("unchanged","deleted","external","readonly","inflight"))
            for (boolean skip:new boolean[]{false,true})
                run(Files.createTempDirectory(Path.of("."),"case-"),name,skip);
    }
}

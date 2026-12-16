import java.io.*;
import java.nio.*;
import java.nio.file.*;
import java.util.*;

/** Synthetic repeats of the real edits. Never mutate a previously committed value. */
final class Trace38 {
    final Path original;
    final byte[] base;
    final Wal37.Edit[][] input=new Wal37.Edit[12][40];
    final int distinct;
    final int rawBytes;
    final int key;

    Trace38(Path fixture,int fork,int distinct) throws IOException {
        this.distinct=distinct;
        key=distinct==480?0:40*((fork*5)%12);
        original=fixture.resolve("before");
        base=Files.readAllBytes(original);
        var fields=Files.readAllLines(fixture.resolve("fields.csv"));
        var old=new Wal37.State(base);
        int size=0;
        for (int i=0;i<480;i++) {
            var row=fields.get(1+(key+i%distinct)%480).split(",");
            int slot=Integer.parseInt(row[1]);
            int count=Integer.parseInt(row[4]),last=Integer.parseInt(row[5]);
            byte[] raw=old.get(slot).clone();
            var buf=ByteBuffer.wrap(raw);
            int value=buf.getInt(count)+1+i/distinct;
            Wal37.require(value>0 && value<=64 && buf.getLong(last)<261,"fixture fields");
            buf.putInt(count,value).putLong(last,261+i/40);
            input[i/40][i%40]=new Wal37.Edit(slot,raw);
            size+=raw.length;
        }
        rawBytes=size;
    }

    void checkFrames(Wal37.Recovery r,int end) throws IOException {
        Wal37.require(r.groups().size()==end,"prefix length");
        for (int t=0;t<end;t++) {
            var group=r.groups().get(t);
            Wal37.require(group.length==40,"width");
            for (int i=0;i<40;i++) {
                var expected=input[t][i];
                Wal37.require(expected.slot()==group[i].slot() && Arrays.equals(expected.raw(),group[i].raw()),
                              "wrong intermediate version at "+t+","+i);
            }
        }
    }

    // Each call has only the immutable base and a truncated copy of the file from a timed window.
    void checkPrefixes(Path file) throws IOException {
        var log=Files.readAllBytes(file);
        int p=0;
        for (int t=1;t<=12;t++) {
            p+=ByteBuffer.wrap(log).getInt(p+4);
            var r=Wal37.recover(base,Arrays.copyOf(log,p),t);
            Wal37.require(r.consumed()==p,"incomplete prefix");
            checkFrames(r,t);
        }
        Wal37.require(p==log.length,"suffix");
    }

    // Slot locations and unused sectors can differ after folding. Check every live value, the
    // location table, untouched timestamps, and non-overlap, including slots absent from input.
    void checkRegion(byte[] bytes,int end,int lo,int hi) throws IOException {
        Wal37.require(bytes.length%4096==0,"alignment");
        var actual=new Wal37.State(bytes);
        var a=ByteBuffer.wrap(bytes);
        var b=ByteBuffer.wrap(base);
        var occupied=new BitSet();
        occupied.set(0,2);
        var wanted=new byte[1024][];
        for (int t=0;t<end;t++) for (var e:input[t]) wanted[e.slot()]=e.raw();
        for (int k=0;k<1024;k++) {
            int loc=a.getInt(k*4),stamp=a.getInt(4096+k*4);
            if (wanted[k]==null) {
                Wal37.require(loc==b.getInt(k*4) && stamp==b.getInt(4096+k*4),"untouched metadata");
                if (loc==0) continue;
            } else Wal37.require(stamp>=lo && stamp<=hi,"updated timestamp");
            int first=loc>>>8,stop=first+(loc&255);
            int overlap=occupied.nextSetBit(first);
            Wal37.require(stop>first && stop<=bytes.length/4096 && (overlap<0 || overlap>=stop),"sector layout");
            occupied.set(first,stop);
            if (wanted[k]==null) {
                int limit=Math.min(base.length,stop*4096);
                Wal37.require(Arrays.equals(bytes,first*4096,limit,base,first*4096,limit),"changed neighbor");
            } else Wal37.require(Arrays.equals(actual.get(k),wanted[k]),"wrong saved version "+k);
        }
    }
}

import java.io.*;
import java.util.*;
import java.util.concurrent.*;

final class SpecCheck {
    static void check(boolean ok) {
        if (!ok) throw new AssertionError("contract");
    }

    static Wal37.Edit edit(int slot,int value) {
        return new Wal37.Edit(slot,new byte[]{(byte)value});
    }

    static void send(Spec39 p,int t,Wal37.Edit... group) {
        p.commit(t,group,null); // Only eager jobs in these fault tests.
    }

    public static void main(String[] args) throws Exception {
        var entered=new CountDownLatch(1);
        var go=new CountDownLatch(1);
        var p=new Spec39(1,Spec39.LIMIT,raw->{
            entered.countDown();
            try {
                if (!go.await(10,TimeUnit.SECONDS)) throw new AssertionError("gate");
            } catch (InterruptedException e) { throw new IOException(e); }
            return Replay37.Anvil.pack(raw);
        });
        try (p) {
            try {
                send(p,1,edit(0,1),edit(1,1));
                check(entered.await(10,TimeUnit.SECONDS));
                send(p,2,edit(0,2),edit(1,2));
                for (int k=2;k<66;k++) send(p,3,edit(k,3));
            } finally { go.countDown(); }
        }
        check(p.highJobs==64 && p.events.get(0).outcome==Spec39.STALE
              && p.events.get(1).outcome==Spec39.CANCELLED);
        for (int k=0;k<66;k++) {
            var e=edit(k,k<2?2:3);
            var b=p.take(e,k<2?2:3);
            if (k<63) check(b!=null && b.equals(Replay37.Anvil.pack(e.raw())));
            else check(b==null);
        }
        check(p.entries==0 && p.retained==0 && p.events.stream().filter(x->x.outcome==Spec39.REFUSED).count()==3);
        try { send(p,4,edit(1,1)); throw new AssertionError(); }
        catch (IllegalStateException expected) { }

        var q=new Spec39(1,Spec39.LIMIT,raw->{
            if (raw[0]==4) throw new IOException("injected pack failure");
            return Replay37.Anvil.pack(raw);
        });
        try (q) { send(q,1,edit(1,1),edit(2,2),edit(3,3),edit(4,4)); }
        q.live[3].packed.put(6,(byte)(q.live[3].packed.get(6)^1));
        check(q.take(edit(1,1),2)==null && q.take(edit(2,7),1)==null
              && q.take(edit(3,3),1)==null && q.take(edit(4,4),1)==null);
        check(q.events.stream().filter(x->x.outcome==Spec39.BAD).count()==3
              && q.events.get(3).outcome==Spec39.FAILED && q.retained==0);

        var r=new Spec39(1,513,Replay37.Anvil::pack);
        try (r) { send(r,1,edit(0,1)); }
        check(r.events.getFirst().outcome==Spec39.REFUSED && r.take(edit(0,1),1)==null);
        System.out.println("SPEC_OK running queued limit version input crc failure bytes sealed");
    }
}

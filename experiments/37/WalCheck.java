import java.io.*;
import java.nio.ByteBuffer;
import java.nio.file.*;
import java.util.*;
import net.minecraft.nbt.*;

final class WalCheck {
    static void check(boolean ok) {
        if (!ok) throw new AssertionError();
    }

    static CompoundTag item(CompoundTag tag) {
        var barrel=tag.getList("block_entities",10).getCompound(0);
        var stack=barrel.getList("Items",10).getCompound(0);
        check(barrel.getString("id").equals("minecraft:barrel")
                && stack.getString("id").equals("minecraft:copper_ingot"));
        return stack;
    }

    static CompoundTag tag(byte[] raw) throws IOException {
        return NbtIo.read(new DataInputStream(new ByteArrayInputStream(raw)));
    }

    static Wal37.Edit edit(Wal37.State s,int slot,int count) throws IOException {
        var root=tag(s.get(slot));
        item(root).putInt("count",count);
        var bytes=new ByteArrayOutputStream();
        NbtIo.write(root,new DataOutputStream(bytes));
        return new Wal37.Edit(slot,bytes.toByteArray());
    }

    interface Test { void attempt() throws IOException; }
    static void reject(Test test) {
        try { test.attempt(); throw new AssertionError("accepted invalid input"); }
        catch (IOException expected) { }
    }

    static byte[] join(byte[] a,byte[] b) {
        byte[] c=Arrays.copyOf(a,a.length+b.length);
        System.arraycopy(b,0,c,a.length,b.length);
        return c;
    }

    static void seal(byte[] frame) {
        int end=frame.length-Wal37.FOOTER;
        System.arraycopy(Wal37.hash(frame,0,end),0,frame,end,32);
    }

    public static void main(String[] args) throws Exception {
        Path out=Path.of(args[1]);
        byte[] base=Files.readAllBytes(Path.of(args[0],"before"));
        int x=256,y=291;
        var s=new Wal37.State(base);
        check(item(tag(s.get(x))).getInt("count")==1 && item(tag(s.get(y))).getInt("count")==4);
        var pair=new Wal37.Edit[]{edit(s,x,2),edit(s,y,3)};
        var first=Wal37.encode(s,pair,true);
        reject(()->Wal37.encode(s,new Wal37.Edit[]{pair[0],pair[0]},true));
        s.apply(pair,first.digest());
        var again=new Wal37.Edit[]{edit(s,x,3),edit(s,y,2)};
        var next=Wal37.encode(s,again,true);
        byte[] a=first.bytes(), b=next.bytes(), log=join(a,b);
        Files.write(out.resolve("move.wal"),log,StandardOpenOption.CREATE_NEW);
        var cuts=new StringBuilder("bytes,committed,consumed,left,right,missing_confirmed\n");
        for (int i=0;i<=log.length;i++) {
            int groups=i<a.length?0:i<log.length?1:2;
            byte[] prefix=Arrays.copyOf(log,i);
            var r=Wal37.recover(base,prefix,groups);
            int left=item(tag(r.state().get(x))).getInt("count");
            int right=item(tag(r.state().get(y))).getInt("count");
            check(r.groups().size()==groups && left==1+groups && right==4-groups);
            if (groups<2) reject(()->Wal37.recover(base,prefix,2));
            cuts.append(i+","+groups+","+r.consumed()+","+left+","+right+","+(2-groups)+"\n");
        }
        Files.writeString(out.resolve("cuts.csv"),cuts,StandardOpenOption.CREATE_NEW);
        for (int bit=0;bit<log.length*8;bit++) {
            var bad=log.clone();
            bad[bit>>3]^=(byte)(1<<(bit&7));
            reject(()->Wal37.recover(base,bad,0));
        }
        var other=base.clone();
        other[4096]^=1;
        reject(()->Wal37.recover(other,log,0));
        reject(()->Wal37.recover(base,join(a,a),0));
        reject(()->Wal37.recover(base,join(b,a),0));
        // Correct sequence, wrong predecessor. Digest recomputed to exercise structural checks.
        byte[] fork=b.clone();
        fork[48]^=1;
        seal(fork);
        reject(()->Wal37.recover(base,join(a,fork),0));
        for (int offset:new int[]{84,92,96,100,105}) {
            byte[] bad=a.clone();
            ByteBuffer.wrap(bad).putInt(offset,offset==105?x:Integer.MAX_VALUE);
            seal(bad);
            reject(()->Wal37.recover(base,bad,0));
        }
        var initial=new Wal37.State(base);
        byte[] original=initial.get(x);
        byte[] shifted=Arrays.copyOf(original,original.length+1);
        byte[] dense=new byte[original.length];
        byte[] fragmented=original.clone();
        for (int i=0;i<130;i+=2) fragmented[i]^=1;
        byte[] boundary=fragmented.clone();
        boundary[128]^=1;
        Arrays.fill(dense,(byte)7);
        for (byte[] value:new byte[][]{shifted,dense,fragmented,boundary,original}) {
            var patch=Wal37.encode(initial,new Wal37.Edit[]{new Wal37.Edit(x,value)},true);
            int mode=ByteBuffer.wrap(patch.bytes()).getInt(92);
            check(mode==(value==original?0:value==boundary?64:-1));
            var r=Wal37.recover(base,patch.bytes(),1);
            check(Arrays.equals(value,r.state().get(x)));
        }
        System.out.println("WAL_CHECK "+(log.length+1)+" "+(log.length*8)+" "+a.length+" "+b.length);
    }
}

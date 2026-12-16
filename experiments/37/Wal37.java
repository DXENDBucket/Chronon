import java.io.*;
import java.nio.*;
import java.security.*;
import java.util.*;
import java.util.zip.*;

/** Single immutable region, single writer, bounded research trace. No game or future layout dependency. */
final class Wal37 {
    static final int MAGIC=0x43570101, COMMIT=0x454e4421, HEADER=84, FOOTER=36;
    static final int MAX_RAW=1<<20, MAX_FRAME=64<<20, MAX_RUNS=64;

    static void require(boolean ok,String message) throws IOException {
        if (!ok) throw new IOException(message);
    }

    static byte[] hash(byte[] bytes,int start,int size) {
        try {
            var d=MessageDigest.getInstance("SHA-256");
            d.update(bytes,start,size);
            return d.digest();
        } catch (NoSuchAlgorithmException e) { throw new AssertionError(e); }
    }

    static byte[] inflate(byte[] bytes,int start,int length) throws IOException {
        try (var in=new InflaterInputStream(new ByteArrayInputStream(bytes,start,length))) {
            byte[] raw=in.readNBytes(MAX_RAW+1);
            require(raw.length>0 && raw.length<=MAX_RAW,"raw limit");
            return raw;
        }
    }

    static byte[] compress(byte[] raw) throws IOException {
        var buf=new ByteArrayOutputStream(8096);
        try (var zip=new DeflaterOutputStream(buf)) { zip.write(raw); }
        return buf.toByteArray();
    }

    record Edit(int slot,byte[] raw) {}

    static final class State {
        final byte[] base,id;
        final byte[][] latest=new byte[1024][];
        byte[] previous=new byte[32];
        int number;

        State(byte[] base) throws IOException {
            require(base.length>=8192,"region header");
            this.base=base;
            id=hash(base,0,base.length);
        }

        byte[] get(int slot) throws IOException {
            if (latest[slot]!=null) return latest[slot];
            var file=ByteBuffer.wrap(base);
            int ref=file.getInt(slot*4);
            long pos=(ref>>>8)*4096L;
            require(pos>=8192 && pos+5<=base.length,"missing slot");
            int n=file.getInt((int)pos);
            require(n>1 && n+4L<=(ref&255)*4096 && pos+n+4<=base.length
                    && base[(int)pos+4]==2,"only inline zlib");
            return latest[slot]=inflate(base,(int)pos+5,n-1);
        }

        // Commit the entire group only after successful force (writer) or full validation (reader).
        void apply(Edit[] edits,byte[] digest) {
            for (var e:edits) latest[e.slot]=e.raw;
            previous=digest;
            number++;
        }
    }

    // Coalesce adjacent differences. Use a full image for dense or resized values.
    static boolean patch(ByteArrayOutputStream bytes,byte[] old,byte[] raw) throws IOException {
        if (old.length!=raw.length) return false;
        var out=new DataOutputStream(bytes);
        int[] ranges=new int[2*MAX_RUNS];
        int runs=0,total=0;
        for (int pos=0;pos<raw.length;) {
            int offset=Arrays.mismatch(old,pos,old.length,raw,pos,raw.length);
            if (offset<0) break;
            int start=pos+offset;
            pos=start+1;
            while (pos<raw.length && old[pos]!=raw[pos]) pos++;
            total+=8+pos-start;
            if (runs==MAX_RUNS || total>raw.length/2) return false;
            ranges[runs*2]=start;
            ranges[runs*2+1]=pos-start;
            runs++;
        }
        out.writeInt(runs);
        for (int i=0;i<2*runs;i+=2) {
            out.writeInt(ranges[i]);
            out.writeInt(ranges[i+1]);
            out.write(raw,ranges[i],ranges[i+1]);
        }
        return true;
    }

    record Frame(byte[] bytes,byte[] digest) {}

    static Frame encode(State state,Edit[] edits,boolean delta) throws IOException {
        require(edits.length>0 && edits.length<=1024,"count");
        var bytes=new ByteArrayOutputStream();
        var out=new DataOutputStream(bytes);
        out.writeInt(MAGIC);
        out.writeLong(0);
        out.writeInt(state.number+1);
        out.write(state.id);
        out.write(state.previous);
        out.writeInt(edits.length);
        var seen=new BitSet(1024);
        for (var e:edits) {
            require(e.slot>=0 && e.slot<1024 && !seen.get(e.slot),"slot");
            seen.set(e.slot);
            require(e.raw.length>0 && e.raw.length<=MAX_RAW,"raw size");
            out.writeInt(e.slot);
            out.writeInt(e.raw.length);
            if (!delta || !patch(bytes,state.get(e.slot),e.raw)) {
                byte[] packed=compress(e.raw);
                out.writeInt(-1);
                out.writeInt(packed.length);
                out.write(packed);
            }
            require(bytes.size()+FOOTER<=MAX_FRAME,"frame limit");
        }
        out.write(new byte[32]);
        out.writeInt(COMMIT);
        byte[] frame=bytes.toByteArray();
        ByteBuffer.wrap(frame).putInt(4,frame.length).putInt(8,~frame.length);
        byte[] digest=hash(frame,0,frame.length-FOOTER);
        System.arraycopy(digest,0,frame,frame.length-FOOTER,32);
        return new Frame(frame,digest);
    }

    record Recovery(State state,List<Edit[]> groups,int consumed) {}

    // Never truncate or repair the input. An incomplete suffix is reported via consumed.
    static Recovery recover(byte[] base,byte[] log,int floor) throws IOException {
        State state=new State(base);
        List<Edit[]> groups=new ArrayList<>();
        int p=0;
        try {
            while (log.length-p>=12) {
                var in=ByteBuffer.wrap(log);
                in.position(p);
                int magic=in.getInt(),n=in.getInt(),inv=in.getInt();
                require(magic==MAGIC && n==~inv && n>=HEADER+FOOTER && n<=MAX_FRAME,"frame size");
                if (n>log.length-p) break;
                int end=p+n-FOOTER;
                byte[] digest=hash(log,p,n-FOOTER);
                require(Arrays.equals(log,end,end+32,digest,0,32) && in.getInt(end+32)==COMMIT,"checksum");
                in.limit(end);
                require(in.getInt()==state.number+1,"sequence");
                require(Arrays.equals(log,p+16,p+48,state.id,0,32)
                        && Arrays.equals(log,p+48,p+80,state.previous,0,32),"wrong base or predecessor");
                in.position(p+80);
                int count=in.getInt();
                require(count>0 && count<=1024,"edit count");
                Edit[] edits=new Edit[count];
                var seen=new BitSet(1024);
                for (int i=0;i<count;i++) {
                    int slot=in.getInt(),size=in.getInt(),runs=in.getInt();
                    require(slot>=0 && slot<1024 && !seen.get(slot),"duplicate or invalid slot");
                    seen.set(slot);
                    require(size>0 && size<=MAX_RAW,"invalid raw size");
                    byte[] raw;
                    if (runs==-1) {
                        int bytes=in.getInt();
                        require(bytes>0 && bytes<=in.remaining(),"full image");
                        raw=inflate(log,in.position(),bytes);
                        in.position(in.position()+bytes);
                        require(raw.length==size,"wrong size");
                    } else {
                        require(runs>=0 && runs<=MAX_RUNS,"run count");
                        raw=state.get(slot).clone();
                        require(raw.length==size,"base size");
                        int stop=0;
                        for (int j=0;j<runs;j++) {
                            int at=in.getInt(),len=in.getInt();
                            require(at>=stop && len>0 && at<=size-len,"invalid range");
                            in.get(raw,at,len);
                            stop=at+len;
                        }
                    }
                    edits[i]=new Edit(slot,raw);
                }
                require(!in.hasRemaining(),"extra bytes");
                state.apply(edits,digest);
                groups.add(edits);
                p+=n;
            }
        } catch (BufferUnderflowException e) { throw new IOException("short record",e); }
        require(state.number>=floor,"missing confirmed group");
        return new Recovery(state,groups,p);
    }
}

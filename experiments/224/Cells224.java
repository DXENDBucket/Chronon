package chronon.live;

import java.io.*;
import java.util.Arrays;

/** One bit per observation at an actual post-shuffle position. Isolated flat overworld only. */
public final class Cells224 {
    // x=-16..47, z=-16..15. Bounds include both distant factories and player starts.
    private static final byte[] live=new byte[2048], frames=new byte[768*2048];
    private static int current=-1;
    private static boolean invalid;

    public static void position(long packed) {
        int x=(int)packed+16,z=(int)(packed>>>32)+16;
        if(x<0 || x>=64 || z<0 || z>=32) {
            invalid=true;
            current=-1;
            return;
        }
        current=x+64*z;
        if(live[current]!=0) invalid=true;
        live[current]=1;
    }

    public static void mark(int id) {
        if(id<2 || id>5) return;
        int bit=1<<(id-1);
        if(current<0 || (live[current]&bit)!=0) invalid=true;
        else live[current]|=(byte)bit;
    }

    static void step(int index) {
        if(index>0) {
            if(invalid) throw new IllegalStateException("duplicate or out-of-range observation at "+index);
            System.arraycopy(live,0,frames,(index-1)*live.length,live.length);
        }
        Arrays.fill(live,(byte)0);
        current=-1;
        invalid=false;
        if(index==768) {
            try(var out=new FileOutputStream("cells.bin")) { out.write(frames); }
            catch(IOException e) { throw new UncheckedIOException(e); }
        }
    }
}

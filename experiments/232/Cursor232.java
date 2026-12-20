package chronon.live;

/** One server thread in the isolated, fixed 214 warehouse. Count only misses. */
public final class Cursor232 {
    public static int ordinal, misses;

    static void step(int index) {
        if(index==0) misses=0;
        if(index==768) System.out.println("CABLE232 misses "+misses);
    }
}

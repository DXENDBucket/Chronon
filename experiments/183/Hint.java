package chronon.live;

/** Four actual occupancy results. Changes query order only, never decides admission. */
final class Hint {
    private int bits;
    boolean checkEmpty() {
        // If the last four probes alternate, predict a flip. Otherwise predict persistence.
        return (bits==5 || bits==10) ? (bits&1)!=0 : (bits&1)==0;
    }
    void observe(boolean occupied) { bits=((bits<<1)|(occupied?1:0))&15; }
}

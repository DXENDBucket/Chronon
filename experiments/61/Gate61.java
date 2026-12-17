package research.line;

/** Counters are read at the end of every tick, including warmup. Label Q aliases P here. */
public final class Gate61 {
    public static int mode, hits, skipped;
    public static void select(char label) {
        mode=switch(label) {
            case 'P','Q' -> 0;
            case 'B' -> 1;
            case 'C' -> 2;
            default -> throw new IllegalArgumentException("unknown variant");
        };
        hits=skipped=0;
    }
    private Gate61() {}
}

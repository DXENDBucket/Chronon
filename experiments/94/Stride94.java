package research.line;

import net.minecraft.core.BlockPos;

/** Only the isolated single-threaded benchmark has no nested machine or hopper ticks. */
public final class Stride94 {
    public static final long[] totals=new long[9];
    private static boolean sample;
    private static long begin,nested;
    private static int group;
    public static void reset(int step) {
        java.util.Arrays.fill(totals,0);
        group=(step/8+step%8*19)&63;
    }
    public static void start(BlockPos p) {
        if (!Bench49.active) { sample=false; return; }
        sample=(((p.getX()>>1)+17*(p.getZ()>>1)+13*((p.getY()-5)/5))&63)==group;
        if (sample) {
            long clock=System.nanoTime();
            totals[8]+=System.nanoTime()-clock;
            begin=System.nanoTime();
        }
    }
    public static void end(int index) {
        if (sample) {
            totals[index]+=System.nanoTime()-begin;
            totals[4+index]++;
            sample=false;
        }
    }
    public static void enter() { if (sample) nested=System.nanoTime(); }
    public static void leave(int index) {
        if (sample) {
            totals[index]+=System.nanoTime()-nested;
            totals[4+index]++;
        }
    }
}

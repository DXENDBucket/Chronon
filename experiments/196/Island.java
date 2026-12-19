package chronon.live;

import java.util.Arrays;

/**
 * Only constructed in the pinned, always loaded trial with no incoming
 * inventory aliases, power sources, events or structure changes. Never
 * retain a BlockEntity, Container or stack. Unknown effects revoke all
 * three proofs before a subsequent read (outputs are in Trial).
 */
final class Island {
    private static final byte COLD=0, EMPTY=1, LAST=2;
    private final byte[] input=new byte[Trial.SIZE];
    private final byte[] power=new byte[Trial.SIZE];
    long reuse,signals,clear;

    void resetCounters() { reuse=signals=clear=0; }

    void revoke() {
        Arrays.fill(input,COLD);
        Arrays.fill(power,COLD);
        clear++;
    }

    boolean redstone(Adapter game,Adapter.Port p,int i) {
        if(power[i]==COLD) power[i]=(byte)(game.hold(p)?2:1);
        else signals++;
        return power[i]==2;
    }

    // Called only after an actual successful, reread, unit write to slot 26.
    void deposited(int i) {
        if(input[i]==EMPTY) input[i]=LAST;
        else input[i]=COLD;
    }

    int first(int i) {
        if(input[i]==COLD) return 0;
        reuse++;
        return input[i]==EMPTY ? 27 : 26;
    }

    void empty(int i) { input[i]=EMPTY; }
}

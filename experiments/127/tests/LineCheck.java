package example;

import java.util.SplittableRandom;

public final class LineCheck {
    private static int checked,wrong;
    private static long check(long work,long occupied,long enabled) {
        long expected=0;
        for (int i=0;i<8;i++) {
            int n=4*i;
            long v=work>>>n&15;
            if ((occupied>>>n&1)==0) v=0;
            else if ((enabled>>>n&1)!=0 && v<8) v++;
            expected|=v<<n;
        }
        long actual=LineModule.advance(work,occupied,enabled);
        if (actual!=expected) throw new AssertionError(work+" "+occupied+" "+enabled);
        if (((work&(occupied*15))+(occupied&enabled))!=expected) wrong++;
        checked++;
        return actual;
    }

    public static void main(String[] args) {
        for (int lane=0;lane<7;lane++) {
            int s=lane*4;
            for (int a=0;a<=8;a++) for (int b=0;b<=8;b++) for (int mask=0;mask<16;mask++) {
                long pair=(a+16L*b)<<s;
                long occupied=((mask&1)+16L*((mask>>>1)&1))<<s;
                long enabled=(((mask>>>2)&1)+16L*(mask>>>3))<<s;
                check(pair,occupied,enabled);
            }
        }
        var random=new SplittableRandom(127);
        for (int j=0;j<100000;j++) {
            long word=0;
            for (int i=0;i<8;i++) word|=(long)random.nextInt(9)<<(4*i);
            check(word,random.nextLong()&0x11111111L,random.nextLong()&0x11111111L);
        }
        if (wrong==0) throw new AssertionError("negative control");
        System.out.println("checked="+checked+" negative="+wrong);
    }
}

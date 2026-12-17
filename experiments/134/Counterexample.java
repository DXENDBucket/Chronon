package research;

import chronon.host.*;
import java.util.Arrays;
import line.Engine;

/** Run the real 131 producer with memory ports. No command storage or game host needed. */
public final class Counterexample implements Gate,Ports {
    private final int[] a=new int[8],b=new int[8];
    private Frame retained;
    private int seen,prior;

    public int beforeMask() { return 2; }
    public int afterMask() { return 0; }
    public void install(World w) {}
    public void endTick(World w,long t) {}
    public boolean before(Frame f,int i) {
        if (i!=1) throw new AssertionError("order");
        retained=f;
        seen=f.progress(2);
        prior=f.output(0);
        return seen==6 && prior==1;
    }
    public void after(Frame f,int i) { throw new AssertionError(); }
    public int input(int i) { return a[i]; }
    public int output(int i) { return b[i]; }
    public boolean powered(int i) { return true; }
    public void replaceInput(int i,int n) { a[i]=n; }
    public void replaceOutput(int i,int n) { b[i]=n; }
    public void swapReserve(int i,boolean blocked) { throw new AssertionError(); }

    private void one(char policy) {
        Arrays.fill(a,1);
        Arrays.fill(b,0);
        Engine e=new Engine(this,policy,0x677);
        e.tick(this);
        if (seen!=(policy=='X'?7:6) || prior!=1 || e.canceled!=(policy=='X'?0:2) ||
                e.made!=(policy=='X'?3:1)) throw new AssertionError("witness");
        try { retained.progress(2); throw new AssertionError("retained frame"); }
        catch (IllegalStateException expected) {}
        System.out.printf("%c prev=%d next=%d cancel=%d made=%d expired=1%n",policy,prior,seen,e.canceled,e.made);
    }
    public static void main(String[] args) {
        for (char policy:new char[]{'P','C','X'}) new Counterexample().one(policy);
    }
}

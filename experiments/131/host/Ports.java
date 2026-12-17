package chronon.host;

/** Trusted single-owner eight-lane inventory for the duration of one endTick. */
public interface Ports {
    int input(int lane);
    int output(int lane);
    boolean powered(int lane);
    void replaceInput(int lane,int count);
    void replaceOutput(int lane,int count);
    void swapReserve(int lane,boolean blocked);
}

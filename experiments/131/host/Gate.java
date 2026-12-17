package chronon.host;

/** Frozen subscriptions on the server thread. Only this callback may use the supplied frame. */
public interface Gate extends TickModule {
    int beforeMask();
    int afterMask();
    boolean before(Frame f,int lane);
    void after(Frame f,int lane);
    interface Frame {
        int progress(int lane);
        int input(int lane);
        int output(int lane);
        void transfer(int from,int to);
        void block(int lane,boolean blocked);
    }
}

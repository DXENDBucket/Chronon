package chronon.live;

/** API 9. Deterministic, trusted declarations. Only the adapter can touch world objects. */
public interface Module {
    void install(Plan plan);
    interface Gate { boolean veto(int port,boolean powered); }
    interface Observer { void after(int port,long tick,int line,int before,int sent,int taken,int after); }
    interface Link {
        // 1 input, 2 output. Called once per physically open, non-vetoed port.
        int permissions(int mode,boolean local,boolean connected);
    }
    interface Select { int kind(int filter,int stone,int slate); }
    // Each draw is atomic. Pick 0 none, 1 primary or 2 backup.
    interface Source { int pick(int cost,int primary,int backup); }
    // Select new work only. 0 wait, 1 stone or 2 slate.
    interface Recipe { int pick(int mode,int stone,int slate); }
    interface Plan {
        void dynamo(Source source);
        void sequencer(Recipe recipe);
        void warehouse(Select select);
        void trunk(String conductor,String auxiliaryFuel,Link link);
        void kiln(String raw,String fuel,String fired);
        void mill(String fired,String product);
        void interlock(Gate callback);
        void observe(Observer callback);
        void port(int x,int y,int z);
    }
}

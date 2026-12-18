package chronon.live;

/** API 4. Deterministic, trusted declarations. Only the adapter can touch world objects. */
public interface Module {
    void install(Plan plan);
    interface Gate { boolean veto(int port,boolean powered); }
    interface Observer { void after(int port,long tick,int line,int before,int sent,int taken,int after); }
    interface Plan {
        void press(String input,String output,int period);
        void interlock(Gate callback);
        void observe(Observer callback);
        void port(int x,int y,int z);
    }
}

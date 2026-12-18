package chronon.live;

/** API 2. Providers declare their work before the first tick. Server thread only. */
public interface Module {
    void install(Plan plan);
    interface Clock { boolean due(long gameTime); }
    interface Gate { boolean veto(int cell,boolean powered); }
    interface Observer { void after(int cell,long time,int before,int output,boolean cancelled); }
    interface Plan {
        void press(int x,int y,int z,Clock clock);
        void interlock(Gate gate);
        void observe(Observer observer);
    }
}

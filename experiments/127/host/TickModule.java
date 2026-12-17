package chronon.host;

/** Test SPI for trusted modules on the dedicated server thread. */
public interface TickModule {
    void install(World world);
    void endTick(World world,long gameTime);
}

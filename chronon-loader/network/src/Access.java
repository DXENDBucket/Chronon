package chronon.live;

/** No world references cross a transaction. The signed game package is visible via the parent. */
public interface Access {
    boolean cable(Object level,int x,int y,int z,Object expected);
    Object resolve(Object level,Object address);
    Object dispatcher(Object server);
    long time(Object level);
    String state(Object level,Object[] corners,Object center,Object in,Object out,Object gold);
    boolean allowed(Object box);
    boolean vacant(Object box);
    int count(Object box,int slot,Object expected);
    int ingredient(Object box,int slot,Object[] raw);
    void write(Object box,int slot,Object kind,int value);
    void publish(Object storage,Object resource,int[] ledger,int[] docks);

    static Access create() throws ReflectiveOperationException {
        class Bridge extends ClassLoader {
            Bridge() { super(Access.class.getClassLoader()); }
            Class<?> link(byte[] bytes) { return defineClass("MappedAccess",bytes,0,bytes.length); }
        }
        try(var stream=Access.class.getResourceAsStream("/MappedAccess.class")) {
            return (Access)new Bridge().link(stream.readAllBytes()).getConstructor().newInstance();
        } catch(java.io.IOException e) { throw new IllegalStateException(e); }
    }
}

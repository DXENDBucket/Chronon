package chronon.live;

/** The concrete reader is compiled with the official 1.21.1 names, in the same
 * unnamed package as the mapped server types. Bind it once at server startup. */
public interface Reader {
    int units(Object level, Object position, Object item);

    static Reader create() throws ReflectiveOperationException {
        // The official jar signs its unnamed package. Keep our own class in
        // a separate loader with public access to the unmodified game types.
        class Bridge extends ClassLoader {
            Bridge() { super(Reader.class.getClassLoader()); }
            Class<?> link(byte[] bytes) {
                return defineClass("BarrelReader",bytes,0,bytes.length);
            }
        }
        try (var stream=Reader.class.getResourceAsStream("/BarrelReader.class")) {
            return (Reader)new Bridge().link(stream.readAllBytes()).getConstructor().newInstance();
        } catch (java.io.IOException e) {
            throw new IllegalStateException("reader binding",e);
        }
    }
}

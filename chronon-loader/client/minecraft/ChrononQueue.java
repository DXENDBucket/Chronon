import com.mojang.blaze3d.systems.RenderSystem;

/** Run once, on Minecraft's render thread, when finishInitialization drains its queue. */
public final class ChrononQueue implements ezt {
    public static void enqueue() {
        RenderSystem.recordRenderCall(new ChrononQueue());
    }
    @Override public void execute() {
        try {
            ChrononOverlay.attach();
        } catch(ReflectiveOperationException | LinkageError | RuntimeException ex) {
            System.err.println("Chronon display unavailable, retaining vanilla overlay: "+ex);
        }
    }
}

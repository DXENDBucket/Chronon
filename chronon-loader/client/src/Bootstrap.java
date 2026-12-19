package dev.chronon.client;

import java.lang.reflect.InvocationTargetException;

/** Keep the launcher's original game arguments and let Minecraft own its GLFW window. */
public final class Bootstrap {
    public static void main(String[] args) throws Throwable {
        System.out.println("Chronon client Demo "+Glass.DEMO+" / 1.21.1");
        if(!Boolean.getBoolean("chronon.noSplash") || !Boolean.getBoolean("chronon.noWorkshop")) {
            try {
                Class.forName("dev.chronon.client.ChrononQueue").getMethod("enqueue").invoke(null);
            } catch(ReflectiveOperationException | LinkageError | RuntimeException ex) {
                System.err.println("Chronon display unavailable, using vanilla loading screen: "+ex);
            }
        }
        try {
            Class.forName("net.minecraft.client.main.Main").getMethod("main",String[].class)
                .invoke(null,(Object)args);
        } catch(InvocationTargetException ex) {
            throw ex.getCause();
        }
    }
}

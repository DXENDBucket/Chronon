package dev.chronon.client;

import java.awt.*;
import java.lang.reflect.InvocationTargetException;
import javax.swing.*;

/** Launcher entry point. Never inspect session arguments or change the game directory. */
public final class Bootstrap {
    private static void splash() {
        var window=new JWindow();
        window.setFocusableWindowState(false);
        window.setContentPane(new Hourglass("MINECRAFT  1.21.1    /    DEMO 9    /    STARTING"));
        window.pack();
        window.setLocationRelativeTo(null);
        window.setVisible(true);
        System.out.println("Chronon client Demo 9 splash ready");
        var close=new Timer(4800,e->window.dispose());
        close.setRepeats(false);
        close.start();
    }
    public static void main(String[] args) throws Throwable {
        System.out.println("Chronon client Demo 9 / 1.21.1");
        if(!GraphicsEnvironment.isHeadless() && !Boolean.getBoolean("chronon.noSplash"))
            EventQueue.invokeLater(Bootstrap::splash);
        try {
            Class.forName("net.minecraft.client.main.Main").getMethod("main",String[].class)
                .invoke(null,(Object)args);
        } catch(InvocationTargetException ex) {
            throw ex.getCause();
        }
    }
}

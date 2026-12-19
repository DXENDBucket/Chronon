package dev.chronon.client;

import java.awt.*;
import java.awt.image.BufferedImage;
import javax.swing.*;

/** Only the installer uses Swing. The game draws Glass inside its own loading overlay. */
final class Hourglass extends JPanel {
    static final Color INK=new Color(8,8,8), PAPER=new Color(244,244,241);
    private static final Font LABEL=new Font(Font.MONOSPACED,Font.PLAIN,12);
    private final Timer animation=new Timer(16,e->repaint(0,0,getHeight(),getHeight()));
    private long epoch;
    private final String line;
    private final Glass glass=new Glass(380,380);

    Hourglass(String line) {
        this.line=line;
        setPreferredSize(new Dimension(648,190));
    }
    @Override public void addNotify() {
        super.addNotify();
        epoch=System.nanoTime();
        if(!Boolean.getBoolean("chronon.still")) animation.start();
    }
    @Override public void removeNotify() { animation.stop(); super.removeNotify(); }

    static BufferedImage icon() { return new Glass(96,96).frame(0,-1,true); }
    @Override protected void paintComponent(Graphics raw) {
        var g=(Graphics2D)raw.create();
        int h=getHeight();
        g.setColor(INK); g.fillRect(0,0,getWidth(),h);
        g.setRenderingHint(RenderingHints.KEY_INTERPOLATION,RenderingHints.VALUE_INTERPOLATION_BILINEAR);
        boolean still=!animation.isRunning();
        g.drawImage(glass.frame((System.nanoTime()-epoch)/1e9,-1,still),0,0,h,h,null);
        g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING,RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
        g.setColor(new Color(54,55,59)); g.fillRect(h,30,1,h-60);
        g.setFont(LABEL); g.setColor(new Color(171,173,181));
        g.drawString("C H R O N O N    /    L O A D E R",218,48);
        g.drawString(Glass.DEMO,getWidth()-44,48);
        g.setColor(PAPER);
        g.setFont(new Font(Font.SANS_SERIF,Font.BOLD,48));
        g.drawString("Chronon",215,109);
        g.setFont(LABEL.deriveFont(14f)); g.drawString(line,218,149);
        g.dispose();
    }
}

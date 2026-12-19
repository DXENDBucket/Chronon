package dev.chronon.client;

import java.awt.*;
import java.awt.geom.*;
import java.awt.image.BufferedImage;
import javax.swing.*;

/** Draw the two halves of the project's hourglass, including a short trail at each turn. */
final class Hourglass extends JPanel {
    static final Color INK=new Color(12,13,15), PAPER=new Color(244,244,241);
    private static final Font LABEL=new Font(Font.MONOSPACED,Font.PLAIN,12);
    private static final Path2D HALF=new Path2D.Double();
    static {
        HALF.moveTo(0,-231); HALF.lineTo(174,-150); HALF.lineTo(0,-69); HALF.lineTo(-174,-150);
        HALF.closePath();
        HALF.moveTo(-134,-117); HALF.lineTo(0,-55); HALF.lineTo(134,-117);
        int[] edge={134,-82,94,-82,94,-56,56,-56,56,-30,-56,-30,-56,-56,-94,-56,-94,-82,-134,-82};
        for(int i=0;i<edge.length;i+=2) HALF.lineTo(edge[i],edge[i+1]);
        HALF.closePath();
    }
    private final long epoch=System.nanoTime();
    private final Timer animation=new Timer(30,e->repaint());
    private final String line;

    Hourglass(String line) {
        this.line=line;
        setPreferredSize(new Dimension(648,190));
    }
    @Override public void addNotify() {
        super.addNotify();
        if(!Boolean.getBoolean("chronon.still")) animation.start();
    }
    @Override public void removeNotify() { animation.stop(); super.removeNotify(); }

    private static void mark(Graphics2D g,double x,double y,double scale,double turn) {
        var before=g.getTransform();
        g.translate(x,y);
        g.scale(scale,scale);
        g.rotate(turn);
        g.fill(HALF);
        g.rotate(Math.PI);
        g.fill(HALF);
        g.fillRect(-12,-12,24,24);
        g.setTransform(before);
    }
    static BufferedImage icon() {
        var img=new BufferedImage(96,96,BufferedImage.TYPE_INT_ARGB);
        var g=img.createGraphics();
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING,RenderingHints.VALUE_ANTIALIAS_ON);
        g.setColor(INK); g.fillRoundRect(0,0,96,96,19,19);
        g.setColor(PAPER); mark(g,48,48,.17,0); g.dispose();
        return img;
    }
    @Override protected void paintComponent(Graphics raw) {
        var g=(Graphics2D)raw.create();
        int w=getWidth(),h=getHeight();
        g.setColor(INK); g.fillRect(0,0,w,h);
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING,RenderingHints.VALUE_ANTIALIAS_ON);
        g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING,RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
        double t=animation.isRunning()?(System.nanoTime()-epoch)/1e9:0;
        g.setColor(new Color(35,36,39));
        for(int i=0;i<h;i+=5) g.fillRect(0,i,180,1);
        g.setColor(new Color(54,55,59));
        g.fillRect(0,h-(int)(t*76%h),147,2);
        g.fillRect(180,30,1,h-60);
        for(int i=4;i>=0;i--) {
            double u=Math.clamp(((t-.038*i+2.4)%2.4-1.25)/.84,0,1);
            g.setColor(i==0?PAPER:new Color(255,255,255,33-i*5));
            mark(g,90,h/2.,.274,Math.PI*u*u*(3-2*u));
        }
        g.setFont(LABEL); g.setColor(new Color(171,173,181));
        g.drawString("C H R O N O N    /    L O A D E R                          09",212,48);
        g.setColor(PAPER);
        g.setFont(new Font(Font.SANS_SERIF,Font.BOLD,48));
        g.drawString("Chronon",209,109);
        g.setFont(LABEL.deriveFont(14f)); g.drawString(line,212,149);
        g.dispose();
    }
}

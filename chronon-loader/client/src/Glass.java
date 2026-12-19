package dev.chronon.client;

import java.awt.*;
import java.awt.geom.*;
import java.awt.image.*;

/** The 640-unit composition from docs/identity/hourglass.html. One renderer per surface. */
public final class Glass {
    static final String DEMO="10";
    private static final int[][] SHAPES={
        {0,-231,174,-150,0,-69,-174,-150},
        {-134,-117,0,-55,134,-117,134,-82,94,-82,94,-56,56,-56,56,-30,-56,-30,-56,-56,-94,-56,-94,-82,-134,-82}
    };
    private static final Color[] GRAY=new Color[256];
    static { for(int i=0;i<256;i++) GRAY[i]=new Color(i,i,i); }
    private static final Font SMALL=new Font(Font.MONOSPACED,Font.PLAIN,15);
    private static final Font BRAND=new Font(Font.SANS_SERIF,Font.BOLD,16);
    private final BufferedImage source,image;
    private final int[] src,out;
    private final int w,h;
    private final double scale,wide;
    private final double[] xy=new double[26];
    private final Path2D.Double path=new Path2D.Double();
    private int tick;

    public Glass(int width,int height) {
        w=width;
        h=height;
        scale=Math.min(w,h)/640.;
        wide=w/scale;
        source=new BufferedImage(w,h,BufferedImage.TYPE_INT_ARGB);
        image=new BufferedImage(w,h,BufferedImage.TYPE_INT_ARGB);
        src=((DataBufferInt)source.getRaster().getDataBuffer()).getData();
        out=((DataBufferInt)image.getRaster().getDataBuffer()).getData();
    }

    private static double fract(double t) { return t-Math.floor(t); }
    private static double clamp(double x) { return Math.clamp(x,0.,1.); }
    private static double ramp(double x,double a,double b) {
        double v=clamp((x-a)/(b-a));
        return v*v*(3-2*v);
    }
    private double hash(int i,int j) {
        return fract(Math.sin((i+tick*271)*127.1+j*311.7+43.1)*43758.5453123);
    }
    private static double drive(double v) { return v*v*v*(v*(v*6-15)+10); }
    private static double angle(double t) {
        double v=clamp((fract(t)-.215)/.545);
        return Math.PI*(Math.floor(t)+drive(v)-.026*Math.sin(2*Math.PI*v)*Math.sin(Math.PI*v));
    }
    private void mark(Graphics2D g,double t,boolean echo) {
        double u=fract(t),v=clamp((u-.215)/.545),turn=Math.sin(Math.PI*drive(v));
        double tilt=.51*turn,pitch=.18*turn*Math.sin(2*Math.PI*v),k=1-.07*turn;
        double X=Math.cos(tilt),Z=Math.sin(tilt),Y=Math.cos(pitch),P=Math.sin(pitch);
        double bx=-23*Z*Y,by=-23*P;
        var before=g.getTransform();
        g.translate(wide/2,h/scale/2);
        g.rotate(angle(t));
        var center=g.getTransform();
        g.scale(k,k);
        if(!echo && turn>0) g.setStroke(new BasicStroke((float)(turn*4),BasicStroke.CAP_BUTT,BasicStroke.JOIN_ROUND));
        for(int sign=1;sign>=-1;sign-=2) for(int[] shape:SHAPES) {
            for(int i=0;i<shape.length;i+=2) {
                xy[i]=sign*(shape[i]*X-Z*shape[i+1]*P);
                xy[i+1]=sign*shape[i+1]*Y;
            }
            if(!echo && turn>.005) for(int i=0;i<shape.length;i+=2) {
                int j=(i+2)%shape.length;
                double x=xy[i],y=xy[i+1],dx=xy[j]-x,dy=xy[j+1]-y;
                if(dx*by-dy*bx>=0) continue;
                path.reset();
                path.moveTo(x,y); path.lineTo(xy[j],xy[j+1]);
                path.lineTo(xy[j]+bx,xy[j+1]+by); path.lineTo(x+bx,y+by); path.closePath();
                g.setColor(GRAY[(int)Math.round(68+70*Math.abs(dx)/Math.hypot(dx,dy))]); g.fill(path);
            }
            path.reset();
            path.moveTo(xy[0],xy[1]);
            for(int i=2;i<shape.length;i+=2) path.lineTo(xy[i],xy[i+1]);
            path.closePath();
            if(!echo && turn>.005) { g.setColor(GRAY[9]); g.draw(path); }
            g.setColor(GRAY[echo?221:249]); g.fill(path);
        }
        if(!echo) {
            double fall=u<.5?2*ramp(u,-.25,.25)-1:1-2*ramp(u,.75,1.25);
            g.setTransform(center);
            g.translate(0,16*fall*(1-turn)*(t>=1?-1:1));
            g.setColor(Color.WHITE); g.fillRect(-12,-12,24,24);
        }
        g.setTransform(before);
    }

    private int px(double x) { return (int)Math.round(x*scale); }
    private void invert(double x,double y,double width,double height) {
        int x0=Math.max(0,px(x)),x1=Math.min(w,px(x+width));
        int y0=Math.max(0,px(y)),y1=Math.min(h,px(y+height));
        for(int r=y0;r<y1;r++)
            for(int i=r*w+x0,end=r*w+x1;i<end;i++) out[i]^=0xffffff;
    }
    private void shift(double y,double height,double dx) {
        int off=px(dx);
        if(off==0) return;
        for(int row=Math.max(0,px(y));row<Math.min(h,px(y+height));row++) {
            int a=row*w;
            System.arraycopy(src,a+Math.max(0,-off),out,a+Math.max(0,off),w-Math.abs(off));
            java.util.Arrays.fill(out,off<0?a+w+off:a,off<0?a+w:a+off,0xff080808);
        }
    }

    private void interference(double u,double energy) {
        double tall=h/scale;
        for(int i=0;i<12;i++) {
            if(hash(i,17)>.22+energy*.78) continue;
            shift(Math.floor(hash(i,19)*(tall-10)),Math.floor(1+Math.pow(hash(i,20),2)*(3+energy*16)),
                  (hash(i,18)-.5)*(15+energy*138));
        }
        // The inversion front moves up through both the extrusion and the background.
        double edge=tall*(1-ramp(u,.305,.755));
        invert(0,edge,wide,tall-edge);
        if(edge>0 && edge<tall) for(int i=0;i<11;i++) {
            double y=edge+(hash(i,23)-.5)*148;
            invert(Math.round((hash(i,26)*200-120)*wide/640),y,
                   (400+hash(i,25)*360)*wide/640,1+Math.pow(hash(i,24),2)*10);
        }
        for(int i=0;i<9;i++) {
            if(hash(i,38)>.21+energy*.73) continue;
            invert(hash(i,37)*(wide-40)-30,hash(i,36)*(tall-15),
                   12+Math.pow(hash(i,33),2)*(155+energy*250),.9+Math.pow(hash(i,35),3)*(2+8*energy));
        }
        int phase=tick%30;
        if(phase==5 || phase==6 || phase==22 || phase==23) {
            double y=tall/2+(phase<10?-183:169);
            invert(0,y,wide,2); invert(0,y+5,wide*406/640,3);
            invert(wide*496/640,y+6,wide*144/640,1);
            invert((418+hash(4,85)*60)*wide/640,y-4,wide*107/640,5);
        }
    }

    /** A negative progress selects the square installer mark without the in-game labels. */
    public BufferedImage frame(double seconds,float progress,boolean still) {
        double t=still?0:fract(seconds/4.8)*2,u=fract(t);
        double energy=ramp(u,.25,.49)*(1-ramp(u,.57,.83));
        tick=(int)Math.round(t*30)%60;
        var g=source.createGraphics();
        g.setColor(GRAY[8]); g.fillRect(0,0,w,h);
        g.scale(scale,scale);
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING,RenderingHints.VALUE_ANTIALIAS_ON);
        if(!still) {
            for(int i=0;i<37;i++) {
                int y=(int)(hash(i,0)*h/scale/2)*2;
                int width=4+(int)(Math.pow(hash(i,1),3)*(60+160*energy));
                int height=hash(i,5)<.8?1:2+(int)(energy*hash(i,6)*7);
                g.setColor(GRAY[(int)(13+(16+60*energy)*hash(i,3))]);
                g.fillRect((int)Math.round(hash(i,4)*(wide+60)-50),y,width,height);
            }
            g.setColor(GRAY[73]);
            for(int x=34;x<wide;x+=(int)Math.round(wide)-68) {
                for(int n=-1;n<=1;n++) g.fillRect(x-4,(int)(h/scale/2)+176*n,9,1);
                g.fillRect(x,(int)(h/scale/2)-4,1,9);
            }
            double current=angle(t);
            for(int n=5;n>=1;n--) {
                double old=t-n*.022,dist=Math.abs(current-angle(old));
                if(dist<.016) continue;
                g.setComposite(AlphaComposite.SrcOver.derive((float)((.065+.43*Math.pow(1-n/6.,1.7))*clamp(dist*4))));
                mark(g,old,true);
            }
            g.setComposite(AlphaComposite.SrcOver);
        }
        mark(g,t,false);
        g.dispose();
        System.arraycopy(src,0,out,0,out.length);
        if(!still) {
            interference(u,energy);
            if(t>=1) invert(0,0,wide,h/scale);
        }
        if(progress>=0) labels((int)Math.round(100*clamp(progress)),t);
        return image;
    }

    private void labels(int percent,double t) {
        // Keep metadata legible when a glitch intersects the margins.
        var g=image.createGraphics();
        g.scale(scale,scale);
        int right=(int)wide-34,bottom=(int)(h/scale)-32;
        g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING,RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
        for(int row=0;row<2;row++) {
            int y=row==0?38:bottom-13;
            boolean light=(t>=1)^(y>h/scale*(1-ramp(fract(t),.305,.755)));
            g.setColor(GRAY[light?247:8]);
            g.fillRect(24,y-19,210,26); g.fillRect(right-180,y-19,190,26);
            g.setColor(GRAY[light?8:247]);
            g.setFont(row==0?BRAND:SMALL);
            g.drawString(row==0?"C H R O N O N":"MINECRAFT  1.21.1",34,y);
            g.setFont(SMALL);
            String text=row==0?"LOADER  /  "+DEMO:percent+"%";
            g.drawString(text,right-g.getFontMetrics().stringWidth(text),y);
            if(row==1) {
                g.fillRect(34,bottom,(right-34)*percent/100,3);
                g.setColor(GRAY[light?181:74]);
                g.fillRect(34+(right-34)*percent/100,bottom,right-34-(right-34)*percent/100,3);
            }
        }
        g.dispose();
    }
}

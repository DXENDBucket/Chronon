import java.awt.image.DataBufferInt;
import java.util.Optional;
import java.util.function.Consumer;
import com.mojang.blaze3d.systems.RenderSystem;
import dev.chronon.client.Glass;

/**
 * Mojang 1.21.1 LoadingOverlay, compiled against the pinned local game.
 * Only substitute the as-yet unrendered startup overlay. The original render method
 * continues to own progress, completion, failure, screen changes and dismissal.
 */
public final class ChrononOverlay extends fnt {
    private final fgo game;
    private final java.lang.reflect.Field progress,fadeOut;
    private final boolean still=Boolean.getBoolean("chronon.still");
    private final long start=System.nanoTime();
    private Glass glass;
    private gpy texture;
    private akr key;
    private int width,height,frames;
    private long last=-1;
    private boolean disabled;

    private static java.lang.reflect.Field field(String name) throws ReflectiveOperationException {
        var field=fnt.class.getDeclaredField(name);
        field.setAccessible(true);
        return field;
    }
    @SuppressWarnings("unchecked")
    static void attach() throws ReflectiveOperationException {
        fgo game=fgo.Q();
        fnx overlay=game.aK();
        if(overlay==null || overlay.getClass()!=fnt.class || field("p").getBoolean(overlay) ||
           field("r").getLong(overlay)!=-1 || field("s").getLong(overlay)!=-1 ||
           field("q").getFloat(overlay)!=0) return;
        var reload=(aua)field("n").get(overlay);
        var finish=(Consumer<Optional<Throwable>>)field("o").get(overlay);
        game.a(new ChrononOverlay(game,reload,finish));
    }
    private ChrononOverlay(fgo game,aua reload,Consumer<Optional<Throwable>> finish) throws ReflectiveOperationException {
        super(game,reload,finish,false);
        this.game=game;
        progress=field("q");
        fadeOut=field("r");
    }
    @Override public void a(fhz gui,int x,int y,float partialTick) {
        super.a(gui,x,y,partialTick);
        if(disabled) return;
        try {
            if(game.aK()!=this) {
                release();
                System.out.println("Chronon loading complete frames="+frames);
                return;
            }
            draw(gui,fadeOut.getLong(this)>=0?1f:progress.getFloat(this));
        } catch(ReflectiveOperationException | RuntimeException | LinkageError ex) {
            disabled=true;
            release();
            System.err.println("Chronon overlay disabled: "+ex);
        }
    }
    private void release() {
        if(key!=null) game.aa().c(key);
        else if(texture!=null) texture.close();
        texture=null;
        key=null;
        glass=null;
    }
    private void draw(fhz gui,float progress) {
        int w=game.aM().l(),h=game.aM().m();
        if(w<=0 || h<=0) return;
        double ratio=Math.min(1,Math.min(1280./Math.max(w,h),720./Math.min(w,h)));
        int targetW=Math.max(1,(int)Math.round(w*ratio)),targetH=Math.max(1,(int)Math.round(h*ratio));
        if(texture==null || width!=targetW || height!=targetH) {
            release();
            width=targetW;
            height=targetH;
            glass=new Glass(width,height);
            texture=new gpy(width,height,false);
            key=game.aa().a("chronon_loading",texture);
            last=-1;
        }
        long now=System.nanoTime()-start;
        long sample=still?Math.round(progress*100):now*60/1_000_000_000L;
        if(last!=sample) {
            last=sample;
            var image=glass.frame(now/1e9,progress,still);
            int[] data=((DataBufferInt)image.getRaster().getDataBuffer()).getData();
            // Opaque grayscale is identical in ARGB and the native ABGR layout.
            faj pixels=texture.e();
            for(int row=0,i=0;row<height;row++)
                for(int col=0;col<width;col++) pixels.a(col,row,data[i++]);
            texture.d();
            if(frames++==0) System.out.println("Chronon loading in game "+w+"x"+h);
        }
        gui.e();
        RenderSystem.disableDepthTest();
        try {
            gui.a(key,0,0,gui.a(),gui.b(),0f,0f,width,height,width,height);
        } finally {
            RenderSystem.enableDepthTest();
        }
    }
}

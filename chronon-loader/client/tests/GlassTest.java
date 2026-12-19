import dev.chronon.client.Glass;
import javax.imageio.ImageIO;
import java.awt.image.BufferedImage;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

/** Headless render checks. Optional input is the 288 square frames from the original HTML at 60 Hz. */
public final class GlassTest {
    private static int[] read(BufferedImage image) {
        return image.getRGB(0,0,image.getWidth(),image.getHeight(),null,0,image.getWidth());
    }
    private static void check(boolean ok,String label) {
        if(!ok) throw new AssertionError(label);
    }
    public static void main(String[] args) throws Exception {
        var icon=new Glass(640,640);
        int[] start=read(icon.frame(0,-1,false));
        check(Arrays.equals(start,read(icon.frame(4.8,-1,false))),"loop seam");
        check(Arrays.equals(read(icon.frame(0,-1,true)),read(icon.frame(1.2,-1,true))),"still");
        int[] reverse=read(icon.frame(2.4,-1,false));
        int[] flip=read(icon.frame(1.2,-1,false));
        int[] grain=read(icon.frame(.6,-1,false));
        check((grain[320+640*302]&255)<100 && (grain[320+640*338]&255)>180,"sand travels");
        int inverted=0,top=0,bottom=0,echo=0;
        for(int i=0;i<start.length;i++) {
            if((start[i]^reverse[i])==0xffffff) inverted++;
            int v=flip[i]&255;
            if(i<640*64 && v<40) top++;
            if(i>=640*576 && v>215) bottom++;
            if(v>=45 && v<=210) echo++;
        }
        check(inverted>.95*start.length && top>35000 && bottom>35000 && echo>9000,"inversion and trail");
        for(int[] size:new int[][]{{854,480},{1280,720},{300,700},{1,1}}) {
            var surface=new Glass(size[0],size[1]);
            for(double t:new double[]{0,.4,1.1,1.2,2.4,3.6,4.79}) {
                int[] data=read(surface.frame(t,.42f,false));
                for(int p:data) check((p>>>24)==255 && (p&255)==((p>>8)&255) && (p&255)==((p>>16)&255),"opaque grayscale");
            }
        }
        System.out.println("Static mode, sand, five-layer phase, inversion, seam and aspect ratios OK");
        if(args.length==0) return;
        Path output=Path.of(args[0]);
        Files.createDirectory(output);
        var wide=new Glass(854,480);
        var square=new Glass(1280,1280);
        double error=0,max=0;
        for(int i=0;i<288;i++) {
            String file=String.format(java.util.Locale.ROOT,"%04d.png",i);
            BufferedImage frame=wide.frame(i/60.,i/287f,false);
            ImageIO.write(frame,"png",output.resolve(file).toFile());
            if(args.length>1) {
                int[] actual=read(square.frame(i/60.,-1,false));
                int[] original=read(ImageIO.read(Path.of(args[1],file).toFile()));
                check(actual.length==original.length,"reference size");
                long sum=0;
                for(int k=0;k<actual.length;k++) sum+=Math.abs((actual[k]&255)-(original[k]&255));
                double avg=sum/(double)actual.length;
                error+=avg;
                max=Math.max(max,avg);
            }
        }
        if(args.length>1) {
            System.out.println("Mean absolute grayscale error "+error/288+" / 255. Worst frame "+max);
            check(error/288<4 && max<10,"reference animation drift");
        }
    }
}

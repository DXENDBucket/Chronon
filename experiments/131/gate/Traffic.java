package control;

import chronon.host.*;

public final class Traffic implements Gate {
    private World world;
    private boolean first;

    public void install(World w) { world=w; }
    public void endTick(World w,long time) {}
    public int beforeMask() { return 0x95; } // 0, 2, 4, 7
    public int afterMask() { return 0xa8; } // 3, 5, 7

    private void log(String kind,Frame f,int lane) {
        StringBuilder row=new StringBuilder("EV ").append(kind).append(lane);
        for (int i=0;i<8;i++) row.append(' ').append(f.progress(i)).append('/')
                .append(f.input(i)).append('/').append(f.output(i));
        System.out.println(row);
    }
    public boolean before(Frame f,int i) {
        log("B",f,i);
        boolean cancel=false;
        if (i==0) {
            first=world.read("chronon:gate")==0;
            if (first) {
                f.transfer(1,7);
                world.store("chronon:gate",1);
                cancel=true;
            }
        }
        if (first && i==2) {
            f.transfer(7,1); // lane 1 has already lost its turn
            f.transfer(2,7); // make the current delivery fail on recheck
        }
        log(cancel?"X":"R",f,i);
        return cancel;
    }
    public void after(Frame f,int i) {
        log("F",f,i);
        if (first && i==3) {
            f.transfer(7,2);
            f.block(4,true);
        }
        if (first && i==5) f.block(4,false);
        if (i==7) first=false;
        log("A",f,i);
    }
}

/** A normal vanilla KeyMapping. No GLFW replacement, chat polling or tick loop in gameplay. */
public final class ChrononKey extends fgm {
    static final int KEY=Integer.getInteger("chronon.workshopKey",75); // GLFW_KEY_K

    private ChrononKey() { super("chronon.workshop",KEY,fgm.b); }

    static void register() {
        if(KEY<65 || KEY>90) throw new IllegalArgumentException("chronon.workshopKey expects 65..90");
        for(fgm key:fgo.Q().m.W) {
            if(key.a(KEY,0)) {
                System.err.println("Chronon workshop key in use, retaining vanilla mapping");
                return;
            }
        }
        new ChrononKey();
    }

    @Override public void a(boolean down) {
        boolean pressed=down && !e();
        super.a(down);
        if(!pressed) return;
        fgo game=fgo.Q();
        if(game.y!=null || game.aK()!=null || game.s==null || game.L()==null) return;
        try {
            ChrononScreen.open(game);
        } catch(ReflectiveOperationException | LinkageError | RuntimeException ex) {
            System.err.println("Chronon workshop unavailable: "+ex);
        }
    }
}

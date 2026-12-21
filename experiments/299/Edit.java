package chronon.live;

/** Controlled external writer. Only edit a currently tracked, already available centre. */
public final class Edit {
    static Object server;
    static int selected;
    static final int[] state=new int[8];
    static void mark(int x,int version) throws ReflectiveOperationException {
        if(Thread.currentThread()!=PlayerWait.main || state[x/32]!=version-1)
            throw new IllegalStateException("unexpected writer");
        Class<?> type=Class.forName("net.minecraft.server.MinecraftServer");
        Object manager=type.getMethod("aH").invoke(server),source=type.getMethod("aI").invoke(server);
        String cmd="setblock "+(16*x+13)+" -60 3 minecraft:"+(version==1?"glass":"gold_block");
        Class.forName("eu").getMethod("a",Class.forName("et"),String.class).invoke(manager,source,cmd);
        state[x/32]=version;
        Visit.event("changed",x,version,0,0);
    }
    static void before(int x) throws ReflectiveOperationException {
        if(Visit.tick>=129 && Visit.tick<256 && state[x/32]==0)mark(x,1);
    }
    static void take(int x,int z) {
        if(z!=0 || x<32 || x>224 || x%32!=0 || state[x/32]!=1)return;
        if(selected!=0)throw new IllegalStateException("double consumer");
        selected=x;
    }
    static void after() {
        if(selected==0)return;
        int x=selected;selected=0;
        try{mark(x,2);}catch(ReflectiveOperationException e){throw new IllegalStateException(e);}
    }
}

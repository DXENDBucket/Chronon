public Gate gate() {
        main();
        var listeners=Agent.modules.stream().filter(Gate.class::isInstance).map(Gate.class::cast).toList();
        if (listeners.size()!=1) throw new IllegalStateException("exactly one controller");
        return listeners.getFirst();
    }
    public Ports ports() {
        main();
        return new Ports() {
            final Object[] source=new Object[8],dest=new Object[8];
            {
                for (int i=0;i<8;i++) {
                    source[i]=barrel(2+3*(i%4),5,2+3*(i/4));
                    dest[i]=barrel(2+3*(i%4),4,2+3*(i/4));
                    if (source[i]==null || dest[i]==null) throw new IllegalStateException("barrel");
                }
            }
            public int input(int i) { main(); return count(source[i],cobble); }
            public int output(int i) { main(); return count(dest[i],stone); }
            public boolean powered(int i) { return World.this.powered(2+3*(i%4),5,2+3*(i/4)); }
            private void replace(Object b,Object type,int n) {
                main();
                if (n<0 || n>64) throw new IllegalStateException("count");
                call(write,b,0,make(stack,type,n));
                call(dirty,b);
            }
            public void replaceInput(int i,int n) { replace(source[i],cobble,n); }
            public void replaceOutput(int i,int n) { replace(dest[i],stone,n); }
            public void swapReserve(int i,boolean blocked) {
                main();
                Object b=dest[i],v=call(at,b,0),r=call(at,b,1);
                Object full=blocked?r:v;
                if (!(boolean)call(empty,blocked?v:r) || (int)call(num,full)!=64 ||
                        call(item,full)!=stone || !(boolean)call(plain,call(patch,full)))
                    throw new IllegalStateException("reserve");
                call(write,b,blocked?1:0,make(stack,stone,0));
                call(write,b,blocked?0:1,full);
                call(dirty,b);
            }
        };
    }

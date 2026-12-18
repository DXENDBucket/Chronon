// Used only in a synchronous block update. Neither external handlers nor retained aliases are allowed.
    private Method entries;
    private Object target,sample;
    private int projected;
    private final Object[] counts=new Object[65];

    Object project(Object original,Object box,int slot) {
        if (slot!=0 || box!=target) return original;
        main();
        projected++;
        return sample;
    }
    private void notifyNow(Object box,int group,int next) {
        if (target!=null) throw new IllegalStateException("nested notification");
        Object previous=counts[next];
        if (previous==null) previous=counts[next]=make(stack,stone,next);
        int before=count(box,stone);
        target=box;
        sample=previous;
        projected=0;
        try {
            // Same pair as setItem followed by the explicit mark. Only defer the backing list write.
            call(dirty,box);
            call(dirty,box);
        } finally { target=null; sample=null; }
        if (count(box,stone)!=before) throw new IllegalStateException("external mutation");
        System.out.println("SH overlay="+group+"/"+before+"/"+next+"/"+projected);
    }

    @SuppressWarnings("unchecked")
    private void commitList(Object box,int group,int n) {
        if (target!=null) throw new IllegalStateException("published during projection");
        var list=(java.util.List<Object>)call(entries,box);
        if (list.size()!=27) throw new IllegalStateException("shape");
        list.set(0,make(stack,stone,n));
        if (count(box,stone)!=n) throw new IllegalStateException("publication");
        System.out.println("SH write="+group+"/2/"+n);
    }

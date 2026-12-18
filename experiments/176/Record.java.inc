private static final byte[][] preserved=new byte[LIMIT][];
    private static final long[] raw=new long[LIMIT],zip=new long[LIMIT],inTag=new long[LIMIT],
        finishZip=new long[LIMIT],tagTime=new long[LIMIT];
    private static final boolean[] tracked=new boolean[LIMIT];

    public static DeflaterOutputStream compressor(OutputStream out) {
        Integer id=current.get();
        if (id==null || !tracked[id]) return new DeflaterOutputStream(out);
        return new DeflaterOutputStream(out) {
            @Override public void write(byte[] b,int off,int len) throws IOException {
                long a=System.nanoTime();
                super.write(b,off,len);
                zip[id]+=System.nanoTime()-a;
                raw[id]+=len;
            }
            @Override public void finish() throws IOException {
                long a=System.nanoTime();
                super.finish();
                finishZip[id]+=System.nanoTime()-a;
            }
        };
    }

    public static void nbt(CompoundTag tag,DataOutput out) throws IOException {
        Integer id=current.get();
        if (id==null || !tracked[id]) { net.minecraft.nbt.NbtIo.write(tag,out); return; }
        long a=System.nanoTime(),prior=zip[id];
        net.minecraft.nbt.NbtIo.write(tag,out);
        tagTime[id]=System.nanoTime()-a;
        inTag[id]=zip[id]-prior;
    }

    private static void dump() {
        try(var file=new DataOutputStream(new BufferedOutputStream(new FileOutputStream("records.bin")))) {
            for(int i=0;i<Writes107.issued;i++) if (kind[i]>=2) {
                check(preserved[i]!=null && tracked[i] && raw[i]>0 && zip[i]>0 && tagTime[i]>=inTag[i],"capture");
                file.writeInt(i);
                for(long value:new long[]{raw[i],zip[i],finishZip[i],tagTime[i],inTag[i]}) file.writeLong(value);
                file.write(preserved[i]);
            }
        } catch(IOException problem) { throw new UncheckedIOException(problem); }
    }

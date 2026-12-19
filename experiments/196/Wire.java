package chronon.live;

/** Same disk format as Ledger. Closed bank, identity routes only. */
final class Wire extends Dense {
    Wire() { super(Trial.SIZE,LIMIT,1); }
    @Override int[] image() {
        int[] out=new int[11+ports+3*records()];
        out[0]=MAGIC; out[1]=ports; out[2]=n; out[3]=groups; out[4]=wave;
        out[5]=(int)(admitted>>>32); out[6]=(int)admitted;
        out[7]=(int)(delivered>>>32); out[8]=(int)delivered; out[9]=records();
        System.arraycopy(routes,0,out,10,ports);
        int p=10+ports;
        for(int i=0;i<ports;i++) {
            int w=waiting(i), sum=ready(i)+w;
            if(sum>0) {
                out[p++]=i; out[p++]=sum; out[p++]=w;
            }
        }
        require(p==out.length-1);
        out[p]=checksum(out);
        return out;
    }
}

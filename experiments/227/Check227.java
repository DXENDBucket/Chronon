package chronon.live;

import java.lang.instrument.Instrumentation;
import java.lang.reflect.*;
import java.nio.ByteBuffer;
import java.util.concurrent.locks.LockSupport;

/** Test bridge slot replacement independently of game reads. The null world
 * stops each invocation at the first real Level access, after position choice. */
public final class Check227 {
    public static void premain(String options,Instrumentation jvm) throws Exception {
        Loop.premain(jvm);
        Cover.premain(jvm);
        Subset223.premain(jvm);
        Scan220.premain(jvm);
        Hot227.premain(jvm);
    }
    static void check(boolean ok) { if(!ok) throw new AssertionError(); }
    static Object probe(Access access,Object[] entries,int i,int x,int y,int z) throws Exception {
        Hot227.cursor=i;
        try { access.cable(null,x,y,z,null); throw new AssertionError(); }
        catch(NullPointerException expected) {
            check(expected.getStackTrace()[0].getMethodName().equals("cable"));
        }
        if(i>=entries.length) return null;
        Object p=Hot227.force?Hot227.escaped:entries[i];
        Class<?> cls=p.getClass();
        check((int)cls.getMethod("u").invoke(p)==x && (int)cls.getMethod("v").invoke(p)==y &&
              (int)cls.getMethod("w").invoke(p)==z);
        return p;
    }
    public static void main(String[] args) throws Exception {
        for(String cls:new String[]{"aqb","dwp","aqs"}) Class.forName(cls,false,Check227.class.getClassLoader()).getDeclaredMethods();
        Hot227.step(0,System.nanoTime());
        var access=Access.create();
        Field f=access.getClass().getDeclaredField("positions");
        f.setAccessible(true);
        var entries=(Object[])f.get(access);
        check(entries.length==32768);
        Hot227.enter(0);
        Hot227.wave();
        Hot227.enter(1);
        Object first=probe(access,entries,0,-16,7,-32);
        check(first==probe(access,entries,0,-16,7,-32));
        check(first!=probe(access,entries,0,-16,7,-31));
        probe(access,entries,0,-16,9,-31);
        probe(access,entries,0,-15,9,-31);
        probe(access,entries,entries.length,-15,9,-31);
        check(Hot227.miss==5);
        Hot227.force=true;
        Object last=entries[0];
        check(probe(access,entries,0,-15,9,-31)!=last && entries[0]==last);
        Hot227.exit(1);
        Hot227.exit(0);
        Hot227.region(ByteBuffer.allocate(1024));
        LockSupport.parkNanos(1_000_000);
        Hot227.step(1,System.nanoTime());
        Hot227.step(768,System.nanoTime());
        check(Hot227.rows[0][2]==1 && Hot227.rows[0][3]==5);
        System.out.println("CHECK227 bridge, JFR and hooks");
    }
}

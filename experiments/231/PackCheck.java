package chronon.test;

import java.lang.instrument.Instrumentation;
import java.util.*;
import java.util.stream.LongStream;
import chronon.live.*;

/** Only run with local game jars. Compare complete output across independent JVMs. */
public class PackCheck {
    public static void premain(String arg,Instrumentation jvm) {
        Uniform.premain(jvm);
        Near.premain(jvm);
    }
    static void dump(Object data,Object registry,Object strategy) throws Exception {
        Object packed=data.getClass().getMethod("a",Class.forName("jr"),Class.forName("dvq$d")).invoke(data,registry,strategy);
        var ids=new ArrayList<Integer>();
        for(Object value:(List<?>)packed.getClass().getMethod("a").invoke(packed))
            ids.add((int)registry.getClass().getMethod("a",Object.class).invoke(registry,value));
        var stream=(Optional<?>)packed.getClass().getMethod("b").invoke(packed);
        System.out.println("OUTPUT "+ids+" "+stream.map(s->Arrays.toString(((LongStream)s).toArray())).orElse("absent"));
    }
    public static void main(String[] args) throws Exception {
        var loader=PackCheck.class.getClassLoader();
        for(String s:List.of("aqb","aqs","aqo","aqv","aqw","bsr"))
            Class.forName(s,false,loader).getDeclaredMethods();
        Class<?> js=Class.forName("js"),dvq=Class.forName("dvq"),strategy=Class.forName("dvq$d");
        Object registry=js.getConstructor().newInstance();
        Object[] values=new Object[512];
        for(int i=0;i<values.length;i++) js.getMethod("b",Object.class).invoke(registry,values[i]=new Object());
        var make=dvq.getConstructor(Class.forName("jr"),Object.class,strategy);
        var write=dvq.getMethod("c",int.class,int.class,int.class,Object.class);
        for(int n:new int[]{4,16}) {
            var mode=strategy.getField(n==4?"e":"d").get(null);
            for(int distinct:new int[]{1,2,3,9,17,31,64,255,289}) {
                var data=make.newInstance(registry,values[0],mode);
                dump(data,registry,mode);
                for(int i=0;i<n*n*n;i++) write.invoke(data,i%n,i/n%n,i/n/n,values[(i*67+1)%distinct]);
                dump(data,registry,mode);
                for(int i=0;i<n*n*n;i++) write.invoke(data,i%n,i/n%n,i/n/n,values[0]);
                dump(data,registry,mode);
            }
        }
    }
}

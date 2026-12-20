package chronon.live;

import static chronon.live.Cases.*;
import java.nio.file.*;

public final class ReadAhead {
    public static void main(String[] args)throws Exception {
        for(String k:new String[]{"empty","current","old","boundary","missing","blend","wrong"})stable(k);
        try(var w=new Worker(Path.of("mixed"))){
            w.put(new Pos(1,0),data("current"));
            w.put(new Pos(2,0),data("old"));
            w.put(new Pos(3,0),data("blend"));
            w.put(new Pos(4,0),data("old"));
            w.put(new Pos(4,0),null);
            for(int i=1;i<=4;i++)probe(w,"mixed","slot",new Pos(i,0),0);
        }
        var pos=new Pos(1,0);
        var dir=Path.of("late");
        try(var w=new Worker(dir)){
            Window.first=()->w.put(pos,data("old"));
            probe(w,"late","during",pos,0);
            Window.first=null;
            probe(w,"late","cached",pos,0);
        }
        try(var w=new Worker(dir)){probe(w,"late","cold",pos,0);}
        dir=Path.of("fault");
        try(var w=new Worker(dir)){
            w.put(LAST,data("old"));
            w.flush();
            Window.fault=true;
            probe(w,"fault","first",LAST,0);
            if(Window.fault)throw new AssertionError("missed fault");
        }
        try(var w=new Worker(dir)){probe(w,"fault","cold",LAST,0);}
        Files.writeString(Path.of("cases.csv"),log);
        System.exit(0);
    }
}

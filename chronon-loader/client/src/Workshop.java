package dev.chronon.client;

import java.util.*;
import java.util.regex.*;

/** Screen-local projection of literal replies. Never simulate the factory or retry a write. */
public final class Workshop {
    public record Grid(String recipe,int local,int primary,int first,int backup,int second) {}
    public record Stock(int stone,int slate,int capacity) {}
    public record Route(String operation,int left,int right,int slot,String policy,int next) {}
    public static final int ID=0,MAIN=1,BACKUP=2,A=3,B=4,SLOT=5,CAP=6;
    public static final List<String> RECIPES=List.of("auto","stone","slate","pause");
    public static final List<String> FILTERS=List.of("all","stone","slate");
    private static final String N="([0-9]{1,8})",CELL=N+","+N+","+N;
    private static final Pattern GRID=Pattern.compile("grid="+N+" recipe=(auto|stone|slate|pause) charge="+N+
        "/16 supply="+N+"\\("+N+"\\)/"+N+"\\("+N+"\\)");
    private static final Pattern LINE=Pattern.compile("line="+N+" coal,rawStone,rawSlate,kiln,mill,bricks,slateBricks="+
        CELL+","+N+","+CELL);
    private static final Pattern STOCK=Pattern.compile("bank="+N+" slot="+N+" stone,slate,cap="+CELL);
    private static final Pattern ROUTE=Pattern.compile("dispatch="+N+" (split|collect) "+N+" "+N+" "+N+
        " ([0-9]{1,4}|all|stone|slate) a="+CELL+" b="+CELL+" next=(-1|[0-9]{1,4})");
    private static final Pattern REJECT=Pattern.compile("rejected="+N+" reason=([A-Z_]{1,24})");
    public final boolean dual;
    private final int[] values={0,0,0,0,4,7,8};
    private int filter;
    public Grid grid;
    public int[] line;
    public Route route;
    public Stock left,right;
    public boolean off;
    public String error;
    private final Map<String,String> pending=new LinkedHashMap<>();

    public Workshop(int id,boolean dual) {
        this.dual=dual;
        values[ID]=values[MAIN]=values[BACKUP]=port(id);
    }
    public int get(int field) { return values[field]; }
    public String filter() { return FILTERS.get(filter); }
    public void cycle() { filter=(filter+1)%FILTERS.size(); }
    public static int max(int field) {
        return switch(field) { case SLOT->99_999_999; case CAP->4096; default->1023; };
    }
    public void edit(int field,int n) {
        if(field<=ID || field>CAP || n<(field==CAP?1:0) || n>max(field) || busy())
            throw new IllegalArgumentException("field");
        if(n!=values[field] && (field==A || field==B || field==SLOT)) left=right=null;
        values[field]=n;
    }
    public boolean busy() { return !pending.isEmpty(); }
    public String command(String action) {
        String target=action+" "+get(ID);
        if(RECIPES.contains(action)) return "recipe "+get(ID)+" "+action;
        return switch(action) {
            case "supply" -> target+" "+get(MAIN)+" "+get(BACKUP);
            case "direct" -> target;
            case "split","collect" -> {
                if(!dual || get(A)==get(B)) throw new IllegalArgumentException("two distinct banks required");
                yield target+" "+get(A)+" "+get(B)+" "+get(SLOT)+" "+(action.equals("split")?get(CAP):filter());
            }
            default -> throw new IllegalArgumentException("unknown operation");
        };
    }
    public List<String> begin(String action) {
        if(busy()) throw new IllegalStateException("request outstanding");
        error=null;
        switch(action) {
            case "refresh" -> {
                pending.put("grid","grid "+get(ID));
                pending.put("line","line "+get(ID));
                if(dual) pending.put("dispatch","dispatch "+get(ID));
                grid=null;
                line=null;
                route=null;
                off=false;
                left=right=null;
            }
            case "stock" -> {
                left=right=null;
                for(int bank:new int[]{get(A),get(B)}) pending.put("bank"+bank,"stock "+bank+" "+get(SLOT));
            }
            default -> {
                String verb=switch(action) {
                    case "split","collect" -> "dispatch";
                    case "direct" -> "outlet";
                    default -> "grid";
                };
                pending.put(verb,command(action));
            }
        }
        return List.copyOf(pending.values());
    }
    public void timeout() {
        pending.clear();
        error="未收到完整回执，请刷新核对";
    }
    private static int port(int n) {
        if(n<0 || n>1023) throw new IllegalArgumentException();
        return n;
    }
    private static int read(Matcher m,int i,int max) {
        int n=Integer.parseInt(m.group(i));
        if(n>max) throw new IllegalArgumentException();
        return n;
    }
    private static Stock stock(Matcher m,int i) {
        var s=new Stock(read(m,i,4096),read(m,i+1,4096),read(m,i+2,4096));
        if(s.stone+s.slate>s.capacity) throw new IllegalArgumentException();
        return s;
    }
    public boolean receive(String text) {
        if(!busy() || text==null || text.length()>220 || !text.startsWith("[Chronon] ")) return false;
        try { return apply(text.substring(10)); }
        catch(IllegalArgumentException ignored) { return false; }
    }
    private boolean apply(String s) {
        int id=get(ID);
        Matcher m=GRID.matcher(s);
        if(pending.containsKey("grid") && m.matches() && read(m,1,1023)==id) {
            var v=new Grid(m.group(2),read(m,3,16),read(m,4,1023),read(m,5,16),read(m,6,1023),read(m,7,16));
            if(v.primary==id && v.first!=v.local || v.backup==id && v.second!=v.local ||
               v.primary==v.backup && v.first!=v.second) return false;
            String sent=pending.get("grid");
            if(sent.startsWith("recipe ") && !sent.equals("recipe "+id+" "+v.recipe) ||
               sent.startsWith("supply ") && !sent.equals("supply "+id+" "+v.primary+" "+v.backup)) return false;
            grid=v;
            values[MAIN]=v.primary;
            values[BACKUP]=v.backup;
            pending.remove("grid");
            return true;
        }
        m=LINE.matcher(s);
        if(pending.containsKey("line") && m.matches() && read(m,1,1023)==id) {
            var v=new int[7];
            for(int i=0;i<v.length;i++) v[i]=read(m,i+2,i==3 || i==4?2:16);
            if(v[1]+v[2]+Integer.signum(v[3])+Integer.signum(v[4])+v[5]+v[6]>16) return false;
            line=v;
            pending.remove("line");
            return true;
        }
        m=STOCK.matcher(s);
        if(m.matches() && read(m,2,max(SLOT))==get(SLOT)) {
            int bank=read(m,1,1023);
            if(!pending.containsKey("bank"+bank)) return false;
            var v=stock(m,3);
            if(bank==get(A)) left=v;
            if(bank==get(B)) right=v;
            pending.remove("bank"+bank);
            return true;
        }
        if(pending.containsKey("outlet") && s.equals("outlet="+id+" direct") ||
           ("dispatch "+id).equals(pending.get("dispatch")) && s.equals("dispatch="+id+" off")) {
            pending.remove("dispatch");
            pending.remove("outlet");
            off=true;
            route=null;
            return true;
        }
        m=ROUTE.matcher(s);
        if(pending.containsKey("dispatch") && m.matches() && read(m,1,1023)==id) {
            String op=m.group(2),policy=m.group(6);
            int a=read(m,3,1023),b=read(m,4,1023),slot=read(m,5,max(SLOT)),next=Integer.parseInt(m.group(13));
            if(a==b || next!=-1 && next!=a && next!=b) return false;
            boolean split=op.equals("split");
            if(split?read(m,6,4096)==0:!FILTERS.contains(policy)) return false;
            String sent=pending.get("dispatch");
            if(!sent.startsWith("dispatch ") && !sent.equals(op+" "+id+" "+a+" "+b+" "+slot+" "+policy)) return false;
            var first=stock(m,7);
            var second=stock(m,10);
            values[A]=a; values[B]=b; values[SLOT]=slot;
            if(split) values[CAP]=Integer.parseInt(policy); else filter=FILTERS.indexOf(policy);
            route=new Route(op,a,b,slot,policy,next);
            off=false;
            left=first; right=second;
            pending.remove("dispatch");
            return true;
        }
        m=REJECT.matcher(s);
        if((pending.containsKey("dispatch") || pending.containsKey("outlet")) &&
           m.matches() && read(m,1,1023)==id) {
            error="端口 #"+id+" · "+m.group(2);
            pending.remove("dispatch");
            pending.remove("outlet");
            return true;
        }
        return false;
    }
}

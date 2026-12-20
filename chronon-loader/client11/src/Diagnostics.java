package dev.chronon.client;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** One explicit read at a time. Request numbers are never reused in this client process.
 * The revision belongs to the server process, so its high water mark lives on one screen.
 * No task can be sent or retried through this class. */
public final class Diagnostics {
    private static long sequence;
    private int port=-1,request;
    private long revision;
    private Snapshot snapshot;
    private static final String N="(0|[1-9][0-9]{0,18})",T="(-1|0|[1-9][0-9]{0,18})";
    private static final Pattern MESSAGE=Pattern.compile(
        "\\[Chronon\\] inspect="+N+" req="+N+" rev="+N+" tick="+N+" wave="+T+" line="+T+
        " state=(OPEN|POWER|CHUNK|CORE|BARREL|LIMIT|CUT|TARGET|PENDING|UNBOUND)"+
        " in=(-[123]|[0-3]) out=(-[123]|[0-2]) chunk=(-?[0-9]{1,7}),(-?[0-9]{1,7})"+
        " seen="+T+" loaded=([01]) sim=([01]) spawn=([01]) sync=([01])"+
        " stage=(IDLE|PAUSE|FILTER|ENERGY|WORK|FULL|PENDING|OFFLINE) ns="+N);
    public record Snapshot(int port,int request,long revision,long tick,long wave,int line,String state,
                           int input,int output,int x,int z,long seen,boolean loaded,boolean sim,boolean spawn,
                           boolean sync,String stage,long nanos) {}

    private static synchronized int next() {
        if(sequence==Integer.MAX_VALUE) return 0;
        return (int)++sequence;
    }
    public String start(int id) {
        if(id<0 || id>1023 || busy()) throw new IllegalArgumentException("inspection");
        port=id;
        snapshot=null;
        request=next();
        return request>0?"inspect "+id+" "+request:null;
    }
    public boolean busy() { return request!=0; }
    public Snapshot snapshot() { return snapshot; }
    public void cancel() { request=0; snapshot=null; }

    private static int num(Matcher m,int k) { return Integer.parseInt(m.group(k)); }
    private static long stamp(Matcher m,int k) { return Long.parseLong(m.group(k)); }
    public boolean receive(String text) {
        if(!busy() || text==null || text.length()>370) return false;
        Matcher m=MESSAGE.matcher(text);
        if(!m.matches()) return false;
        try {
            if(num(m,1)!=port || num(m,2)!=request || stamp(m,3)<=revision) return false;
            Snapshot v=new Snapshot(port,request,stamp(m,3),stamp(m,4),stamp(m,5),num(m,6),m.group(7),
                num(m,8),num(m,9),num(m,10),num(m,11),stamp(m,12),num(m,13)!=0,num(m,14)!=0,
                num(m,15)!=0,num(m,16)!=0,m.group(17),stamp(m,18));
            boolean absent=v.state.equals("UNBOUND"),pending=absent || v.state.equals("PENDING");
            if(v.line>1023 || absent!=(v.line==-1) || pending!=(v.wave==-1) || v.wave>v.tick ||
               v.seen>v.tick || v.seen==-1 && (v.sim || v.spawn || v.sync) ||
               absent && (v.loaded || v.seen!=-1 || v.x!=0 || v.z!=0) ||
               pending && (v.input!=-2 || v.output!=-2 || !v.stage.equals("PENDING"))) return false;
            snapshot=v;
            revision=v.revision;
            request=0;
            return true;
        } catch(NumberFormatException ex) { return false; }
    }

    public static String portState(String state) {
        return switch(state) {
            case "OPEN" -> "端口就绪";
            case "POWER" -> "红石锁定";
            case "CHUNK" -> "缺少加载区块";
            case "CORE" -> "缺少金块";
            case "BARREL" -> "缺少可用木桶";
            case "LIMIT" -> "铜缆扫描超限";
            case "CUT" -> "铜路断开";
            case "TARGET" -> "目标站不可用";
            case "UNBOUND" -> "尚未绑定";
            default -> "等待首波";
        };
    }
    public static String process(String stage) {
        return switch(stage) {
            case "WORK" -> "加工推进";
            case "IDLE" -> "暂无原料";
            case "PAUSE" -> "配方暂停";
            case "FILTER" -> "原料不匹配";
            case "ENERGY" -> "能源不足";
            case "FULL" -> "成品积压";
            case "OFFLINE" -> "生产线停机";
            default -> "等候采样";
        };
    }
    public static String suggest(Snapshot v) {
        return switch(v.state) {
            case "POWER" -> "检查金块上的拉杆，断开红石后再刷新。";
            case "CHUNK" -> "走近机器，等待金块与两侧木桶所在区块加载。";
            case "CORE" -> "检查绑定坐标上的金块是否完整。";
            case "BARREL" -> "检查金块西侧进料桶和东侧出货桶。";
            case "LIMIT" -> "缩短铜路或将网络拆开。";
            case "CUT" -> "检查铜缆是否连续，尤其是区块交界处。";
            case "TARGET" -> "靠近目标站，检查金块、木桶和铜路。";
            case "UNBOUND" -> "切换到已绑定的端口，或先注册机器。";
            case "PENDING" -> "等下一波生产结束，按 R 读取。";
            default -> v.output==-3?"查看东桶空位、过滤条件和仓库容量。":
                v.input==-3?"查看输入库存是否已满，检查煤和原料。":
                switch(v.stage) {
                    case "ENERGY" -> "检查燃料、主备电源、红石锁以及铜路。";
                    case "PAUSE" -> "返回工坊，选择加工配方以恢复投料。";
                    case "FILTER" -> "更换原料，或返回工坊切换配方。";
                    case "FULL" -> "检查仓储路由或清空出货桶。";
                    case "IDLE" -> "检查西侧木桶里的原料与端口模式。";
                    case "OFFLINE" -> "检查所连生产线的结构与红石锁。";
                    default -> "按 R 获取新快照，离开后不会持续查询。";
                };
        };
    }
    public static String transfer(int value,boolean input) {
        return switch(value) {
            case -3 -> "阻塞";
            case -2 -> "离线";
            case -1 -> "取消";
            case 1 -> input?"圆石 +1":"石砖 +1";
            case 2 -> input?"深板岩圆石 +1":"岩砖 +1";
            case 3 -> "煤 +1";
            default -> "无";
        };
    }
}

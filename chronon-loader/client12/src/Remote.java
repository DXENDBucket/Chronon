package dev.chronon.client;

import java.util.regex.Pattern;

/** Overlay on the Demo 11 protocol. Validate the full remote envelope before consuming a request. */
public final class Remote {
    private static final String N="(0|[1-9][0-9]{0,18})", T="(-1|0|[1-9][0-9]{0,18})";
    private static final Pattern FRAME=Pattern.compile(
        "\\[Chronon\\] observe=([0-9]+ req=[0-9]+ rev=[0-9]+ tick="+N+" wave="+T+
        " line="+T+" state=[A-Z]+ in=-?[0-9] out=-?[0-9] chunk=-?[0-9]+,-?[0-9]+ seen=-?[0-9]+ loaded=([01])"+
        " sim=[01] spawn=[01] sync=[01] stage=[A-Z]+) now=(UNBOUND|OFFLINE|WAIT|LIVE)"+
        " fresh=(UNKNOWN|STALE|KNOWN) updating=([01]) ready="+T+" stock="+N+","+N+
        " winner="+T+" bank="+T+" item="+T+" paid="+T+" ns="+N);
    public record Status(String now,String fresh,boolean updating,long ready,int stone,int slate,
                         int winner,int bank,int item,long paid) {
        public String availability() {
            return switch(now) {
                case "LIVE" -> "区块就绪";
                case "WAIT" -> "区块准备中";
                case "OFFLINE" -> "区块离线";
                default -> "尚未绑定";
            };
        }
        public String history() {
            return switch(fresh) {
                case "KNOWN" -> "上波记录";
                case "STALE" -> "记录过期";
                default -> "尚无记录";
            };
        }
        public String delivery() {
            if(winner<0) return "尚无提货记录";
            return "刻 "+paid+"   口 #"+winner+" 从仓 #"+bank+" 提走 1 件"+(item==1?"石砖":"深板岩砖");
        }
        public String advice(Diagnostics.Snapshot d) {
            if(now.equals("UNBOUND")) return "先到金块旁，使用 /chronon bind 绑定端口。";
            if(now.equals("OFFLINE")) return "请靠近这座工厂。远程查看不会加载区块。";
            if(now.equals("WAIT")) return "区块可读，暂不可工作。留在附近再刷新。";
            if(!fresh.equals("KNOWN") || ready<0) return "刚到达或改过配置。下一波后按 R 核对。";
            if(d.state().equals("CUT")) return "检查到本地锚点的铜路，远厂要接到 5 号。";
            if(d.state().equals("TARGET")) return "检查本地锚点和木桶，等待两端区块都就绪。";
            if(d.state().equals("OPEN") && d.output()==-3) return "检查出货桶、剩余仓容和过滤条件。";
            if(d.state().equals("OPEN") && (d.port()==6 || d.port()==4) && d.stage().equals("IDLE"))
                return stone+slate==0?"异地仓已空。查看最近提货端口，或等候补货。":
                    "仓中有货。检查提货规则、过滤和出货桶。";
            return Diagnostics.suggest(d);
        }
    }

    private final Diagnostics base=new Diagnostics();
    private final boolean remote;
    private Status status;

    public Remote(boolean remote) { this.remote=remote; }
    public boolean busy() { return base.busy(); }
    public void cancel() { status=null; base.cancel(); }
    public Status status() { return status; }
    public Diagnostics.Snapshot snapshot() { return base.snapshot(); }
    public String start(int port) {
        String s=base.start(port);
        status=null;
        return remote && s!=null?"observe"+s.substring(7):s;
    }

    public boolean receive(String text) {
        if(!remote) return base.receive(text);
        if(!busy() || text==null || text.length()>640) return false;
        var m=FRAME.matcher(text);
        if(!m.matches()) return false;
        try {
            long tick=Long.parseLong(m.group(2)),wave=Long.parseLong(m.group(3));
            boolean absent=m.group(4).equals("-1"),loaded=m.group(5).equals("1");
            var s=new Status(m.group(6),m.group(7),m.group(8).equals("1"),Long.parseLong(m.group(9)),
                Integer.parseInt(m.group(10)),Integer.parseInt(m.group(11)),Integer.parseInt(m.group(12)),
                Integer.parseInt(m.group(13)),Integer.parseInt(m.group(14)),Long.parseLong(m.group(15)));
            if(s.stone>8192 || s.slate>8192 || s.stone+s.slate>8192 ||
               absent!=s.now.equals("UNBOUND") || loaded!=(s.now.equals("WAIT") || s.now.equals("LIVE")) ||
               s.ready>=0 && (!s.now.equals("LIVE") || s.ready>tick || s.ready%8!=0) ||
               s.fresh.equals("KNOWN") && wave<0 || s.paid>tick) return false;
            if(s.paid<0) {
                if(s.winner!=-1 || s.item!=-1 || s.bank!=-1) return false;
            } else if(s.winner<0 || s.winner>1023 || s.bank!=0 && s.bank!=4 ||
                      s.item!=1 && s.item!=2 || s.paid%8!=0) return false;
            if(!base.receive("[Chronon] inspect="+m.group(1)+" ns="+m.group(16))) return false;
            status=s;
            return true;
        } catch(NumberFormatException ex) { return false; }
    }
}

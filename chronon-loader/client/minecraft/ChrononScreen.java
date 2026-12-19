import java.lang.reflect.Field;
import java.util.List;
import dev.chronon.client.Workshop;
import static dev.chronon.client.Workshop.*;

/** Minecraft Java 1.21.1 Screen. Reads only new, literal system messages during a request. */
public final class ChrononScreen extends fod {
    private static final int W=310,H=226;
    private static final int INK=0xff0d171b,CARD=0xff18272d,BUTTON=0xff294049,
        HOVER=0xff456069,PAPER=0xfff7f2e8,MUTED=0xffadc4c6,COPPER=0xffffb273,
        MINT=0xff75ebd5,ALERT=0xffff927c;
    private static final String[] TITLES={"燃料","圆石","深板岩","窑","切砖","石砖","岩砖"};
    private static final String[] MODES={"自动","石砖","岩砖","暂停"};
    private static final String[] FILTER={"全部","石砖","岩砖"};
    private static final String[] MATERIAL={"空","石","岩"};
    private final fzg connection;
    private final Field messages;
    private Workshop view;
    private fgi before;
    private long sent,lastReply;
    private String proposed,notice,hover,hint,digits="";
    private int focus=-1,x,y,mx,my;
    private boolean firstRelease,closing;
    private fhz gui;

    private static int protocol(fzg server) {
        var root=server.q().getRoot().getChild("chronon");
        if(root==null) return 0;
        for(String command:new String[]{"grid","line","recipe","stock","supply","direct"})
            if(root.getChild(command)==null) return 0;
        for(String command:new String[]{"dispatch","split","collect"})
            if(root.getChild(command)==null) return 9;
        return 10;
    }
    static void open(fgo game) throws ReflectiveOperationException {
        int version=protocol(game.L());
        if(version==0) {
            game.l.a(wz.b("当前服务器未提供 Chronon 工坊命令"),false);
            return;
        }
        game.a(new ChrononScreen(game.L(),version==10));
    }
    private ChrononScreen(fzg server,boolean dual) throws ReflectiveOperationException {
        super(wz.b("Chronon 工坊"));
        connection=server;
        messages=fin.class.getDeclaredField("k"); // ChatComponent.allMessages, newest first
        messages.setAccessible(true);
        view=new Workshop(0,dual);
    }
    @SuppressWarnings("unchecked")
    private List<fgi> history() {
        try { return (List<fgi>)messages.get(l.l.d()); }
        catch(IllegalAccessException ex) { throw new IllegalStateException(ex); }
    }
    @Override public boolean k() { return false; } // Do not pause the world.
    @Override protected void aT_() {
        if(sent==0) request("refresh");
    }
    private boolean connected() {
        return l.L()==connection && protocol(connection)==(view.dual?10:9);
    }
    private void request(String action) {
        if(!connected() || view.busy()) return;
        var list=history();
        before=list.isEmpty()?null:list.getFirst();
        sent=System.nanoTime();
        for(String command:view.begin(action)) connection.c("chronon "+command);
    }
    @Override public void e() {
        if(!connected()) { d(); return; }
        if(!view.busy()) return;
        var list=history();
        int count=0;
        while(count<list.size() && list.get(count)!=before) count++;
        if(count>0) before=list.getFirst();
        while(count>0 && view.busy()) {
            var row=list.get(--count);
            if(row.d()==null && row.e()==fgj.a() && view.receive(row.c().d())) lastReply=System.nanoTime();
        }
        if(System.nanoTime()-sent>6_000_000_000L && view.busy()) view.timeout();
    }
    private void select(int port) {
        view=new Workshop(port,view.dual);
        request("refresh");
    }
    private boolean finish() {
        int field=focus;
        focus=-1;
        if(field<0 || digits.isEmpty()) return true;
        int n=Integer.parseInt(digits);
        if(n>max(field) || field==CAP && n==0) {
            notice="请输入 "+(field==CAP?1:0)+" 到 "+max(field)+" 之间的数字";
            return false;
        }
        if(field==ID && n!=view.get(ID)) { select(n); return false; }
        if(field!=ID) view.edit(field,n);
        return true;
    }
    private void action(String name) {
        if(name==null) return;
        if(name.equals("close")) { d(); return; }
        if(view.busy()) return;
        notice=null;
        if(proposed!=null) {
            if(name.equals("confirm")) request(proposed);
            proposed=null;
            return;
        }
        if(!finish()) return;
        switch(name) {
            case "prev" -> select((view.get(ID)+1023)%1024);
            case "next" -> select((view.get(ID)+1)%1024);
            case "stock","refresh" -> request(name);
            case "filter" -> view.cycle();
            case "done" -> {}
            default -> {
                if(name.startsWith("field")) {
                    focus=Integer.parseInt(name.substring(5));
                    digits="";
                } else if((name.equals("split") || name.equals("collect")) && view.get(A)==view.get(B))
                    notice="分送和提货需要两个不同的仓号";
                else proposed=name;
            }
        }
    }
    @Override public boolean a(double mouseX,double mouseY,int button) {
        if(button!=0) return false;
        // Re-evaluate the hit using the click coordinates, even between rendered frames.
        layout(null,(int)mouseX,(int)mouseY);
        action(hover==null?"done":hover);
        return true;
    }
    @Override public boolean c(int key,int scan,int mods) {
        if(key==ChrononKey.KEY) {
            firstRelease=true;
            if(closing) d();
            return true;
        }
        return super.c(key,scan,mods);
    }
    @Override public boolean a(int key,int scan,int mods) {
        if(key==256) {
            if(proposed==null && focus==-1) return super.a(key,scan,mods);
            focus=-1;
            proposed=null;
            return true;
        }
        if(key==ChrononKey.KEY) { closing=firstRelease; return true; }
        if(view.busy()) return true;
        if(key==257 || key==335) { action(proposed!=null?"confirm":"done"); return true; }
        if(proposed!=null) return true;
        if(key==258) {
            int next=(focus+1)%7;
            action("field"+next);
            return true;
        }
        if(key>=320 && key<=329) key-=272;
        if(focus>=0 && key>=48 && key<=57) {
            if(digits.length()<8) digits+=(char)key;
            return true;
        }
        if(focus>=0 && key==259) {
            if(!digits.isEmpty()) digits=digits.substring(0,digits.length()-1);
            return true;
        }
        switch(key) {
            case 263 -> action("prev");
            case 262 -> action("next");
            case 82 -> action("refresh");
            case 73 -> action("stock");
            case 77 -> action("supply");
            case 74 -> { if(view.dual) action("split"); }
            case 72 -> { if(view.dual) action("collect"); }
            case 70 -> { if(view.dual) action("filter"); }
            case 88 -> action("direct");
            case 49,50,51,52 -> action(RECIPES.get(key-49));
            default -> { return super.a(key,scan,mods); }
        }
        return true;
    }

    private void rect(int at,int top,int width,int height,int color) {
        if(gui!=null) gui.a(x+at,y+top,x+at+width,y+top+height,color);
    }
    private void label(String s,int at,int top,int color) {
        if(gui!=null) gui.a(o,s,x+at,y+top,color,false);
    }
    private void center(String s,int mid,int top,int color) {
        label(s,mid-o.b(s)/2,top,color);
    }
    private void button(String name,String title,int at,int top,int width,int accent,String tip) {
        boolean enabled=name.equals("close") || !view.busy() && (proposed==null || name.equals("confirm") || name.equals("cancel"));
        boolean active=enabled && mx>=at && mx<at+width && my>=top && my<top+15;
        if(active) { hover=name; hint=tip; }
        rect(at,top,width,15,active?HOVER:accent!=0?accent:BUTTON);
        center(title,at+width/2,top+4,active || accent==0?PAPER:INK);
    }
    private void field(int id,int at,int top,int width,String tip) {
        boolean selected=focus==id;
        button("field"+id,selected?digits+"_":""+view.get(id),at,top,width,selected?COPPER:0,tip);
        rect(at,top+14,width,1,selected?COPPER:0xff53727b);
    }
    private void cell(Stock s,int at,int bank) {
        rect(at,148,142,27,CARD);
        label("#"+bank,at+6,153,MINT);
        if(s==null) { label("尚未查货",at+57,153,MUTED); return; }
        int total=s.stone()+s.slate(),cap=s.capacity();
        String counts=cap==0?"空仓":total+" / "+cap;
        label(counts,at+136-o.b(counts),153,PAPER);
        String pieces="石"+s.stone()+" 岩"+s.slate();
        if(cap>0 && o.b(pieces)+o.b("#"+bank)+o.b(counts)<114)
            label(pieces,at+13+o.b("#"+bank),153,MUTED);
        rect(at+6,165,130,4,BUTTON);
        if(cap>0) {
            int stone=130*s.stone()/cap;
            rect(at+6,165,stone,4,COPPER);
            rect(at+6+stone,165,130*total/cap-stone,4,MINT);
        }
        if(mx>=at && mx<at+142 && my>=148 && my<175)
            hint="仓 #"+bank+" · 石砖 "+s.stone()+" · 深板岩砖 "+s.slate()+" · 容量 "+cap;
    }
    private void layout(fhz g,int mouseX,int mouseY) {
        gui=g;
        x=(m-W)/2; y=(n-H)/2;
        mx=mouseX-x; my=mouseY-y;
        hover=hint=null;
        if(gui!=null) gui.a(0,0,m,n,0x81071318);
        rect(1,2,W,H,0x66000000);
        rect(0,0,W,H,INK);
        rect(0,0,W,1,COPPER);
        for(int i=0;i<6;i++) {
            rect(10+i,8+i,12-2*i,1,COPPER);
            rect(10+i,20-i,12-2*i,1,i<3?COPPER:PAPER);
        }
        label("CHRONON",28,11,PAPER);
        label("工坊",82,11,COPPER);
        label("线 / 口",114,11,MUTED);
        button("prev","<",145,7,16,0,"左方向键 · 上一编号");
        field(ID,163,7,35,"输入线号与同号端口编号，回车查询");
        button("next",">",200,7,16,0,"右方向键 · 下一编号");
        button("refresh","刷新 R",226,7,51,MINT,"查询电网、生产线和出货规则");
        button("close","x",282,7,18,0,"Esc 关闭");
        var grid=view.grid;
        rect(10,28,290,20,CARD);
        label("电池",16,34,MUTED);
        label(grid==null?"--":grid.local()+"/16",39,34,PAPER);
        for(int i=0;i<16;i++)
            rect(74+i*5,34,4,8,grid!=null && i<grid.local()?MINT:BUTTON);
        label(grid==null?"主 --":"主 #"+grid.primary()+"  "+grid.first(),166,34,COPPER);
        label(grid==null?"备 --":"备 #"+grid.backup()+"  "+grid.second(),235,34,MINT);
        for(int i=0;i<4;i++)
            button(RECIPES.get(i),MODES[i],10+i*31,52,29,grid!=null && grid.recipe().equals(RECIPES.get(i))?COPPER:0,
                   (i+1)+" · "+(i==3?"暂停投料，不取消已入窑的工件":"切换配方为 "+MODES[i]));
        label("主",143,56,MUTED);
        field(MAIN,155,52,32,"主电源编号");
        label("备",192,56,MUTED);
        field(BACKUP,204,52,32,"备用电源编号，相同编号表示单电源");
        button("supply","切换电源",242,52,58,0,"M · 应用主备电源编号");
        rect(10,72,290,31,CARD);
        for(int i=0;i<7;i++) {
            int mid=31+41*i;
            center(TITLES[i],mid,77,MUTED);
            String text=view.line==null?"--":i==3 || i==4?MATERIAL[view.line[i]]:""+view.line[i];
            center(text,mid,90,i==3 || i==4?COPPER:PAPER);
            if(i>0) rect(mid-21,78,1,19,BUTTON);
        }
        if(my>=72 && my<103 && mx>=10 && mx<300)
            hint="窑耗电 3，切砖耗电 1 · 岩代表深板岩";
        var r=view.route;
        String rule=!view.dual?"双仓查询":r==null?(view.off?"双仓未启用":"双仓调度"):
            (r.operation().equals("split")?"分送":"提货")+"  #"+r.left()+" / #"+r.right()+"  位 "+r.slot()+
            (r.operation().equals("split")?"  容 "+r.policy():"  "+FILTER[FILTERS.indexOf(r.policy())]);
        label(rule,10,111,PAPER);
        String next=r==null?"":r.next()<0?"暂无可用仓":"下一仓  #"+r.next();
        label(next,300-o.b(next),111,MINT);
        label("A",10,129,COPPER);
        field(A,20,125,32,"A 仓编号 · 平局优先");
        label("B",58,129,COPPER);
        field(B,68,125,32,"B 仓编号");
        label("仓位",106,129,MUTED);
        field(SLOT,128,125,57,"同仓位 0 到 99999999");
        label("容量",191,129,MUTED);
        field(CAP,213,125,32,"分送容量 1 到 4096");
        button("stock","查库存",250,125,50,0,"I · 查询两个仓号的指定仓位");
        cell(view.left,10,view.get(A));
        cell(view.right,158,view.get(B));
        if(view.dual) {
            button("split","分送",10,181,62,0,"J · 向较空仓分送，容量由上方数字指定");
            button("collect","提货",76,181,62,0,"H · 从较多仓提货，遵循右侧过滤");
            button("filter","过滤  "+FILTER[FILTERS.indexOf(view.filter())],142,181,84,0,"F · 切换提货过滤，再选提货应用");
        } else label("Demo 9   /   仅支持查货和直出",10,185,MUTED);
        button("direct","直出",230,181,70,0,"X · 清除当前出货规则，改送东桶");
        rect(10,202,290,1,BUTTON);
        if(proposed!=null) {
            rect(10,178,290,44,CARD);
            label("/chronon "+view.command(proposed),16,185,COPPER);
            label("修改共享工坊设置？",16,205,PAPER);
            button("confirm","确认 Enter",157,201,70,COPPER,"");
            button("cancel","取消 Esc",231,201,63,0,"");
        } else {
            long age=lastReply==0?0:Math.max(0,(System.nanoTime()-lastReply)/1_000_000_000L);
            String line=notice!=null?notice:view.error!=null?view.error:view.busy()?"等候服务端回执…":
                focus>=0?"数字输入   Tab 下一项   Enter 应用   Esc 取消":
                hint!=null?hint:"最近回执 "+age+" 秒前     Tab 编辑     Esc 关闭";
            label(line,10,211,notice!=null || view.error!=null?ALERT:MUTED);
        }
        gui=null;
    }
    @Override public void a(fhz g,int mouseX,int mouseY,float partialTick) {
        layout(g,mouseX,mouseY);
    }
}

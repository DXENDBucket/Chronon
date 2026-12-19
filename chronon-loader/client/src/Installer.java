package dev.chronon.client;

import java.awt.*;
import java.awt.image.BufferedImage;
import java.nio.file.*;
import java.util.concurrent.ExecutionException;
import javax.imageio.ImageIO;
import javax.swing.*;
import javax.swing.border.EmptyBorder;

public final class Installer {
    private static final Color PAPER=Hourglass.PAPER, INK=Hourglass.INK;
    private final JPanel main=new JPanel(new BorderLayout());
    private final JTextField path=new JTextField();
    private final JLabel status=new JLabel("仅添加独立版本与启动库。已有同名版本会保留。");
    private final JButton install=button("安装客户端  →",true),browse=button("浏览…",false);
    private final JCheckBox online=new JCheckBox("本地文件缺失时，允许从 Mojang 下载原版客户端和版本清单",true);
    private JFrame window;

    private static JButton button(String title,boolean solid) {
        var b=new JButton(title);
        b.setForeground(solid?PAPER:INK);
        b.setBackground(solid?INK:new Color(225,225,222));
        b.setFocusPainted(true);
        b.setBorder(new EmptyBorder(11,18,11,18));
        b.setCursor(Cursor.getPredefinedCursor(Cursor.HAND_CURSOR));
        return b;
    }
    private static JPanel box(LayoutManager layout) {
        var p=new JPanel(layout);
        p.setBackground(PAPER);
        return p;
    }
    private static Path initial() {
        Path desktop=Path.of(System.getProperty("user.home"),"Desktop",".minecraft");
        String app=System.getenv("APPDATA");
        if(!Files.isDirectory(desktop.resolve("versions")) && app!=null) return Path.of(app,".minecraft");
        return desktop;
    }
    private Installer(Path selected) {
        main.add(new Hourglass("MINECRAFT  1.21.1    /    CLIENT    /    JAVA 21"),BorderLayout.NORTH);
        var form=box(new BorderLayout(0,14));
        form.setBorder(new EmptyBorder(22,28,22,28));
        var heading=box(new BorderLayout());
        var label=new JLabel("游戏目录");
        label.setFont(label.getFont().deriveFont(Font.BOLD,17f));
        label.setLabelFor(path);
        heading.add(label,BorderLayout.WEST);
        heading.add(new JLabel(Install.ID),BorderLayout.EAST);
        form.add(heading,BorderLayout.NORTH);
        var file=box(new BorderLayout(10,10));
        path.setText(selected.toString());
        path.setCaretPosition(0);
        path.setBorder(BorderFactory.createCompoundBorder(BorderFactory.createLineBorder(new Color(182,182,179)),
                                                          new EmptyBorder(8,10,8,10)));
        file.add(path);
        file.add(browse,BorderLayout.EAST);
        online.setOpaque(false);
        file.add(online,BorderLayout.SOUTH);
        form.add(file);
        var bottom=box(new BorderLayout(0,12));
        var line=box(new BorderLayout(12,0));
        status.setFont(status.getFont().deriveFont(13f));
        bottom.add(status,BorderLayout.NORTH);
        line.add(new JLabel("安装后刷新启动器，选择 Chronon 版本。"));
        line.add(install,BorderLayout.EAST);
        bottom.add(line);
        form.add(bottom,BorderLayout.SOUTH);
        main.add(form);
        browse.addActionListener(e->{
            var chooser=new JFileChooser(path.getText());
            chooser.setDialogTitle("选择 .minecraft 目录");
            chooser.setFileSelectionMode(JFileChooser.DIRECTORIES_ONLY);
            chooser.setFileHidingEnabled(false);
            if(chooser.showOpenDialog(main)==JFileChooser.APPROVE_OPTION)
                path.setText(chooser.getSelectedFile().getAbsolutePath());
        });
        install.addActionListener(e->start());
    }
    private void busy(boolean on) {
        for(Component c:new Component[]{install,online,path,browse}) c.setEnabled(!on);
        window.setDefaultCloseOperation(on?WindowConstants.DO_NOTHING_ON_CLOSE:WindowConstants.DISPOSE_ON_CLOSE);
    }
    private void start() {
        String target=path.getText();
        if(target.isBlank()) { status.setText("请先选择 .minecraft 目录"); return; }
        boolean download=online.isSelected();
        busy(true);
        status.setForeground(INK);
        status.setText("正在检查本地版本…");
        new SwingWorker<Void,String>() {
            protected Void doInBackground() throws Exception {
                Install.run(Path.of(target),download,this::publish);
                return null;
            }
            protected void process(java.util.List<String> list) { status.setText(list.getLast()); }
            protected void done() {
                try {
                    get();
                    window.setDefaultCloseOperation(WindowConstants.DISPOSE_ON_CLOSE);
                    install.setText("完成  ✓");
                    for(var listener:install.getActionListeners()) install.removeActionListener(listener);
                    install.addActionListener(e->window.dispose());
                    install.setEnabled(true);
                } catch(ExecutionException e) {
                    busy(false);
                    status.setForeground(new Color(150,40,30));
                    status.setText("安装未完成，请检查路径、文件或网络。");
                    JOptionPane.showMessageDialog(window,e.getCause().getMessage(),"Chronon",JOptionPane.ERROR_MESSAGE);
                } catch(InterruptedException e) {
                    busy(false);
                    Thread.currentThread().interrupt();
                }
            }
        }.execute();
    }
    private void open() {
        window=new JFrame("Chronon Loader  /  Demo "+Glass.DEMO);
        window.setIconImage(Hourglass.icon());
        window.setContentPane(main);
        window.setDefaultCloseOperation(WindowConstants.DISPOSE_ON_CLOSE);
        window.getRootPane().setDefaultButton(install);
        window.pack();
        window.setResizable(false);
        window.setLocationRelativeTo(null);
        window.setVisible(true);
    }
    private void preview(Path out) {
        main.setSize(main.getPreferredSize());
        layout(main);
        var img=new BufferedImage(main.getWidth(),main.getHeight(),BufferedImage.TYPE_INT_RGB);
        var g=img.createGraphics();
        g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING,RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
        main.printAll(g);
        g.dispose();
        try(var stream=Files.newOutputStream(out,StandardOpenOption.CREATE_NEW)) {
            ImageIO.write(img,"PNG",stream);
        } catch(java.io.IOException e) { throw new java.io.UncheckedIOException(e); }
    }
    private static void layout(Container p) {
        p.doLayout();
        for(var c:p.getComponents()) if(c instanceof Container child) layout(child);
    }
    public static void main(String[] args) throws Exception {
        if((args.length==2 || args.length==3 && args[2].equals("--offline")) && args[0].equals("--install")) {
            Install.run(Path.of(args[1]),args.length==2,System.out::println);
            return;
        }
        if(args.length!=0 && !(args.length==2 && args[0].equals("--preview")))
            throw new IllegalArgumentException("--install <.minecraft> [--offline] | --preview <new.png>");
        EventQueue.invokeAndWait(()->{
            var font=new javax.swing.plaf.FontUIResource("Dialog",Font.PLAIN,14);
            for(String k:new String[]{"Button","Label","CheckBox","TextField"}) UIManager.put(k+".font",font);
            if(args.length==0) new Installer(initial()).open();
            else new Installer(Path.of("D:/Games/.minecraft")).preview(Path.of(args[1]));
        });
    }
}

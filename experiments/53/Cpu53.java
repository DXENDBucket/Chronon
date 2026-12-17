package research.line;

import java.io.IOException;
import java.nio.file.*;

final class Cpu53 {
    private static native int processor();
    private static native long cycles();
    private static native long affinity(long mask);

    static Thread thread;
    static long high,low,original,current,base;
    static int cpu;
    static String script;
    static char mode='U';
    static final StringBuilder rows=new StringBuilder("tick,mode,first,last,cycles\n");

    static void start() throws IOException {
        thread=Thread.currentThread();
        var config=Files.readAllLines(Path.of("cpu.txt"));
        high=Long.parseLong(config.get(0));
        low=Long.parseLong(config.get(1));
        script=config.get(2);
        Bench49.check(high>0 && low>0 && (high&low)==0 && script.length()==544,"cpu config");
        System.load(Path.of("cpu.dll").toAbsolutePath().toString());
    }

    static void before(int tick) {
        Bench49.check(thread==Thread.currentThread(),"wrong owner");
        char next=script.charAt(tick-60);
        if (mode!=next) {
            long wanted=switch(next) {
                case 'H' -> high;
                case 'L' -> low;
                case 'U' -> original;
                default -> throw new IllegalArgumentException("unknown mode");
            };
            long previous=affinity(wanted);
            Bench49.check(previous>0,"set mask failed");
            if (original==0) {
                original=previous;
                Bench49.check(((high|low)&original)==(high|low),"unexpected original mask");
            } else Bench49.check(previous==current,"external affinity change");
            current=wanted;
            mode=next;
        }
        cpu=processor();
        base=cycles();
    }

    static void after(int tick) {
        long end=cycles();
        int last=processor();
        Bench49.check(base>=0 && end>=base && cpu>=0 && last>=0,"counter");
        if (mode!='U') Bench49.check((current&(1L<<cpu))!=0 && (current&(1L<<last))!=0,"mask");
        rows.append(tick).append(',').append(mode).append(',').append(cpu).append(',')
            .append(last).append(',').append(end-base).append('\n');
    }

    static void finish() throws IOException {
        Bench49.check(original>0,"missing original");
        if (current!=original) Bench49.check(affinity(original)==current,"restore");
        Files.writeString(Path.of("cpu.csv"),rows);
        Files.writeString(Path.of("original.txt"),Long.toString(original));
    }
}

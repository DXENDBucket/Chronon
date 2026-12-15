package dev.chronon.meter;

import java.util.Arrays;
import java.util.Locale;

record TickWindow(int count, double mean, long p50, long p95, long p99, long max, int over50) {
    static TickWindow read(long[] history) {
        // The server owns the live ring. Never sort it or change the next eviction.
        long[] sorted = Arrays.stream(history).filter(t -> t > 0).sorted().toArray();
        int n = sorted.length;
        if (n == 0) return new TickWindow(0, 0, 0, 0, 0, 0, 0);
        double sum = 0;
        int over = 0;
        for (long t : sorted) {
            sum += t;
            if (t > 50_000_000L) over++;
        }
        return new TickWindow(n, sum / n, quantile(sorted, 50), quantile(sorted, 95),
                quantile(sorted, 99), sorted[n - 1], over);
    }

    private static long quantile(long[] sorted, int percent) {
        return sorted[(sorted.length * percent - 1) / 100];
    }

    String message() {
        if (count == 0) return "[Chronon] 暂无已完成的服务端 Tick";
        return String.format(Locale.ROOT,
                "[Chronon] n=%d | ms/tick | mean %.3f | P50 %.3f | P95 %.3f | P99 %.3f | max %.3f | >50 ms %d/%d",
                count, mean / 1e6, p50 / 1e6, p95 / 1e6, p99 / 1e6, max / 1e6, over50, count);
    }
}

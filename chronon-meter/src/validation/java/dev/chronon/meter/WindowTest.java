package dev.chronon.meter;

import java.util.Arrays;

public final class WindowTest {
    public static void main(String[] args) {
        if (TickWindow.read(new long[100]).count() != 0) throw new AssertionError("startup");
        long[] partial = {0, 50_000_000, 0, 50_000_001, 1};
        TickWindow early = TickWindow.read(partial);
        if (early.count() != 3 || early.p50() != 50_000_000 || early.over50() != 1
                || early.max() != early.p99()) throw new AssertionError(early);
        long[] history = new long[100];
        for (int i = 0; i < 100; i++) history[i] = (100L - i) * 1_000_000L;
        long[] original = history.clone();
        TickWindow full = TickWindow.read(history);
        if (!Arrays.equals(history, original) || full.count() != 100 || full.mean() != 50_500_000
                || full.p50() != 50_000_000 || full.p95() != 95_000_000 || full.p99() != 99_000_000
                || full.max() != 100_000_000 || full.over50() != 50 || !full.message().contains("mean 50.500"))
            throw new AssertionError(full);
        System.out.println("TickWindow OK");
    }
}

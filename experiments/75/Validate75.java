import java.util.SplittableRandom;

public final class Validate75 {
    private static final int TICKS = 128;

    public static void main(String[] args) {
        require(args.length == 1 && args[0].length() == 1, "expected one job: 0..3");
        int job = args[0].charAt(0) - '0';
        require(job >= 0 && job <= 3, "job must be 0..3");
        System.out.println("job,n,width,seed,ticks,made,hash,splits,merges,checks");
        for (int n:new int[]{128,1024}) for (int width:new int[]{8,64,256}) if (n>=width)
            for (int k=1;k<=8;k++) run(job,n,width,job*8+k);
    }

    private static void run(int job, int n, int width, int seed) {
        Line71.Eager ref = new Line71.Eager(n);
        for (int i = 0; i < n; i++) {
            ref.put(i, 16);
            ref.power(i, true);
            ref.save(i);
        }
        Packed75 packed = new Packed75(n, width, Packed75.pack(16, 0, 0, true, false, false));
        SplittableRandom rng = new SplittableRandom(seed);
        Digest listener = new Digest();
        int checks = compare(ref, packed, seed, 0, "initial");
        int[] invalid = {65, 65 << 7, 9 << 14, 1 << 14, 1 << 21, -1};
        for (int state : invalid) {
            rejects(IllegalArgumentException.class, () -> packed.write(width - 1, state));
            require(packed.expanded == 0 && packed.changes == 0 && packed.made == 0
                    && packed.hash == 0, "invalid write changed metadata");
            checks += compare(ref, packed, seed, 0, "invalid write");
        }

        int made = 0;
        long hash = 1;
        for (int t = 1; t <= TICKS; t++) {
            if (t == 9) {
                ref.power(0, false);
                mirror(ref, packed, 0);
                ref.takeOrFill(1, 64);
                mirror(ref, packed, 1);
                require(packed.expanded == 1, "local edits must split exactly one page");
            } else if (t == 17) {
                ref.power(0, true);
                mirror(ref, packed, 0);
            } else if (t >= 18) {
                edit(ref, packed, rng);
            }
            packed.compact();
            checks += compare(ref, packed, seed, t - 1, "before tick");

            packed.tick();
            listener.reset();
            ref.tick(listener);
            require(listener.pending == -1 && packed.hash == listener.hash
                    && packed.made == listener.made, "delivery mismatch: seed=" + seed + " tick=" + t);
            if (t <= 8) require(listener.made == (t == 8 ? n : 0), "synchronous delivery");
            made += listener.made;
            hash = 31 * hash + listener.hash;
            checks += compare(ref, packed, seed, t, "after tick");

            if (t == 16) {
                require(!ref.powered(0) && ref.work(0) == 0 && ref.qty(0) == 15
                        && ref.output(0) == 1, "paused slot advanced");
                require(ref.work(1) == 8 && ref.qty(1) == 15 && ref.output(1) == 64,
                        "full output did not stall delivery");
                ref.takeOrFill(1, 0);
                mirror(ref, packed, 1);
            } else if (t == 17) {
                require(ref.powered(0) && ref.work(0) == 1, "paused slot did not resume");
                require(ref.qty(1) == 14 && ref.output(1) == 1 && ref.work(1) == 0,
                        "cleared output did not release stalled delivery");
                for (int i = 0; i < width; i++) {
                    ref.replace(i, 16);
                    ref.takeOrFill(i, 0);
                    ref.save(i);
                    mirror(ref, packed, i);
                }
                int changes = packed.changes;
                packed.compact();
                require(packed.expanded == 0 && packed.changes == changes + 1, "page did not merge");
            } else if (t >= 18) {
                edit(ref, packed, rng);
            }
            packed.compact();
            checks += compare(ref, packed, seed, t, "after edits");
        }
        // Each split adds one expanded page; each merge removes one.
        int merges = (packed.changes - packed.expanded) / 2;
        int splits = packed.changes - merges;
        require(merges > 0 && splits - merges == packed.expanded, "invalid page counts");
        var finalState=packed.open();
        require(finalState.time()==TICKS,"handover clock");
        for (int i=0;i<n;i++) require(Packed75.read(ref,i)==Packed75.read(finalState,i),"handover drift");
        handover(width);
        System.out.println(job + "," + n + "," + width + "," + seed + "," + TICKS + ","
                + made + "," + hash + "," + splits + "," + merges + "," + checks);
    }

    private static void edit(Line71.Eager ref, Packed75 packed, SplittableRandom rng) {
        int count = 1 + rng.nextInt(8);
        for (int k = 0; k < count; k++) {
            int i = rng.nextInt(ref.n);
            switch (rng.nextInt(7)) {
                case 0 -> ref.power(i, !ref.powered(i));
                case 1 -> ref.put(i, rng.nextInt(65));
                case 2 -> ref.replace(i, rng.nextInt(65));
                case 3 -> ref.takeOrFill(i, rng.nextBoolean() ? 64 : 0);
                case 4 -> ref.replaceBarrel(i, rng.nextInt(65));
                case 5, 6 -> ref.save(i);
                default -> throw new AssertionError("edit selector");
            }
            mirror(ref, packed, i);
        }
    }

    private static void mirror(Line71.Eager ref, Packed75 packed, int i) {
        packed.write(i, Packed75.read(ref, i));
    }

    private static int compare(Line71.Eager ref, Packed75 packed, int seed, int time, String phase) {
        require(ref.time() == time && packed.n == ref.n, "size or clock mismatch");
        for (int i = 0; i < ref.n; i++) {
            int v = packed.get(i);
            if ((v & 127) != ref.qty(i) || ((v >>> 7) & 127) != ref.output(i)
                    || ((v >>> 14) & 15) != ref.work(i) || ((v & (1 << 18)) != 0) != ref.powered(i)
                    || ((v & (1 << 19)) != 0) != ref.dirty(i)
                    || ((v & (1 << 20)) != 0) != ref.sinkDirty(i) || (v >>> 21) != 0) {
                throw new AssertionError(phase + ": seed=" + seed + " time=" + time + " slot=" + i);
            }
        }
        return ref.n;
    }

    private static final class Digest implements Line71.Hooks {
        long hash;
        int made, pending, last;

        void reset() {
            hash = 1;
            made = 0;
            pending = last = -1;
        }

        public boolean cancel(Line71 world, int i) {
            require(pending == -1 && i > last, "Before order");
            pending = i;
            hash = 31 * hash + i;
            return false;
        }

        public void finished(Line71 world, int i) {
            require(pending == i, "Finished without matching Before");
            pending = -1;
            last = i;
            hash = 31 * hash + i;
            made++;
        }
    }

    private static void handover(int width) {
        int n = 2 * width;
        int initial = Packed75.pack(1, 0, 7, true, false, false);
        Packed75 old = new Packed75(n, width, initial,7);
        Line71.Eager live = old.open();
        require(live.time() == 7 && live.n == n, "handover size or clock");
        for (int i = 0; i < n; i++) state(live, i, 1, 0, 7, false, false);

        var events=new Line71.Hooks() {
            int before, finished;

            private int slot(int event) {
                return event < width ? event : event + 1;
            }

            public boolean cancel(Line71 world, int i) {
                require(world == live && before == finished && before < n - 1
                        && i == slot(before), "handover Before order");
                state(world, i, 1, 0, 8, true, false);
                before++;
                return false;
            }

            public void finished(Line71 world, int i) {
                require(world == live && before == finished + 1 && i == slot(finished),
                        "handover Finished order");
                state(world, i, 0, 1, 0, true, true);
                if (i == width - 1) {
                    state(world, width, 1, 0, 7, false, false);
                    world.put(width, 0);
                }
                finished++;
            }
        };
        live.tick(events);
        require(events.before==n-1 && events.finished==n-1,"missing callback");
        require(live.time() == 8, "handover tick clock");
        int delivered = 0;
        for (int i = 0; i < n; i++) {
            state(live, i, 0, i == width ? 0 : 1, 0, true, i != width);
            delivered += live.output(i);
        }
        require(delivered == n - 1, "handover delivery count");
        for (int i = 0; i < n; i++) {
            int slot = i;
            rejects(IllegalStateException.class, () -> old.get(slot));
            rejects(IllegalStateException.class, () -> old.write(slot, initial));
        }
        rejects(IllegalStateException.class, old::compact);
        rejects(IllegalStateException.class, old::tick);
        rejects(IllegalStateException.class, () -> old.open());
    }

    private static void state(Line71 w, int i, int in, int out, int work, boolean dirty, boolean stored) {
        if (w.qty(i) != in || w.output(i) != out || w.work(i) != work || !w.powered(i)
                || w.dirty(i) != dirty || w.sinkDirty(i) != stored) {
            throw new AssertionError("handover state at slot " + i);
        }
    }

    private static void rejects(Class<? extends RuntimeException> type, Runnable action) {
        try {
            action.run();
        } catch (RuntimeException ex) {
            if (type.isInstance(ex)) return;
            throw new AssertionError("expected " + type.getSimpleName(), ex);
        }
        throw new AssertionError("expected " + type.getSimpleName());
    }

    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }
}

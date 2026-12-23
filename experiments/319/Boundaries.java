package chronon.live;

import java.util.ArrayDeque;
import java.util.List;
import java.util.concurrent.CompletableFuture;

/** Deterministic counterexamples, no claims about elapsed nanoseconds in the game. */
public final class Boundaries {
    record Result(int attempts, String next) {}

    // A and B are held throughout this budget, then both become eligible.
    static Result window(int cost) {
        var q = new ArrayDeque<>(List.of("A", "B"));
        int now = 0, attempts = 0;
        while (now < 10) {
            q.addLast(q.removeFirst());
            now += cost;
            attempts++;
        }
        return new Result(attempts, q.getFirst());
    }

    public static void main(String[] args) {
        var slow = window(3);
        var fast = window(2);
        if (!slow.equals(new Result(4, "A")) || !fast.equals(new Result(5, "B")))
            throw new AssertionError();
        System.out.println(slow + " -> " + fast);

        // A different call site retaining the dependent stage can suppress the action.
        var q = new ArrayDeque<Runnable>();
        var f = CompletableFuture.<Void>completedFuture(null);
        var trace = new StringBuilder();
        var exposed = f.thenRunAsync(() -> trace.append("action"), q::addLast);
        exposed.whenComplete((ok, error) -> trace.append(error.getClass().getSimpleName()));
        if (!exposed.cancel(false)) throw new AssertionError();
        q.removeFirst().run();
        if (!trace.toString().equals("CancellationException")) throw new AssertionError(trace);
        trace.setLength(0);
        if (!Retry.submit(f, () -> trace.append("action"), q::addLast,
                         (ok, error) -> trace.append("/observed"), true)) throw new AssertionError();
        q.removeFirst().run();
        if (!trace.toString().equals("action/observed")) throw new AssertionError(trace);
        System.out.println("exposed and cancelled -> CancellationException, private -> " + trace);
    }
}

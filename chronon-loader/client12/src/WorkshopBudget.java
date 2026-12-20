package dev.chronon.client;

/** UI admission only. No queues, timers, implicit retries or changes to server throttling. */
public final class WorkshopBudget {
    private static final long PERIOD=1_100_000_000L;
    private static final int CAPACITY=8;
    private long next;
    private boolean initialized;

    public static int cost(boolean inspect,String action,Workshop view) {
        if(inspect) return 1;
        return switch(action) {
            case "refresh" -> view.dual?3:2;
            case "stock" -> view.get(Workshop.A)==view.get(Workshop.B)?1:2;
            default -> 1;
        };
    }

    /** Zero admits the entire batch, otherwise no commands are sent or retained. */
    public int admit(long now,int count) {
        if(count<1 || count>3) throw new IllegalArgumentException("batch size");
        long backlog=initialized?Math.max(0,next-now):0;
        long excess=backlog+(count-CAPACITY)*PERIOD;
        if(excess>0) return (int)((excess+999_999_999L)/1_000_000_000L);
        next=now+backlog+count*PERIOD;
        initialized=true;
        return 0;
    }
}

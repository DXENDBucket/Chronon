// A delivery consumes the current press. With an empty source, at most two are left.
    // State 0 has both stages occupied, 1 has only the press and 2 has neither.
    private static int emptied;
    static int pipeExit,pressExit;

    static boolean canDrain() {
        return TAIL170 && owned && stock==0 && !loading && emptied<2;
    }

    static boolean complete() {
        return TAIL170 && emptied==2;
    }

    static boolean noCooldown() {
        return TAIL170 && running && emptied==1;
    }

    private static void settle(int i,long now) {
        var hopper=hoppers[i];
        ItemStack gone;
        Phase103.internal=true;
        try {
            if (emptied==0) {
                // Consume the press and move the (identical) hopper unit into it.
                // No attempt to take another item can succeed. Drop the raw cache now.
                load(source(i),i);
                gone=hopper.removeItemNoUpdate(0);
                pipeExit++;
            } else {
                // The last event has returned. No further item is in flight.
                gone=machines[i].removeItemNoUpdate(0);
                ((Phase103.Press)(Object)machines[i]).chronon$work(0);
                ((Pipe100)(Object)hopper).chronon$step(now,0);
                pressExit++;
            }
        } finally { Phase103.internal=false; }
        check(gone.getCount()==1 && plain(gone),"unexpected terminal inventory");
    }

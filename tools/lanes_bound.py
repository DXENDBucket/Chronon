"""Optimistic two-stage completion times for a fixed trace of ordered writes."""


def earliest(jobs, *, serial=True):
    """Yield earliest ordered output times for (release, compute, output) jobs.

    Compute runs on one worker (or arbitrarily many if serial=False). Output
    runs in input order on a separate single worker. Release times must be
    nondecreasing. All costs are nonnegative and resources start empty.

    For any prefix, all its compute work must finish before the last output in
    that prefix can start. With one worker, max_{k<=i}(r_k + sum_{k..i} c)
    bounds that event from below, even for a preemptive, out-of-order schedule.
    FIFO attains every prefix bound at once. Starting each ordered output as
    soon as both dependencies permit is therefore optimal by induction.
    """
    last=compute_end=output_end=0
    for release,compute,output in jobs:
        if release<last or min(compute,output)<0:
            raise ValueError("out-of-order release or negative cost")
        last=release
        compute_end=(max(compute_end,release) if serial else release)+compute
        output_end=max(output_end,compute_end)+output
        yield output_end

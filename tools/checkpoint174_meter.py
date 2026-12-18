"""Read Windows volume and hard-fault counters from a separate sampler. No per-tick OS query."""
from contextlib import contextmanager
import ctypes as ct
import threading
import time

NAMES=("write_Bps","writes_ps","wait_s","disk_queue","page_reads_ps","pages_in_ps","avail_MiB")


class Reading(ct.Structure):
    _fields_=[("status",ct.c_ulong),("number",ct.c_double)]


@contextmanager
def meter(path):
    disk=r"\LogicalDisk("+path.resolve().drive+")"
    labels=[disk+r"\Disk Write Bytes/sec",disk+r"\Disk Writes/sec",
            disk+r"\Avg. Disk sec/Write",disk+r"\Current Disk Queue Length",
            r"\Memory\Page Reads/sec",r"\Memory\Pages Input/sec",r"\Memory\Available MBytes"]
    pdh=ct.WinDLL("pdh")
    handle=ct.c_void_p()
    def check(rc):
        if rc: raise OSError("pdh "+hex(rc&0xffffffff))
    check(pdh.PdhOpenQueryW(None,0,ct.byref(handle)))
    try:
        cs=[]
        for name in labels:
            c=ct.c_void_p()
            check(pdh.PdhAddEnglishCounterW(handle,ct.c_wchar_p(name),0,ct.byref(c)))
            cs.append(c)
        check(pdh.PdhCollectQueryData(handle))
        samples=[]
        errors=[]
        stop=threading.Event()
        def run():
            try:
                while not stop.wait(.50):
                    start=time.time_ns()
                    check(pdh.PdhCollectQueryData(handle))
                    nums=[]
                    for c in cs:
                        value=Reading()
                        check(pdh.PdhGetFormattedCounterValue(c,0x200,None,ct.byref(value)))
                        if value.status not in (0,1):
                            raise OSError("counter "+hex(value.status))
                        nums.append(value.number)
                    samples.append((start,time.time_ns(),*nums))
            except Exception as exc:
                errors.append(exc)
        task=threading.Thread(target=run)
        task.start()
        try:
            yield samples
        finally:
            stop.set()
            task.join()
        if errors: raise errors[0]
    finally:
        pdh.PdhCloseQuery(handle)

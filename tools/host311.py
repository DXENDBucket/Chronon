"""Passive Get*Times from a separate sampler thread. Keep counts, never process identities."""
import ctypes as ct
from ctypes import wintypes as w
import threading
import time
from contextlib import contextmanager
from unittest.mock import patch


@contextmanager
def observe(base,home):
    k=ct.WinDLL("kernel32",use_last_error=True)
    signal=threading.Event()
    readings=[]
    handles={}
    def now():
        idle,kernel,user=(ct.c_ulonglong() for _ in range(3))
        if not k.GetSystemTimes(ct.byref(idle),ct.byref(kernel),ct.byref(user)):
            raise ct.WinError(ct.get_last_error())
        return idle.value,kernel.value+user.value
    def cpu(handle):
        values=[ct.c_ulonglong() for _ in range(4)]
        cycles=ct.c_ulonglong()
        if not k.GetProcessTimes(w.HANDLE(handle),*(ct.byref(x) for x in values)):return None
        if not k.QueryProcessCycleTime(w.HANDLE(handle),ct.byref(cycles)):return None
        return values[2].value+values[3].value,cycles.value
    def sampler():
        while not signal.wait(.25):
            if len(handles)!=3:continue
            start=time.perf_counter_ns()
            wall=time.time_ns()
            idle,total=now()
            values=[cpu(handles[r]) for r in ("server","home","away")]
            if all(values):readings.append((wall,start,idle,total,*sum(values,()),time.perf_counter_ns()-start))
    server=base.b.Server
    client=base.online.client.Client
    start_server=server.__enter__
    start_client=client.__enter__
    def ready(s):
        result=start_server(s)
        handles["server"]=int(s.proc._handle)
        return result
    def launched(c):
        result=start_client(c)
        handles["away" if c.folder.name=="ChrononTwo" else "home"]=int(c.child.process)
        return result
    thread=threading.Thread(target=sampler,daemon=True)
    with patch.object(server,"__enter__",ready),patch.object(client,"__enter__",launched):
        thread.start()
        try:yield
        finally:
            signal.set()
            thread.join()
    if len(readings)<200:raise RuntimeError("CPU sampling incomplete")
    with (home/"machine.csv").open("w",encoding="ascii",newline="\n") as file:
        print("epoch,ns,idle,total,server,server_cycles,home,home_cycles,away,away_cycles,cost",file=file)
        for row in readings:print(*row,sep=",",file=file)

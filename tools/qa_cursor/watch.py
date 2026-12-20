"""Passive Windows check, explicitly enabled only for QA. Collect no coordinates or user events."""
import ctypes as ct
from ctypes import wintypes as w
import threading
import time


class Watch:
    def __init__(self):
        self.user=ct.WinDLL("user32",use_last_error=True)
        self.samples=self.limited=self.errors=0
        self.gap=0
        self.stop=threading.Event()
        self.worker=threading.Thread(target=self.poll,daemon=True)

    def poll(self):
        rect=w.RECT()
        last=time.perf_counter_ns()
        while True:
            now=time.perf_counter_ns()
            self.gap=max(self.gap,now-last)
            last=now
            self.samples+=1
            if not self.user.GetClipCursor(ct.byref(rect)):
                self.errors+=1
            else:
                a,b,width,height=(self.user.GetSystemMetrics(i) for i in (76,77,78,79))
                if (rect.left,rect.top,rect.right,rect.bottom)!=(a,b,a+width,b+height):
                    self.limited+=1
            if self.stop.wait(.005):return

    def __enter__(self):
        self.worker.start()
        return self

    def __exit__(self,*exc):
        self.stop.set()
        self.worker.join()
        print("GetClipCursor samples",self.samples,"limited",self.limited,"errors",self.errors,flush=True)

    def report(self):
        return dict(samples=self.samples,limited=self.limited,errors=self.errors,max_gap_ns=self.gap)

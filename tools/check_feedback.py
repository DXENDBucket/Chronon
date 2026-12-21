"""Run the same two Java observers as the isolated server without a game or desktop."""
from pathlib import Path
import tempfile
import subprocess
import lab

if __name__=="__main__":
    local=lab.ROOT/".local"
    local.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=local) as folder:
        tests=("310/Prefix","311/ReceiptProbe")
        sources=[lab.ROOT/"experiments"/(test+end+".java") for test in tests for end in ("","Check")]
        subprocess.run([lab.BIN/"javac","-proc:none","-d",folder,*sources],check=True)
        for test in tests:
            subprocess.run([lab.BIN/"java","-cp",folder,"chronon.live."+test.split("/")[1]+"Check"],check=True)

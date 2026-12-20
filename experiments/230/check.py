"""Compile a test-only oracle outside the server build."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools"))
from near230_runs import EXP,lab

access="--add-exports=java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED"
with tempfile.TemporaryDirectory() as td:
    subprocess.run([lab.BIN/"javac",access,"-d",td,EXP/"Near.java",EXP/"CheckNear.java"],check=True)
    subprocess.run([lab.BIN/"java",access,"-Dnear230=live","-cp",td,"chronon.live.CheckNear"],check=True)

"""Build lab jars without launching a server."""
from run import build
from lab import LIB, NF, WORK

if __name__ == "__main__":
    if not (WORK/NF).is_dir():
        raise SystemExit("Prepare the isolated server first with python tools/lab.py")
    build()

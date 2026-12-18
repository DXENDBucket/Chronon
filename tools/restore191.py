"""Cold-store a sealed Demo 5 world. Restore only to a new, complete, matching installation."""
import argparse
import importlib.util
import os
from pathlib import Path
import shutil
import tempfile

import vault190 as v

LIVE=Path(__file__).resolve().parents[1]/"chronon-loader/industrial/live.py"
spec=importlib.util.spec_from_file_location("demo5",LIVE)
rt=importlib.util.module_from_spec(spec)
spec.loader.exec_module(rt)


def separate(home,store):
    home=home.resolve()
    store=store.resolve()
    v.require(not home.is_relative_to(store) and not store.is_relative_to(home),"overlap")
    return home,store


def verified(home):
    lock=rt.verify(home)
    v.require(lock["files"]["live.py"]==rt.digest(LIVE),"launcher version")
    v.require((home/"prepared").is_file(),"not prepared")
    return lock


def backup(home,store):
    home,store=separate(home,store)
    with rt.exclusive(home):
        verified(home)
        v.require(not (home/"session.open").exists(),"unclean shutdown")
        rt.checked(home,True)
        source=rt.checked(home,False)
        canonical,files=v.sealed(home)
        v.require(source==canonical,"wrong generation")
        store.mkdir(exist_ok=True)
        vault=store/rt.digest(home/"install.json")
        return v.snapshot(source,vault,"span",files)


def publish(stage,home,target,lock):
    # The complete world is already verified. Windows may prevent renaming
    # a directory containing jars. Keep the installation unbootable until
    # the seal, world and binary validation have all completed.
    target.mkdir()
    marker=target/"session.open"
    marker.write_text("Incomplete restore. Do not start or remove this marker.",encoding="ascii")
    for name in [*lock["files"],"install.json","eula.txt","prepared"]:
        dst=target/name
        v.require(dst.resolve().is_relative_to(target.resolve()),"invalid install path")
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(home/name,dst)
    (stage/"world").rename(target/"world")
    verified(target)
    rt.seal(target)
    rt.checked(target,True)
    marker.unlink()


def restore(home,store,target,key):
    home,store=separate(home,store)
    target=Path(os.path.abspath(target))
    v.require(not target.exists() and not target.is_symlink(),"use new destination")
    for other in (home,store):
        v.require(not target.resolve().is_relative_to(other),"nested target")
    # This reads binaries and license acceptance from a trusted compatible
    # installation. Nothing in its live world is eligible to repair a backup.
    with rt.exclusive(home):
        lock=verified(home)
        vault=store/rt.digest(home/"install.json")
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            fresh=Path(tmp)/"fresh"
            fresh.mkdir()
            v.recover(vault,fresh/"world",v.identifier(key))
            publish(fresh,home,target,lock)
    return target


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest="command",required=True)
    for name in ("save","restore"):
        cmd=commands.add_parser(name)
        cmd.add_argument("home",type=Path)
        cmd.add_argument("store",type=Path)
        if name=="restore":
            cmd.add_argument("key")
            cmd.add_argument("target",type=Path)
    args=parser.parse_args()
    if args.command=="save":
        print(backup(args.home,args.store))
    else:
        print(restore(args.home,args.store,args.target,args.key))

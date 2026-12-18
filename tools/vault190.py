"""Experimental sealed world store. Single writer, immutable input, fresh restore destinations only."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import ntpath
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import stat
import tempfile

METHODS={"copy":None,"file":0,"sector":4096,"extent":16384,"span":4096}


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def identifier(s):
    require(isinstance(s,str) and re.fullmatch("[a-f0-9]{64}",s),"bad generation key")
    return s


def plain(path,folder=False):
    mode=path.lstat()
    require((stat.S_ISDIR if folder else stat.S_ISREG)(mode.st_mode) and
            not getattr(mode,"st_file_attributes",0)&stat.FILE_ATTRIBUTE_REPARSE_POINT,"not a plain entry")
    return path


def safe(name):
    reserved=getattr(ntpath,"isreserved",lambda part: PureWindowsPath(part).is_reserved())
    for part in name.split("/"):
        require(part and part[-1] not in ". " and not any(c in part for c in ":\\") and
                not reserved(part),"unsafe path")
    return name


def inspect(root):
    """Preserve regular files, empty directories and the complete relative path set."""
    files={}
    dirs=[]
    def visit(path):
        for p in sorted(plain(path,True).iterdir()):
            name=safe(p.relative_to(root).as_posix())
            if p.is_dir():
                dirs.append(name)
                visit(p)
            else:
                with plain(p).open("rb") as f:
                    files[name]=hashlib.file_digest(f,"sha256").hexdigest()
    visit(root)
    return files,dirs


def sealed(home):
    meta=json.loads(plain(home/"sealed.json").read_bytes())
    require(meta["install"]==sha(plain(home/"install.json").read_bytes()) and
            re.fullmatch("[a-f0-9]{32}",meta["token"]),"wrong seal")
    root=plain(home/"checkpoints",True)/meta["token"]
    return root,meta["files"]


def head(vault):
    return identifier(plain(vault/"HEAD").read_text(encoding="ascii"))


def read(vault,key):
    raw=plain(plain(vault/identifier(key),True)/"manifest").read_bytes()
    require(key==sha(raw),"bad manifest checksum")
    meta=json.loads(raw)
    require(meta["format"]==1 and meta["method"] in METHODS,"unknown format")
    for name in [*meta["dirs"],*meta["files"]]:
        safe(name)
    return meta


def checked_copy(vault,key,dest=None):
    """Always validate against this exact generation. Never search old names or merge into a target."""
    meta=read(vault,key)
    expected=(meta["files"],meta["dirs"])
    if meta["method"]=="copy":
        tree=vault/key/"tree"
        require(inspect(tree)==expected,"changed copy")
        if dest is not None:
            shutil.copytree(tree,dest)
    else:
        if dest is not None:
            dest.mkdir()
            for name in meta["dirs"]:
                (dest/name).mkdir()
        packs={}
        with ExitStack() as handles:
            for name,want in meta["files"].items():
                h=hashlib.sha256()
                with ExitStack() as output:
                    if dest is not None:
                        f=output.enter_context((dest/name).open("xb"))
                    for owner,start,n,checksum in meta["refs"][name]:
                        owner=owner or key
                        if owner not in packs:
                            path=plain(vault/identifier(owner),True)/"pack"
                            packs[owner]=handles.enter_context(plain(path).open("rb"))
                        pack=packs[owner]
                        require(start>=0 and n>0,"bad extent")
                        pack.seek(start)
                        data=pack.read(n)
                        require(len(data)==n and sha(data)==checksum,"changed block")
                        h.update(data)
                        if dest is not None:
                            f.write(data)
                require(h.hexdigest()==want,"changed file")
    if dest is not None:
        require(inspect(dest)==expected,"restore mismatch")
    return meta


def index(vault,meta,parent):
    # Resolve prior positions to the original immutable pack. No manifest delta chain on restore.
    # Coalescing discards intermediate checksums. Pay for rebuilding that dictionary on the next save.
    known={}
    with ExitStack() as handles:
        packs={}
        for name,refs in parent.get("refs",{}).items():
            for owner,start,n,checksum in refs:
                owner=owner or meta["prev"]
                if meta["method"]=="span" and name.endswith(".mca") and n>4096:
                    if owner not in packs:
                        path=plain(vault/identifier(owner),True)/"pack"
                        packs[owner]=handles.enter_context(plain(path).open("rb"))
                    f=packs[owner]
                    f.seek(start)
                    h=hashlib.sha256()
                    for i in range(0,n,4096):
                        data=f.read(min(n-i,4096))
                        h.update(data)
                        d=sha(data)
                        known[d]=[owner,start+i,len(data),d]
                    require(h.hexdigest()==checksum,"changed prior run")
                else:
                    known[checksum]=[owner,start,n,checksum]
    return known


def pack(root,stage,meta,parent,vault):
    known=index(vault,meta,parent)
    with (stage/"pack").open("xb") as writer:
        for name in meta["files"]:
            size=METHODS[meta["method"]] if name.endswith(".mca") else 0
            refs=meta["refs"][name]=[]
            run=None
            with plain(root/name).open("rb") as f:
                while data:=f.read(size or -1):
                    checksum=sha(data)
                    if checksum not in known:
                        known[checksum]=["",writer.tell(),len(data),checksum]
                        writer.write(data)
                    ref=known[checksum]
                    if meta["method"]!="span" or not size:
                        refs.append(ref)
                    elif refs and refs[-1][0]==ref[0] and refs[-1][1]+refs[-1][2]==ref[1]:
                        run.update(data)
                        refs[-1][2]+=len(data)
                        refs[-1][3]=run.hexdigest()
                    else:
                        run=hashlib.sha256(data)
                        refs.append(ref.copy())


def snapshot(root,vault,method,expected=None,hook=lambda point:None):
    require(method in METHODS,"bad method")
    require(not vault.resolve().is_relative_to(root.resolve()) and
            not root.resolve().is_relative_to(vault.resolve()),"overlapping roots")
    files,dirs=inspect(root)
    require(expected is None or files==expected,"mixed source generation")
    if not vault.exists():
        vault.mkdir()
    plain(vault,True)
    previous=head(vault) if (vault/"HEAD").exists() else None
    parent=read(vault,previous) if previous else {}
    require(not parent or parent["method"]==method,"method mismatch")
    meta=dict(format=1,method=method,prev=previous,files=files,dirs=dirs,refs={})
    with tempfile.TemporaryDirectory(dir=vault) as work:
        stage=Path(work)/"data"
        stage.mkdir()
        if method=="copy":
            shutil.copytree(root,stage/"tree")
        else:
            pack(root,stage,meta,parent,vault)
        hook("payload")
        raw=json.dumps(meta,sort_keys=True,separators=(",",":")).encode("ascii")
        key=sha(raw)
        (stage/"manifest").write_bytes(raw)
        if not (vault/key).exists():
            stage.rename(vault/key)
        hook("manifest")
        checked_copy(vault,key)
        tip=Path(work)/"tip"
        tip.write_bytes(key.encode("ascii"))
        hook("publish")
        os.replace(tip,vault/"HEAD")
    return key


def recover(vault,target,key=None):
    plain(vault,True)
    require(not target.exists() and not target.is_symlink() and
            not target.resolve().is_relative_to(vault.resolve()),"use fresh independent target")
    key=head(vault) if key is None else identifier(key)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        directory=Path(tmp)/"world"
        checked_copy(vault,key,directory)
        require(not target.exists(),"occupied")
        directory.rename(target)
    return key


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    cmds=parser.add_subparsers(dest="op",required=True)
    save=cmds.add_parser("save")
    save.add_argument("home",type=Path)
    save.add_argument("vault",type=Path)
    save.add_argument("--method",choices=METHODS,default="sector")
    get=cmds.add_parser("restore")
    get.add_argument("vault",type=Path)
    get.add_argument("target",type=Path)
    get.add_argument("--key")
    args=parser.parse_args()
    if args.op=="save":
        require(not args.vault.resolve().is_relative_to(args.home.resolve()),"store outside installation")
        source,pinned=sealed(args.home)
        print(snapshot(source,args.vault,args.method,pinned))
    else:
        print(recover(args.vault,args.target,args.key))

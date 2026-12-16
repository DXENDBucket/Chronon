"""Current-user Windows DPAPI storage for the optional Chronon assistant."""
import ctypes as c
import os
from pathlib import Path
import tempfile


def location():
    local = os.environ.get("LOCALAPPDATA")
    if os.name != "nt" or not local or not Path(local).is_absolute():
        raise ValueError("持久密钥需要 Windows 当前用户的 LocalAppData 目录")
    return Path(local) / "Chronon" / "openai.dpapi"


class Blob(c.Structure):
    _fields_ = [("size", c.c_uint32), ("data", c.c_void_p)]


def transform(data, encrypt):
    crypt = c.WinDLL("crypt32.dll", use_last_error=True)
    free = c.WinDLL("kernel32.dll").LocalFree
    free.argtypes = [c.c_void_p]
    free.restype = c.c_void_p
    fn = crypt.CryptProtectData if encrypt else crypt.CryptUnprotectData
    fn.argtypes = [c.POINTER(Blob), c.c_void_p, c.c_void_p, c.c_void_p,
                   c.c_void_p, c.c_uint32, c.POINTER(Blob)]
    fn.restype = c.c_int
    buf = c.create_string_buffer(data)
    src = Blob(len(data), c.addressof(buf))
    dest = Blob()
    try:
        # CRYPTPROTECT_UI_FORBIDDEN only. Never use CRYPTPROTECT_LOCAL_MACHINE.
        if not fn(c.byref(src), None, None, None, None, 1, c.byref(dest)):
            raise ValueError("Windows DPAPI 操作失败，请在原账户下重设密钥")
        return c.string_at(dest.data, dest.size)
    finally:
        c.memset(c.addressof(buf), 0, len(buf))
        if dest.data:
            c.memset(dest.data, 0, dest.size)
            free(dest.data)


def save(key):
    path = location()
    encrypted = transform(key.encode("ascii"), True)
    path.parent.mkdir(parents=True, exist_ok=True)
    file = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    tmp = Path(file.name)
    try:
        with file:
            file.write(encrypted)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def load():
    if os.name != "nt":
        return None
    try:
        with location().open("rb") as stream:
            data = stream.read(16385)
    except FileNotFoundError:
        return None
    if not 0 < len(data) <= 16384:
        raise ValueError("密钥文件异常，请在本机重设")
    return transform(data, False).decode("ascii")

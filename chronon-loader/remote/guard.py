def server_error(log,home):
    """Keep the raw log. Classify just the offline public-key download error separately."""
    import re
    if "/ERROR]" not in log:
        return False
    # The pinned template is verified before launch. Check the effective settings
    # as well, since Java can rewrite server.properties during initialization.
    for name in ("default.properties","server.properties"):
        rows=(home/name).read_text(encoding="latin1").splitlines()
        for key,value in (("online-mode","false"),("server-ip","127.0.0.1")):
            if [s for s in rows if s.lstrip().startswith(key)]!=[key+"="+value]:
                return True
    for line in log.splitlines():
        if "/ERROR]" not in line:
            continue
        if not re.fullmatch(r"\[[0-9]{2}:[0-9]{2}:[0-9]{2}] \[Yggdrasil Key Fetcher/ERROR]: Failed to request yggdrasil public key",line):
            return True
        print("Warning: offline Yggdrasil key download failed. Original message retained in the log.",flush=True)
    return False

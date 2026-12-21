"""Read-only integrity checks over the registered PNG inputs."""
import hashlib
from pathlib import Path, PureWindowsPath


def checked_path(roots,root,relative):
    rel=PureWindowsPath(relative)
    if (root not in roots or rel.anchor or not rel.parts or ".." in rel.parts or ":" in relative
            or rel.suffix.lower()!=".png" or rel.is_reserved()):
        raise ValueError("素材路径无效")
    base=Path(roots[root]).resolve()
    path=base.joinpath(*rel.parts).resolve()
    if not path.is_relative_to(base):
        raise ValueError("素材路径越界")
    return path


def check_assets(data,used,roots):
    failures=[]
    for key in sorted(used):
        item=data["assets"][key]
        try:
            path=checked_path(roots,item["root"],item["rel"])
            if not path.is_file():
                raise ValueError
            with path.open("rb") as stream:
                checksum=hashlib.file_digest(stream,"sha256").hexdigest()
            if checksum!=used[key] or checksum!=item["sha256"]:
                raise ValueError
        except (OSError,RuntimeError,ValueError):
            failures.append(key)
    return failures


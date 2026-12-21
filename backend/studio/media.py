from pathlib import Path, PureWindowsPath
from hashlib import sha256
from django.conf import settings


def resolve(root, rel):
    base = Path(settings.REPLAY_ROOT).resolve()
    path = PureWindowsPath(rel)
    if root != "replay" or path.anchor or ".." in path.parts or ":" in rel or not path.parts:
        raise ValueError("非法媒体路径")
    target = base.joinpath(*path.parts).resolve()
    if not target.is_relative_to(base):
        raise ValueError("越界路径")
    return target


def data_for(version):
    if version:
        for loc in version.locations.all():
            if not loc.available:
                continue
            try:
                data = resolve(loc.root, loc.rel).read_bytes()
                if sha256(data).hexdigest() == version.sha256:
                    return data
            except (ValueError, OSError, RuntimeError):
                continue
    return None


"""Local artifact identities and atomic JSON writes; no network access."""
import hashlib
import json
import os
import uuid
from pathlib import Path


def digest_file(path: Path) -> str:
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(4*1024*1024),b''): h.update(chunk)
    return h.hexdigest()


def digest_json(value) -> str:
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,
                                     allow_nan=False,separators=(',',':')).encode()).hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))


def concat_manifest(paths) -> str:
    lines=['ffconcat version 1.0']
    for path in paths:
        name=Path(path).resolve(strict=True).as_posix()
        if any(c in name for c in '\r\n\x00'):
            raise ValueError('拼接文件路径包含不支持的换行或空字符')
        # FFconcat quoting, not shell interpolation. No link/copy or admin rights.
        lines.append("file '"+name.replace("'", "'\\''")+"'")
    return '\n'.join(lines)+'\n'


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    try:
        tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
        os.replace(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)

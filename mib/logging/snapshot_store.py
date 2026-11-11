"""快照存储：初始镜像的保存与恢复、工作区内容哈希。

协议 5.4/6.2 节要求每次运行从已校验的初始镜像恢复，并把最终提交快照的
哈希写进 run_end。这里的 workspace_hash 对"排序后的 (相对路径, 文件哈希)
序列"做整体 sha256，因此与文件系统顺序、时间戳无关，只随内容变化。
"""
from __future__ import annotations

import hashlib
import tarfile
from pathlib import Path
from typing import Optional

from mib.logging.event_recorder import EventRecorder  # noqa: F401  (保持包内一致导入风格)


def sha256_file(path: Path) -> Optional[str]:
    path = Path(path)
    if not path.is_file():
        return None
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def workspace_hash(root) -> str:
    root = Path(root).resolve()
    items = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and not path.is_symlink():
            rel = path.relative_to(root).as_posix()
            items.append("{}:{}".format(rel, sha256_file(path)))
        elif path.is_symlink() and path.is_file():
            # symlink 按其指向的真实文件内容参与哈希（读取目标内容）
            rel = path.relative_to(root).as_posix()
            target = path.resolve()
            if target.exists():
                items.append("link:{}->{}".format(rel, sha256_file(target)))
    return hashlib.sha256("\n".join(items).encode("utf-8")).hexdigest()


class SnapshotStore:
    """初始镜像的持久化：确定性 tar.gz + 归档 sha256。"""

    @staticmethod
    def save(root, archive_path) -> str:
        root = Path(root).resolve()
        archive_path = Path(archive_path)
        archive_path.parent.mkdir(parents=True, exist_ok=True)
        with tarfile.open(archive_path, "w:gz") as tar:
            for path in sorted(root.rglob("*")):
                if path.is_file():
                    info = tar.gettarinfo(str(path))
                    info.name = path.relative_to(root).as_posix()
                    info.mtime = 0
                    info.uid = 0
                    info.gid = 0
                    info.uname = ""
                    info.gname = ""
                    with open(path, "rb") as fh:
                        tar.addfile(info, fh)
        return sha256_file(archive_path)

    @staticmethod
    def restore(archive_path, dest_root) -> None:
        archive_path = Path(archive_path)
        dest_root = Path(dest_root)
        dest_root.mkdir(parents=True, exist_ok=True)
        with tarfile.open(archive_path, "r:gz") as tar:
            try:
                tar.extractall(str(dest_root), filter="data")
            except TypeError:  # Python < 3.12 没有 filter 参数
                tar.extractall(str(dest_root))

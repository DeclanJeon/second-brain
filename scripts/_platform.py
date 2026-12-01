#!/usr/bin/env python3
"""Windows·macOS·Linux 크로스플랫폼 공통 유틸리티 (표준 라이브러리 전용)."""
from __future__ import annotations

import os
import re
import sys
import time
from contextlib import contextmanager
from pathlib import Path


def configure_stdio() -> None:
    """Windows cp949 콘솔 등에서도 UTF-8 출력이 깨지지 않도록 설정한다."""
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8", errors="replace")
            except Exception:
                pass


def detect_os() -> str:
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def default_vault() -> Path:
    env_vault = (os.environ.get("SECOND_BRAIN_VAULT") or "").strip()
    if env_vault:
        return Path(env_vault).expanduser()
    return Path.home() / "brain"


def posix_rel(path: Path, base: Path) -> str:
    return path.relative_to(base).as_posix()


def yaml_scalar(value: str) -> str:
    s = str(value).replace("\r", " ").replace("\n", " ")
    if not s or re.search(r"[:#\[\]{}&*!|>'\"%@`]|^\s|\s$", s):
        escaped = s.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return s


def slugify(text: str, limit: int = 40) -> str:
    s = re.sub(r"[^\w가-힣]+", "-", text.strip())[:limit].strip("-")
    return s or "session"


@contextmanager
def file_lock(lock_path: Path, timeout: float = 15.0):
    """POSIX(fcntl) / Windows(msvcrt) / 폴백(O_EXCL) 크로스플랫폼 파일 락."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        import fcntl  # type: ignore
    except ImportError:
        fcntl = None  # type: ignore

    if fcntl is not None:
        with lock_path.open("a+", encoding="utf-8") as fh:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        return

    try:
        import msvcrt  # type: ignore
    except ImportError:
        msvcrt = None  # type: ignore

    if msvcrt is not None:
        deadline = time.monotonic() + timeout
        with lock_path.open("a+b") as fh:
            fh.seek(0, os.SEEK_END)
            if fh.tell() == 0:
                fh.write(b"0")
                fh.flush()
            while True:
                fh.seek(0)
                try:
                    msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError(f"잠금 대기 시간 초과: {lock_path}")
                    time.sleep(0.05)
            try:
                yield
            finally:
                fh.seek(0)
                try:
                    msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass
        return

    # 최후 폴백: O_CREAT | O_EXCL
    deadline = time.monotonic() + timeout
    excl_path = lock_path.with_suffix(".excl")
    while True:
        try:
            fd = os.open(str(excl_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            break
        except FileExistsError:
            if time.monotonic() >= deadline:
                raise TimeoutError(f"잠금 대기 시간 초과: {excl_path}")
            time.sleep(0.05)
    try:
        yield
    finally:
        excl_path.unlink(missing_ok=True)

"""Impede duas instancias operando o mesmo banco (mesma conta e estrategia) ao mesmo tempo.

Trava exclusiva do sistema operacional num arquivo ao lado do banco. Ela some sozinha
se o processo morrer, entao nao ha trava "presa" depois de uma queda. Contra uma
segunda instancia em OUTRO servidor com a mesma conta, a reconciliacao detecta ordens
do robo que o banco local nao conhece e bloqueia novas entradas.
"""
from __future__ import annotations

import os
from pathlib import Path


class AlreadyRunning(RuntimeError):
    pass


class InstanceLock:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.fh = None

    def acquire(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.fh = open(self.path, "a+")
        try:
            if os.name == "nt":
                import msvcrt
                self.fh.seek(0)
                msvcrt.locking(self.fh.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.fh.close()
            self.fh = None
            raise AlreadyRunning(f"outra instancia ja esta rodando com {self.path}")
        self.fh.seek(0)
        self.fh.truncate()
        self.fh.write(str(os.getpid()))
        self.fh.flush()
        return self

    def release(self):
        if self.fh:
            try:
                if os.name != "nt":
                    import fcntl
                    fcntl.flock(self.fh.fileno(), fcntl.LOCK_UN)
            finally:
                self.fh.close()
                self.fh = None

    def __enter__(self):
        return self.acquire()

    def __exit__(self, *a):
        self.release()

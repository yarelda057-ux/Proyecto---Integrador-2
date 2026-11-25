"""Bloqueo entre procesos del mismo equipo; se libera también si el proceso termina."""
import os
from contextlib import contextmanager
from pathlib import Path
from django.conf import settings

@contextmanager
def job_lock(name):
    directory=Path(settings.BASE_DIR)/"runtime"/"locks"
    directory.mkdir(parents=True,exist_ok=True)
    with open(directory/(name+".lock"),"a+b") as stream:
        stream.seek(0,2)
        if stream.tell()==0: stream.write(b"0");stream.flush()
        stream.seek(0)
        try:
            if os.name=="nt":
                import msvcrt
                msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError("Ya hay otra ejecución en curso para esta tarea; vuelve a intentarlo cuando termine.") from exc
        try:
            yield
        finally:
            stream.seek(0)
            if os.name=="nt": msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)
            else: fcntl.flock(stream.fileno(),fcntl.LOCK_UN)

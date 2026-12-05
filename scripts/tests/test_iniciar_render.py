"""Verifica la parada del supervisor y de sus hijos en Linux y Windows."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1]
CHILD_PID_FILES = ("api.pid", "web.pid")

if os.name == "nt":
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel32.WaitForSingleObject.restype = wintypes.DWORD
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel32.CloseHandle.restype = wintypes.BOOL


def process_is_running(pid):
    if os.name == "nt":
        synchronize = 0x00100000
        error_invalid_parameter = 87
        wait_object_0, wait_timeout = 0, 258
        handle = kernel32.OpenProcess(synchronize, False, pid)
        if not handle:
            error = ctypes.get_last_error()
            if error == error_invalid_parameter:
                return False
            raise ctypes.WinError(error)
        try:
            result = kernel32.WaitForSingleObject(handle, 0)
            if result not in (wait_object_0, wait_timeout):
                raise ctypes.WinError(ctypes.get_last_error())
            return result == wait_timeout
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


class RenderSupervisorTests(unittest.TestCase):
    def test_certificate_path_resolves_before_children_change_directory(self):
        with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
            import iniciar_render

        certificate = SCRIPTS.parent / "backend/certificates/supabase-ca-2021.crt"
        for configured in ("backend/certificates/supabase-ca-2021.crt", str(certificate)):
            with self.subTest(configured=configured):
                with patch.dict(os.environ, {"PGSSLROOTCERT": configured}):
                    with patch.object(iniciar_render, "run_services", return_value=0) as run:
                        self.assertEqual(iniciar_render.main(), 0)
                    self.assertEqual(run.call_args.args[1]["PGSSLROOTCERT"], str(certificate.resolve()))
                    self.assertEqual(os.environ["PGSSLROOTCERT"], configured)

    def start_supervisor(self, directory, fail):
        script = directory / "child.py"
        script.write_text(
            "import os, pathlib, sys, time\n"
            "pid_file = pathlib.Path(sys.argv[1])\n"
            "pending = pid_file.with_suffix('.tmp')\n"
            "pending.write_text(str(os.getpid()))\n"
            "pending.replace(pid_file)\n"
            "while not pathlib.Path('api.pid').exists() or not pathlib.Path('web.pid').exists():\n"
            "    time.sleep(0.01)\n"
            "if sys.argv[2] == 'fail':\n"
            "    sys.exit(9)\n"
            "time.sleep(60)\n", encoding="utf-8",
        )
        services = [
            ([sys.executable, str(script), "api.pid", "fail" if fail else "wait"], str(directory)),
            ([sys.executable, str(script), "web.pid", "wait"], str(directory)),
        ]
        code = (
            "import os, sys; "
            f"sys.path.insert(0, {str(SCRIPTS)!r}); "
            "from iniciar_render import run_services; "
            f"sys.exit(run_services({services!r}, os.environ.copy()))"
        )
        options = {}
        if os.name == "nt":
            if not kernel32.GetConsoleCP():
                if not kernel32.AllocConsole():
                    raise ctypes.WinError(ctypes.get_last_error())
                self.addCleanup(kernel32.FreeConsole)
            options["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        log = directory / "supervisor.log"
        with log.open("wb") as output:
            process = subprocess.Popen(
                [sys.executable, "-c", code], stdout=output, stderr=subprocess.STDOUT,
                env=dict(os.environ, PYTHONIOENCODING="utf-8"), **options,
            )
        self.addCleanup(self.stop_process, process, directory)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if all((directory / name).exists() for name in CHILD_PID_FILES):
                return process, log
            if process.poll() is not None:
                self.fail(log.read_text(encoding="utf-8"))
            time.sleep(0.02)
        self.fail(f"Los procesos no alcanzaron el arranque.\n{log.read_text(encoding='utf-8')}")

    @staticmethod
    def stop_process(process, directory):
        try:
            if process.poll() is None:
                shutdown = signal.CTRL_BREAK_EVENT if os.name == "nt" else signal.SIGTERM
                try:
                    process.send_signal(shutdown)
                    process.wait(timeout=23)
                except (OSError, subprocess.TimeoutExpired):
                    process.kill()
                    process.wait(timeout=5)
        finally:
            for name in CHILD_PID_FILES:
                path = directory / name
                if not path.exists():
                    continue
                pid = int(path.read_text())
                if process_is_running(pid):
                    os.kill(pid, signal.SIGTERM if os.name == "nt" else signal.SIGKILL)
                    deadline = time.monotonic() + 5
                    while process_is_running(pid):
                        if time.monotonic() >= deadline:
                            raise RuntimeError(f"No se pudo limpiar el hijo de prueba {pid}.")
                        time.sleep(0.02)

    def assert_children_stopped(self, directory):
        for name in CHILD_PID_FILES:
            pid = int((directory / name).read_text())
            self.assertFalse(process_is_running(pid), f"El hijo {name} ({pid}) sigue vivo.")

    def test_child_failure_stops_sibling_and_returns_failure(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        process, log = self.start_supervisor(directory, fail=True)
        self.assertEqual(process.wait(timeout=25), 9, log.read_text(encoding="utf-8"))
        self.assert_children_stopped(directory)

    def test_shutdown_signal_stops_both_children(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        process, log = self.start_supervisor(directory, fail=False)
        shutdown = signal.CTRL_BREAK_EVENT if os.name == "nt" else signal.SIGTERM
        process.send_signal(shutdown)
        self.assertEqual(process.wait(timeout=25), 0, log.read_text(encoding="utf-8"))
        self.assert_children_stopped(directory)

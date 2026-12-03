"""Verifica que Render retire ambos procesos al fallar o recibir SIGTERM."""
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
            "pathlib.Path(sys.argv[1]).write_text(str(os.getpid()))\n"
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
        process = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True)
        self.addCleanup(self.stop_process, process)
        for _ in range(100):
            if all((directory / name).exists() for name in ("api.pid", "web.pid")):
                return process
            if process.poll() is not None:
                self.fail(process.communicate()[0])
            time.sleep(0.02)
        self.fail("Los procesos no alcanzaron el arranque.")

    @staticmethod
    def stop_process(process):
        if process.poll() is None:
            process.terminate()
        process.communicate(timeout=25)

    def assert_children_stopped(self, directory):
        for name in ("api.pid", "web.pid"):
            pid = int((directory / name).read_text())
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)

    def test_child_failure_stops_sibling_and_returns_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            process = self.start_supervisor(directory, fail=True)
            output, _ = process.communicate(timeout=25)
            self.assertEqual(process.returncode, 9, output)
            self.assert_children_stopped(directory)

    def test_sigterm_stops_both_children(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            process = self.start_supervisor(directory, fail=False)
            process.send_signal(signal.SIGTERM)
            output, _ = process.communicate(timeout=25)
            self.assertEqual(process.returncode, 0, output)
            self.assert_children_stopped(directory)

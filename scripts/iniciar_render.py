"""Supervisa la API en loopback y el servidor público de Render."""
from pathlib import Path
import os
import signal
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[1]


def run_services(services, env):
    children = []
    stopping = False

    def request_stop(_signum, _frame):
        nonlocal stopping
        stopping = True

    stop_signals = [signal.SIGTERM, signal.SIGINT]
    child_options = {}
    if os.name == "nt":
        stop_signals.append(signal.SIGBREAK)
        # El evento de consola dirigido al supervisor no debe alcanzar a los hijos.
        child_options["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    previous_handlers = {sig: signal.signal(sig, request_stop) for sig in stop_signals}
    try:
        for command, directory in services:
            children.append(subprocess.Popen(command, cwd=directory, env=env, **child_options))
        while not stopping:
            for child in children:
                status = child.poll()
                if status is not None:
                    print("Un proceso de SGIP terminó; se detiene el servicio.", flush=True)
                    return status or 1
            time.sleep(0.1)
        return 0
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
        deadline = time.monotonic() + 20
        for child in children:
            try:
                child.wait(timeout=max(0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        for sig, handler in previous_handlers.items():
            signal.signal(sig, handler)


def main():
    env = dict(os.environ, BACKEND_API_URL="http://127.0.0.1:8000")
    root_cert = env.get("PGSSLROOTCERT", "").strip()
    if root_cert:
        cert_path = Path(root_cert)
        if not cert_path.is_absolute():
            cert_path = ROOT / cert_path
        env["PGSSLROOTCERT"] = str(cert_path.resolve(strict=True))
    services = [
        ([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
          "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=127.0.0.1"],
         ROOT / "backend"),
        (["node", "server.mjs"], ROOT / "web"),
    ]
    return run_services(services, env)


if __name__ == "__main__":
    sys.exit(main())

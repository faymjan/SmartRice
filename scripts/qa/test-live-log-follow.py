"""Windows regression for the read-only, concurrent log viewer (no real services)."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]


def send_ctrl_c(process_id):
    # Signal only this viewer's separate console. Never attach to a service console.
    code = """
import ctypes, sys, time
k = ctypes.windll.kernel32
k.FreeConsole()
assert k.AttachConsole(int(sys.argv[1])), ctypes.get_last_error()
k.SetConsoleCtrlHandler(None, True)
assert k.GenerateConsoleCtrlEvent(0, 0), ctypes.get_last_error()
time.sleep(.3)
k.FreeConsole()
"""
    subprocess.run([sys.executable, "-c", code, str(process_id)], check=True, timeout=10)


def launch_console(arguments, output, env=None):
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 0
    return subprocess.Popen(arguments, cwd=ROOT, env=env, stdin=subprocess.PIPE,
                            stdout=output, stderr=subprocess.STDOUT,
                            creationflags=subprocess.CREATE_NEW_CONSOLE,
                            startupinfo=startup)


def wait_text(path, marker, process, timeout=20):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        text = path.read_text(encoding="utf-8", errors="replace")
        if marker in text:
            return text
        if process.poll() is not None:
            raise AssertionError(f"Viewer exited {process.returncode} before {marker}")
        time.sleep(.1)
    raise AssertionError(f"Timed out waiting for {marker}")


@unittest.skipUnless(os.name == "nt", "Windows console contract")
class LogFollowTests(unittest.TestCase):
    def test_streams_tail_append_and_ctrl_c(self):
        with tempfile.TemporaryDirectory(prefix="smart-rice-log-test-") as directory:
            root = Path(directory).resolve()
            out, err, capture = [root / name for name in ("out.log", "err.log", "viewer.log")]
            out.write_text("old-out\n", encoding="utf-8")
            err.write_text("old-err\n", encoding="utf-8")
            quote = lambda path: str(path).replace("'", "''")
            script = ("[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false); "
                      f". '{quote(ROOT / 'scripts/local-runtime-process.ps1')}'; "
                      f"Follow-LocalRuntimeLog -Path @('{quote(out)}','{quote(err)}') "
                      "-AttachGate TEST_LOG_ATTACH -TailLines 1")
            with capture.open("wb") as output:
                viewer = launch_console([shutil.which("pwsh"), "-NoProfile", "-Command", script], output)
                try:
                    text = wait_text(capture, "old-err", viewer)
                    for marker in ("TEST_LOG_ATTACH=ACTIVE", "TEST_LOG_FOLLOW_MODE=LIVE",
                                   "TEST_LOG_CTRL_C_BEHAVIOR=DETACH_ONLY", str(out), str(err)):
                        self.assertIn(marker, text)
                    with err.open("a", encoding="utf-8") as stream:
                        stream.write("live-stderr-编译错误\n")
                    wait_text(capture, "live-stderr-编译错误", viewer)
                    with out.open("a", encoding="utf-8") as stream:
                        stream.write("live-stdout-HMR\n")
                    wait_text(capture, "live-stdout-HMR", viewer)
                    self.assertIsNone(viewer.poll())
                    send_ctrl_c(viewer.pid)
                    viewer.wait(timeout=10)
                    self.assertEqual(out.read_text(encoding="utf-8"), "old-out\nlive-stdout-HMR\n")
                    self.assertEqual(err.read_text(encoding="utf-8"), "old-err\nlive-stderr-编译错误\n")
                finally:
                    if viewer.poll() is None:
                        viewer.terminate()  # Only the fixture viewer, never a service.
                        viewer.wait(timeout=10)
                    viewer.stdin.close()

    def test_every_cmd_is_explicitly_classified_and_always_attaching(self):
        entries = {str(p.relative_to(ROOT)).replace('\\', '/') for p in ROOT.glob('start-*.cmd')}
        self.assertEqual(entries, {"start-backend.cmd", "start-frontend.cmd", "start-adapter.cmd"})
        for name in entries:
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertNotIn("NoLogAttach", text)
            self.assertNotIn("SKIPPED_FOR_AUTOMATION", text)
        self.assertIn("-AttachLog", (ROOT / "start-adapter.cmd").read_text())


if __name__ == "__main__":
    unittest.main()

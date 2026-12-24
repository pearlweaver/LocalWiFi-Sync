import os
import subprocess
import sys
import time
from pathlib import Path


def wait_for(predicate, timeout=20.0):
    end = time.time() + timeout
    while time.time() < end:
        if predicate():
            return True
        time.sleep(0.1)
    return False


def test_two_processes_sync_a_file(tmp_path):
    root = Path(__file__).resolve().parents[2]
    a_dir, b_dir = tmp_path / "a", tmp_path / "b"
    (a_dir / "share").mkdir(parents=True)
    (b_dir / "share").mkdir(parents=True)
    env = {**os.environ, "SYNC_SECRET": "integration-secret", "PYTHONPATH": str(root)}
    procs = []
    try:
        b = subprocess.Popen(
            [sys.executable, "-m", "sync.node", "--node-id", "bob-laptop", "--network-id", "1",
             "--folder", str(b_dir / "share"), "--port", "19101", "--state-dir", str(b_dir / "state"),
             "--scan-interval", "0.1"],
            cwd=root, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        procs.append(b)
        a = subprocess.Popen(
            [sys.executable, "-m", "sync.node", "--node-id", "alice-pc", "--network-id", "1",
             "--folder", str(a_dir / "share"), "--port", "19100", "--peer", "127.0.0.1:19101",
             "--state-dir", str(a_dir / "state"), "--scan-interval", "0.1"],
            cwd=root, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        procs.append(a)
        (a_dir / "share" / "hello.txt").write_text("from alice")
        assert wait_for(lambda: (b_dir / "share" / "hello.txt").exists())
        assert (b_dir / "share" / "hello.txt").read_text() == "from alice"
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            p.wait(timeout=10)

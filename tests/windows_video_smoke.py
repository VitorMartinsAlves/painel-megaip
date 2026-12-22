"""Run actual rendering when a compatible GPU exists on the Windows runner."""
import os
import subprocess
import tempfile
import time
from pathlib import Path

windows=Path(__file__).resolve().parents[1]/"windows"
renderer=windows/"MegaIP.VideoRenderer.exe"
probe=subprocess.run([str(renderer),"--probe-hardware"],timeout=15)
if probe.returncode==77:
    print("SKIP: hardware D3D11 or Media Foundation unavailable on this runner.")
    raise SystemExit(0)
probe.check_returncode()
with tempfile.TemporaryDirectory() as temp:
    beat=Path(temp)/"heartbeat"
    start=int(time.time())+10
    env={**os.environ,"MEGA_VIDEO":str(windows/"probe.mp4"),"MEGA_HEARTBEAT":str(beat),
         "MEGA_PARENT":str(os.getpid()),"MEGA_START":str(start),"MEGA_END":str(start+8),
         # Exercise multiple visuals sharing one swap chain, not 13 full-size
         # physical outputs (which cannot be replicated in hosted CI).
         "MEGA_SCREENS":"4,320,0,320,180;8,0,0,320,180"}
    with subprocess.Popen([str(renderer)],env=env) as proc:
        try:
            proc.wait(timeout=35)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            raise
        assert proc.returncode==0, f"renderer failed: {proc.returncode:#x}"
        assert beat.is_file(), "no video frames were submitted"
        frames,skips,fps=beat.read_text().split()[:3]
        assert int(frames)>=40, (frames,skips,fps)
        print(f"Native video smoke: submitted={frames}, skipped={skips}, last fps={fps}")

# Wall loops are two normal one-shot slots. Even if MEGA_LOOP=1 is
# supplied by an older parent, the wall must NOT enter Media Foundation loop.
# The managed scheduler's slot arithmetic is exercised in --self-test.
for cycle in range(2):
    with tempfile.TemporaryDirectory() as temp:
        beat=Path(temp)/"legacy-wall-heartbeat"
        start=int(time.time())+5
        env={**os.environ,"MEGA_VIDEO":str(windows/"probe.mp4"),"MEGA_HEARTBEAT":str(beat),
             "MEGA_PARENT":str(os.getpid()),"MEGA_START":str(start),"MEGA_END":str(start+8),
             "MEGA_SCREENS":"4,320,0,320,180;8,0,0,320,180","MEGA_LOOP":"1"}
        proc=subprocess.run([str(renderer)],env=env,timeout=30)
        assert proc.returncode==0, f"wall legacy cycle {cycle}: {proc.returncode:#x}"
        frames,skips,fps=beat.read_text().split()[:3]
        assert int(frames)>=40, (frames,skips,fps)
        print(f"Legacy wall cycle {cycle}: submitted={frames}, skipped={skips}, fps={fps}")

# Standalone portrait keeps its existing native loop.
with tempfile.TemporaryDirectory() as temp:
    beat=Path(temp)/"portrait-heartbeat"
    start=int(time.time())+5
    env={**os.environ,"MEGA_VIDEO":str(windows/"probe.mp4"),"MEGA_HEARTBEAT":str(beat),
         "MEGA_PARENT":str(os.getpid()),"MEGA_START":str(start),"MEGA_END":str(start+8),
         "MEGA_SCREENS":"0,0,0,180,320","MEGA_LOOP":"1"}
    with subprocess.Popen([str(renderer)],env=env) as proc:
        try:
            deadline=start+13
            while time.time()<deadline:
                if proc.poll() is not None:
                    raise AssertionError(f"Portrait loop exited: {proc.returncode:#x}")
                time.sleep(.25)
            assert beat.is_file(), "Portrait loop did not present frames"
            frames,skips,fps=beat.read_text().split()[:3]
            assert int(frames)>192,(frames,skips,fps)
            assert time.time()-beat.stat().st_mtime<4, "Portrait loop stopped updating"
            print(f"Portrait loop smoke: submitted={frames}, skipped={skips}, fps={fps}")
        finally:
            if proc.poll() is None:proc.kill()
            proc.wait()

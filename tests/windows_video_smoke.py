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
        frames,skips,fps=beat.read_text().split()
        assert int(frames)>=40, (frames,skips,fps)
        print(f"Native video smoke: submitted={frames}, skipped={skips}, last fps={fps}")

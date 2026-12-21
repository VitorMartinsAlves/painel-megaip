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

# Both a single portrait display and a shared wall must keep the same
# process alive beyond the first video duration.
for label, screens, profile in (("portrait","0,0,0,180,320",None),
        ("wall","4,320,0,320,180;8,0,0,320,180","720"),
        ("wall-light","4,320,0,320,180;8,0,0,320,180","540")):
    with tempfile.TemporaryDirectory() as temp:
        beat=Path(temp)/(label+"-heartbeat")
        # A wall loop may finish downloading after the original slot ended.
        # Unlike a one-shot clip, it must still start and repeat indefinitely.
        start=int(time.time())-9 if profile else int(time.time())+5
        env={**os.environ,"MEGA_VIDEO":str(windows/"probe.mp4"),"MEGA_HEARTBEAT":str(beat),
             "MEGA_PARENT":str(os.getpid()),"MEGA_START":str(start),"MEGA_END":str(start+8),
             "MEGA_SCREENS":screens,"MEGA_LOOP":"1"}
        if profile:env["MEGA_WALL_HEIGHT"]=profile
        with subprocess.Popen([str(renderer)],env=env) as proc:
            try:
                deadline=max(start,int(time.time()))+13
                while time.time()<deadline:
                    if proc.poll() is not None:
                        raise AssertionError(f"{label} loop exited: {proc.returncode:#x}")
                    time.sleep(.25)
                assert beat.is_file(),f"{label} loop did not present frames"
                frames,skips,fps=beat.read_text().split()
                assert int(frames)>192,(frames,skips,fps)
                assert time.time()-beat.stat().st_mtime<4,f"{label} loop stopped updating"
                print(f"{label} loop smoke: submitted={frames}, skipped={skips}, fps={fps}")
            finally:
                if proc.poll() is None:proc.kill()
                proc.wait()

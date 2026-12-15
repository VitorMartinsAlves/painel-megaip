"""Fetch the CC0 Kenney Holiday Kit from its official source during build."""
import pathlib, urllib.request, zipfile, io, time, sys
def main(root):
    root=pathlib.Path(root).resolve();root.mkdir(parents=True,exist_ok=True)
    url="https://kenney.nl/media/pages/assets/holiday-kit/3976a6496a-1733923970/kenney_holiday-kit.zip"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=45) as r:
                data=r.read(32*1024*1024+1)
            if len(data)>32*1024*1024:raise ValueError("Asset size")
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if sum(i.file_size for i in z.infolist())>160*1024*1024:raise ValueError("Unpack size")
                for i in z.infolist():
                    p=(root/i.filename).resolve()
                    if root not in p.parents and p!=root:raise ValueError("Unsafe path")
                    if i.is_dir():p.mkdir(parents=True,exist_ok=True)
                    else:
                        p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(i))
            if not list(root.rglob("*.glb")) and not list(root.rglob("*.gltf")):raise ValueError("No models")
            return
        except (OSError,ValueError,zipfile.BadZipFile):
            if attempt==2:raise
            time.sleep(2**attempt)
if __name__=="__main__":main(sys.argv[1])

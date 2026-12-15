"""Build bounded, native-resolution JPEG packs on the Docker build host."""
import io
import json
import struct
import sys
from pathlib import Path

import cairosvg
from PIL import Image

def main(src, dst):
    src, dst = Path(src), Path(dst)
    dst.mkdir(parents=True, exist_ok=True)
    for scene in json.loads((src / "index.json").read_text()):
        target = dst / (scene["id"] + ".mip")
        with target.open("wb") as out:
            out.write(b"MIP3")
            out.write(struct.pack("<II", scene["loop"], len(scene["starts"])))
            for i, start in enumerate(scene["starts"]):
                out.write(struct.pack("<I", start))
                preview = Image.new("RGB", (1920,1266), (4,12,9))
                for panel in range(1, 14):
                    width, height = (3840, 2160) if panel == 1 else (1920, 1080)
                    svg = src / f"{scene['id']}-{i}-{panel}.svg"
                    raw = cairosvg.svg2png(bytestring=svg.read_bytes(), output_width=width, output_height=height)
                    with Image.open(io.BytesIO(raw)) as im:
                        if im.size != (width, height):
                            raise ValueError("Incorrect raster dimensions")
                        jpeg = io.BytesIO()
                        rgb=im.convert("RGB")
                        rgb.save(jpeg, format="JPEG", quality=94, subsampling=0, optimize=True)
                        if panel==1:
                            pos, size=(576,0),(768,432)
                        else:
                            j=[4,8,9,6,5,10,7,12,3,2,11,13].index(panel)
                            pos,size=(j%4*480,456+j//4*270),(480,270)
                        preview.paste(rgb.resize(size,Image.Resampling.LANCZOS),pos)
                    data = jpeg.getvalue()
                    if len(data) > 4 * 1024 * 1024:
                        raise ValueError("Tile too large")
                    out.write(struct.pack("<I", len(data)))
                    out.write(data)
                preview.save(dst / f"{scene['id']}-{i}.jpg",quality=93,subsampling=0)
                preview.close()
        if target.stat().st_size > 32 * 1024 * 1024:
            raise ValueError("Campaign exceeds 32 MiB")
        print(f"{target.name}: {len(scene['starts'])} shots, {target.stat().st_size:,} bytes")

if __name__ == "__main__":
    main(*sys.argv[1:])

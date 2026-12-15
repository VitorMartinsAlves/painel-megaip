"""Build bounded, native-resolution JPEG packs on the Docker build host."""
import io
import xml.etree.ElementTree as ET
import json
import struct
import sys
from pathlib import Path

import cairosvg
from PIL import Image


def brand_vector(source):
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    root=ET.parse(source).getroot()
    if root.get("viewBox")!="0 0 195 118" or len(root)!=3 or any(node.tag!="{http://www.w3.org/2000/svg}path" or not node.get("d") for node in root):
        raise ValueError("Invalid vector brand asset")
    return "".join(ET.tostring(node,encoding="unicode") for node in root)


def main(src, dst):
    src, dst = Path(src), Path(dst)
    dst.mkdir(parents=True, exist_ok=True)
    brand=brand_vector(src / "brand.svg")
    (dst / "brand.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 195 118">'+brand+'</svg>',encoding="utf-8")
    marker='<g id="megaip-vector-brand" transform="translate(699 45) scale(2.6769230769)"/>'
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
                    source=svg.read_text(encoding='utf-8')
                    if scene['id']=='christmas':
                        if source.count(marker)!=1:
                            raise ValueError("Christmas brand vector marker missing")
                        source=source.replace(marker,marker[:-2]+">"+brand+"</g>")
                        if "data:image/png;base64," in source:
                            raise ValueError("Raster brand not permitted in Christmas artwork")
                    raw = cairosvg.svg2png(bytestring=source.encode('utf-8'), output_width=width, output_height=height)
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

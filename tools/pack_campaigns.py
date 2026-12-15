"""Build bounded, native-resolution JPEG packs on the Docker build host."""
import io
import subprocess
import xml.etree.ElementTree as ET
import json
import struct
import sys
from pathlib import Path

import cairosvg
from PIL import Image


def trace_brand(source):
    """Trace the original two-color mark, retaining the original image ratio.
    The source PNG stays unchanged. Only its rasterized display is improved.
    """
    with Image.open(source) as im:
        if im.size != (195,118):
            raise ValueError("Unexpected original brand dimensions or palette")
        rgba=im.convert("RGBA")
        pixels=list(rgba.getdata())
        colors=sorted({p[:3] for p in pixels if p[3]>=128})
        if not 1<=len(colors)<=8:
            raise ValueError("Unexpected original brand dimensions or palette")
        groups=[]
        for color in colors:
            mask=Image.new("1",rgba.size,1)
            mask.putdata([0 if p[3]>=128 and p[:3]==color else 255 for p in pixels])
            buf=io.BytesIO()
            mask.save(buf,format="PPM")
            result=subprocess.run(["potrace","--svg","--output","-","--color","#%02x%02x%02x"%color,"--turdsize","0","--alphamax","0.55","--opttolerance","0.35","-"],input=buf.getvalue(),capture_output=True,check=True)
            doc=ET.fromstring(result.stdout)
            groups.extend(ET.tostring(g,encoding="unicode") for g in doc if g.tag.endswith("}g"))
        if not groups:
            raise ValueError("Brand vectorization produced no paths")
        return "".join(groups)

def brand_vector(source):
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    body=trace_brand(source)
    if "<path" not in body:
        raise ValueError("Missing brand outlines")
    return body


def main(src, dst):
    src, dst = Path(src), Path(dst)
    dst.mkdir(parents=True, exist_ok=True)
    brand=brand_vector(src / "brand.png")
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

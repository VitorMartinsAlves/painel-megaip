"""Build bounded, native-resolution JPEG packs on the Docker build host."""
import io
import base64
import functools
import re
import subprocess
import xml.etree.ElementTree as ET
import json
import struct
import sys
import os
from pathlib import Path

import cairosvg
from PIL import Image
from christmas_photo import PhotoCampaign, download_assets


@functools.lru_cache(maxsize=8)
def trace_brand(encoded):
    """Trace the original two-color mark, retaining the original image ratio.
    The source PNG stays unchanged. Only its rasterized display is improved.
    """
    with Image.open(io.BytesIO(base64.b64decode(encoded, validate=True))) as im:
        if im.size != (195,118):
            raise ValueError("Unexpected brand source dimensions")
        rgba=im.convert("RGBA")
        pixels=list(rgba.getdata())
        colors=sorted({p[:3] for p in pixels if p[3]>=128})
        if not 1<=len(colors)<=8:
            raise ValueError("Unsupported brand palette")
        groups=[]
        for color in colors:
            mask=Image.new("1",rgba.size,1)
            mask.putdata([0 if p[3]>=128 and p[:3]==color else 255 for p in pixels])
            buf=io.BytesIO()
            mask.save(buf,format="PPM")
            result=subprocess.run(["potrace","--svg","--output","-","--color","#%02x%02x%02x"%color,"--turdsize","0","--opttolerance","0.12","-"],input=buf.getvalue(),capture_output=True,check=True)
            doc=ET.fromstring(result.stdout)
            for group in doc:
                if not group.tag.endswith("}g"):
                    continue
                for element in group.iter():
                    element.tag=element.tag.split("}")[-1]
                groups.append(ET.tostring(group,encoding="unicode"))
        if not groups or not any("<path" in g for g in groups):
            raise ValueError("Brand trace produced no vector paths")
        return "".join(groups)

def sharpen_brand(svg):
    def replace(match):
        body=trace_brand(match.group(2))
        return '<svg '+match.group(1)+' viewBox="0 0 195 118"'+match.group(3)+'>'+body+'</svg>'
    result, count = re.subn(r'<image\s+([^<>]*?)xlink:href="data:image/png;base64,([A-Za-z0-9+/=]+)"([^<>]*?)/>',replace,svg)
    if count != 1 or "data:image/png" in result:
        raise ValueError("Christmas hero must contain vector brand paths")
    return result

def logo_svg(source):
    match=re.search(r'xlink:href="data:image/png;base64,([A-Za-z0-9+/=]+)"',source)
    if not match:
        raise ValueError("Missing original brand source")
    body=trace_brand(match.group(1))
    # The normal indicator art contains a white wordmark for black displays.
    # On the ivory Christmas hero use charcoal, keeping its exact traced shapes.
    body=re.sub(r'#(?:ffffff|fff)(?![0-9a-fA-F])', '#303030', body, flags=re.IGNORECASE)
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 195 118" width="195" height="118">'+body+'</svg>'


def encode_tile(rgb, limit):
    for quality in (95,92,89,86,83,80,77,74):
        jpeg=io.BytesIO()
        rgb.save(jpeg, format="JPEG", quality=quality, subsampling=0, optimize=True)
        data=jpeg.getvalue()
        if len(data)<=limit:
            return data
    raise ValueError("Cannot encode tile within pack budget")


def main(src, dst):
    src, dst = Path(src), Path(dst)
    dst.mkdir(parents=True, exist_ok=True)
    for scene in json.loads((src / "index.json").read_text()):
        target = dst / (scene["id"] + ".mip")
        photo=None
        if scene["id"]=="christmas":
            logo=logo_svg((src/"christmas-0-1.svg").read_text(encoding="utf-8"))
            (dst/"christmas-hero-vector.svg").write_text(logo,encoding="utf-8")
            assets=download_assets(os.environ.get("CHRISTMAS_ASSETS",str(src/"photos")))
            photo=PhotoCampaign(assets,logo)
        try:
            with target.open("wb") as out:
                out.write(b"MIP3")
                out.write(struct.pack("<II",scene["loop"],len(scene["starts"])))
                for i,start in enumerate(scene["starts"]):
                    out.write(struct.pack("<I",start))
                    preview=Image.new("RGB",(1920,1266),(4,12,9))
                    # 32 MiB protocol limit, including all phases and headers.
                    limit=(32*1024*1024-4096)//(len(scene["starts"])*15)
                    def generic_frames():
                        for panel in range(1,14):
                            width,height=(3840,2160) if panel==1 else (1920,1080)
                            source=(src/f"{scene['id']}-{i}-{panel}.svg").read_bytes()
                            raw=cairosvg.svg2png(bytestring=source,output_width=width,output_height=height)
                            with Image.open(io.BytesIO(raw)) as image:
                                yield panel,image.convert("RGB")
                    frames=photo.frames(i) if photo else generic_frames()
                    for panel,rgb in frames:
                        with rgb:
                            width,height=(3840,2160) if panel==1 else (1920,1080)
                            if rgb.size!=(width,height):
                                raise ValueError("Incorrect raster dimensions")
                            data=encode_tile(rgb,min(4*1024*1024,limit*(3 if panel==1 else 1)))
                            if panel==1:
                                pos,size=(576,0),(768,432)
                                if photo:
                                    (dst/f"christmas-hero-{i}.jpg").write_bytes(data)
                            else:
                                j=[4,8,9,6,5,10,7,12,3,2,11,13].index(panel)
                                pos,size=(j%4*480,456+j//4*270),(480,270)
                            with rgb.resize(size,Image.Resampling.LANCZOS) as tile:
                                preview.paste(tile,pos)
                            out.write(struct.pack("<I",len(data)))
                            out.write(data)
                    preview.save(dst/f"{scene['id']}-{i}.jpg",quality=94,subsampling=0)
                    preview.close()
        finally:
            if photo:
                photo.close()
        if target.stat().st_size > 32*1024*1024:
            raise ValueError("Campaign exceeds 32 MiB")
        print(f"{target.name}: {len(scene['starts'])} shots, {target.stat().st_size:,} bytes")

if __name__ == "__main__":
    main(*sys.argv[1:])

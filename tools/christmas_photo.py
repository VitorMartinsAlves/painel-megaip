"""Photographic Christmas advertising composition, rendered only at build time."""
import io
import math
import os
import random
import time
import urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter, ImageEnhance
import cairosvg

# These photographs are free under the Pexels license. No remote requests at playback.
SOURCES = {
    "ornament": "https://images.pexels.com/photos/10795621/pexels-photo-10795621.jpeg?cs=srgb&dl=pexels-nuptune-10795621.jpg&fm=jpg",
    "foliage": "https://images.pexels.com/photos/14748815/pexels-photo-14748815.jpeg?cs=srgb&dl=pexels-kristina-chuprina-132621985-14748815.jpg&fm=jpg",
    "gift": "https://images.pexels.com/photos/35159213/pexels-photo-35159213.jpeg?cs=srgb&dl=pexels-magda-ehlers-pexels-35159213.jpg&fm=jpg",
}
ORDER = [4,8,9,6,5,10,7,12,3,2,11,13]
COPY = [
    (("Que a magia", "do Natal"), ("conecte você", "ao que importa.")),
    (("Que a alegria", "nos aproxime"), ("e ilumine", "o futuro.")),
    (("Obrigado por", "fazer parte"), ("da nossa", "história.")),
]
RESAMPLE = Image.Resampling.LANCZOS


def download_assets(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        target = folder / (name + ".jpg")
        if not target.exists():
            for attempt in range(3):
                try:
                    req = urllib.request.Request(url, headers={"User-Agent": "MegaIP-campaign-build/1.0"})
                    with urllib.request.urlopen(req, timeout=45) as response:
                        data = response.read(40 * 1024 * 1024 + 1)
                    if len(data) > 40 * 1024 * 1024:
                        raise ValueError("Photograph exceeds download budget")
                    with Image.open(io.BytesIO(data)) as image:
                        if image.width < 1500 or image.height < 1500:
                            raise ValueError("Photograph too small")
                        image.verify()
                    target.write_bytes(data)
                    break
                except (OSError, ValueError):
                    if attempt == 2:
                        raise
                    time.sleep(2 ** attempt)
        with Image.open(target) as image:
            image.verify()
    return folder


def get_font(name, size):
    names = {"script": "Z003-MediumItalic.otf", "serif": "NimbusRoman-Bold.otf",
             "sans": "DejaVuSans.ttf"}
    path = next(Path("/usr/share/fonts").rglob(names[name]), None)
    if path is None:
        raise RuntimeError("Missing campaign font: " + names[name])
    return ImageFont.truetype(str(path), size)


def centered_text(im, text, region, face, size, gold=False):
    x0,y0,x1,y1 = region
    font = get_font(face, size)
    while True:
        box = font.getbbox(text, stroke_width=2)
        if box[2]-box[0] <= x1-x0 and box[3]-box[1] <= y1-y0:
            break
        size = max(10, int(size*.94))
        font = get_font(face,size)
    mask = Image.new("L",(x1-x0,y1-y0))
    draw = ImageDraw.Draw(mask)
    x=(mask.width-(box[2]-box[0]))//2-box[0]
    y=(mask.height-(box[3]-box[1]))//2-box[1]
    draw.text((x,y),text,font=font,fill=255,stroke_width=1)
    shadow=mask.filter(ImageFilter.GaussianBlur(9))
    im.paste((40,0,10),(x0+8,y0+11),shadow)
    if gold:
        ramp=Image.new("RGB",(1,mask.height))
        stops=[(0,(255,244,199)),(.32,(255,218,133)),(.53,(185,113,34)),(.69,(255,226,152)),(1,(211,152,65))]
        pixels=ramp.load()
        for j in range(mask.height):
            t=j/max(1,mask.height-1)
            for (a,c),(b,d) in zip(stops,stops[1:]):
                if a<=t<=b:
                    u=(t-a)/(b-a)
                    pixels[0,j]=tuple(round(c[k]+(d[k]-c[k])*u) for k in range(3))
                    break
        im.paste(ramp.resize(mask.size),(x0,y0),mask)
    else:
        im.paste((255,246,228),(x0,y0),mask)


def ruby_background(size):
    w,h=size
    im=Image.new("RGB",(320,135))
    p=im.load()
    for y in range(im.height):
        for x in range(im.width):
            dx=(x/im.width-.5)*2
            dy=(y/im.height-.43)*2
            t=max(0,1-math.sqrt(dx*dx*.68+dy*dy*.65))
            p[x,y]=(round(66+94*t),round(2+11*t),round(15+14*t))
    return im.resize((w,h),Image.Resampling.BICUBIC)


def blend_side(im, photo, width, side, centering=(.5,.5)):
    layer=ImageOps.fit(photo,(width,im.height),RESAMPLE,centering=centering)
    # Fade only the inner quarter of the photo into the central red backdrop.
    m=Image.new("L",(width,1))
    p=m.load()
    for x in range(width):
        t=min(1,max(0,(width-x)/(width*.42) if side=="left" else x/(width*.42)))
        p[x,0]=round(255*t*t*(3-2*t))
    im.paste(layer,(0 if side=="left" else im.width-width,0),m.resize(layer.size))
    layer.close()


def glow_overlay(im, seed, area, count):
    # A small pre-rendered light field, never recalculated by the Windows player.
    rng=random.Random(seed)
    x0,y0,x1,y1=area
    overlay=Image.new("RGBA",((x1-x0)//4,(y1-y0)//4))
    d=ImageDraw.Draw(overlay)
    for _ in range(count):
        x=rng.randrange(overlay.width);y=rng.randrange(overlay.height)
        r=rng.randint(1,13)
        d.ellipse((x-r,y-r,x+r,y+r),fill=(255,202,119,rng.randint(12,70)))
    overlay=overlay.filter(ImageFilter.GaussianBlur(4)).resize((x1-x0,y1-y0),Image.Resampling.BILINEAR)
    im.paste(overlay,(x0,y0),overlay)
    overlay.close()


class PhotoCampaign:
    def __init__(self, folder, logo_svg):
        folder=Path(folder)
        self.photos={}
        for name in SOURCES:
            with Image.open(folder/(name+".jpg")) as image:
                self.photos[name]=ImageOps.exif_transpose(image).convert("RGB")
        self.logo=Image.open(io.BytesIO(cairosvg.svg2png(bytestring=logo_svg.encode(),output_width=2050,output_height=1240))).convert("RGBA")
        self.backdrop=self.make_wall()
        self.hero=self.make_hero()

    def make_wall(self):
        im=ruby_background((7680,3240))
        blend_side(im,self.photos["ornament"],2520,"left",(.48,.57))
        blend_side(im,self.photos["foliage"],2280,"right",(.58,.44))
        # Real metallic gift, with a feathered crop; never stretch the photo.
        gift=self.photos["gift"]
        w,h=gift.size
        gift=gift.crop((int(w*.07),int(h*.10),int(w*.70),int(h*.96)))
        gift=ImageOps.fit(gift,(1760,1690),RESAMPLE)
        mask=Image.new("L",gift.size)
        d=ImageDraw.Draw(mask)
        d.rounded_rectangle((95,95,1665,1595),radius=260,fill=255)
        mask=mask.filter(ImageFilter.GaussianBlur(85))
        im.paste(gift,(5920,1550),mask)
        gift.close();mask.close()
        glow_overlay(im,123,(1900,0,5780,3240),90)
        return im

    def make_hero(self):
        im=ruby_background((3840,2160))
        blend_side(im,self.photos["foliage"],1250,"left")
        blend_side(im,self.photos["ornament"],1250,"right",(.50,.42))
        glow_overlay(im,31,(850,0,2990,2160),42)
        # Opaque warm ivory behind the original green/charcoal artwork.
        card=Image.new("RGBA",(2720,1580))
        d=ImageDraw.Draw(card)
        d.ellipse((35,35,2685,1545),fill=(40,0,5,170))
        shadow=card.filter(ImageFilter.GaussianBlur(32))
        im.paste(shadow,(560,210),shadow)
        d=ImageDraw.Draw(card)
        card.paste((0,0,0,0),(0,0,2720,1580))
        d.ellipse((70,70,2650,1510),fill="#fff5e5",outline="#efce92",width=10)
        im.paste(card,(560,175),card)
        im.paste(self.logo,(895,345),self.logo)
        centered_text(im,"BOAS FESTAS",(1050,1770,2790,2070),"sans",115)
        card.close();shadow.close()
        return im

    def frames(self,phase):
        im=self.backdrop.copy()
        # A single headline, with each complete word avoiding the center bezel.
        centered_text(im,"Feliz",(2010,110,3795,1010),"script",710)
        centered_text(im,"Natal",(3885,150,5670,1010),"serif",690,gold=True)
        d=ImageDraw.Draw(im)
        for x in (2880,4800):
            d.line((x-600,1020,x+600,1020),fill="#d7a552",width=4)
            d.ellipse((x-9,1011,x+9,1029),fill="#ffe3a1")
        for column,lines in enumerate(COPY[phase % len(COPY)]):
            x=1920+column*1920
            for line,t in enumerate(lines):
                centered_text(im,t,(x+105,1240+line*350,x+1815,1575+line*350),"sans",200,gold=line==1)
        # No duplicate logos and no large empty white band. A restrained sign-off.
        centered_text(im,"MEGA IP",(2100,2350,3660,2790),"sans",195)
        centered_text(im,"CONNECT",(4020,2350,5580,2790),"sans",195)
        d.line((2300,2880,3460,2880),fill="#c89a51",width=4)
        d.line((4220,2880,5380,2880),fill="#c89a51",width=4)
        yield 1,self.hero.copy()
        for panel in range(2,14):
            j=ORDER.index(panel)
            x,y=(j%4)*1920,(j//4)*1080
            yield panel,im.crop((x,y,x+1920,y+1080))
        im.close()

    def close(self):
        self.backdrop.close();self.hero.close();self.logo.close()
        for photo in self.photos.values():
            photo.close()

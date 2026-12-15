"""Composite the 3D game world and native-resolution title sprites."""
import io, math, random
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageOps
import cairosvg
ORDER=[4,8,9,6,5,10,7,12,3,2,11,13]
COPY=[(("Que a magia","do Natal"),("conecte você","ao que importa.")),
      (("Que a alegria","nos aproxime"),("e ilumine","o futuro.")),
      (("Obrigado por","fazer parte"),("da nossa","história."))]
RESAMPLE=Image.Resampling.LANCZOS
def font(face,size):
    names={"script":"Z003-MediumItalic.otf","sans":"DejaVuSans.ttf"}
    p=next(Path("/usr/share/fonts").rglob(names[face]),None)
    if p is None:raise RuntimeError("Missing "+names[face])
    return ImageFont.truetype(str(p),size)
def lettering(im,text,region,face,size,gold=True):
    x0,y0,x1,y1=region;w,h=x1-x0,y1-y0;f=font(face,size)
    while True:
        b=f.getbbox(text,stroke_width=4)
        if b[2]-b[0]<w-24 and b[3]-b[1]<h-24:break
        size=int(size*.94);f=font(face,size)
    mask=Image.new("L",(w,h));d=ImageDraw.Draw(mask)
    d.text(((w-b[2]+b[0])//2-b[0],(h-b[3]+b[1])//2-b[1]),text,font=f,fill=255,stroke_width=2)
    outer=mask.filter(ImageFilter.MaxFilter(13))
    im.paste((33,7,24),(x0+8,y0+12),outer.filter(ImageFilter.GaussianBlur(8)))
    im.paste((114,44,12) if gold else (25,29,53),(x0,y0),outer)
    ramp=Image.new("RGB",(1,h));p=ramp.load()
    for j in range(h):
        light=.6+.4*math.cos((j/max(1,h-1)-.18)*math.pi)
        p[0,j]=(255,round(181+62*light),round(55+150*light)) if gold else (255,249,229)
    im.paste(ramp.resize((w,h)),(x0,y0),mask)
    mask.close();outer.close();ramp.close()
def sky(size):
    small=Image.new("RGB",(960,405));pix=small.load()
    for y in range(405):
        t=y/404
        for x in range(960):
            u=x/959
            aur=math.exp(-((t-.22-.075*math.sin(u*11))/.10)**2)*(.30+.70*math.sin(u*6+1)**2)
            halo=math.exp(-((u-.82)**2+(t-.14)**2)*40)
            pix[x,y]=(int(10+23*t+16*halo),int(18+49*t+66*aur+18*halo),int(48+70*t+33*aur+16*halo))
    d=ImageDraw.Draw(small);rng=random.Random(25)
    for j in range(320):
        x=rng.randrange(960);y=rng.randrange(155);r=.5 if j%7 else 1.1
        d.ellipse((x-r,y-r,x+r,y+r),fill=(185+rng.randrange(65),206,244))
    d.ellipse((779,29,824,74),fill="#fff0cd")
    return small.resize(size,Image.Resampling.BICUBIC)
def plaque(im,region,wood=False):
    x0,y0,x1,y1=region;w,h=x1-x0,y1-y0
    layer=Image.new("RGBA",(w,h));d=ImageDraw.Draw(layer)
    d.rounded_rectangle((9,12,w-10,h-10),radius=76,fill=(30,9,25,220))
    d.rounded_rectangle((5,5,w-6,h-14),radius=76,fill="#c78b35",outline="#fff0ad",width=5)
    d.rounded_rectangle((22,22,w-23,h-30),radius=62,fill="#572c1d" if wood else "#651a34",outline="#6a371d",width=6)
    if wood:
        for j in range(1,7):
            y=j*h//7;d.line((42,y,w-42,y),fill="#3c1d17",width=5);d.line((42,y+6,w-42,y+6),fill="#92512a",width=3)
    for x in (52,w-52):
        for y in (52,h-62):d.ellipse((x-12,y-12,x+12,y+12),fill="#ffd887",outline="#935c20",width=3)
    im.paste(layer,(x0,y0),layer);layer.close()
class GameCampaign:
    def __init__(self,world,logo_svg):
        with Image.open(world) as model:
            if model.size!=(3840,1620):raise ValueError("Wrong 3D world dimensions")
            world_rgba=model.convert("RGBA")
        back=sky(world_rgba.size);back.paste(world_rgba,(0,0),world_rgba);world_rgba.close()
        self.backdrop=back.resize((7680,3240),RESAMPLE)
        self.hero=ImageOps.fit(back,(3840,2160),RESAMPLE,centering=(.50,.28)).filter(ImageFilter.GaussianBlur(7))
        back.close()
        plaque(self.hero,(430,275,3410,1810),True)
        logo=Image.open(io.BytesIO(cairosvg.svg2png(bytestring=logo_svg.encode(),output_width=2020,output_height=1222))).convert("RGBA")
        self.hero.paste(logo,(910,396),logo);logo.close()
        lettering(self.hero,"BOAS FESTAS",(1300,1840,2540,2090),"sans",122)
        d=ImageDraw.Draw(self.hero);rng=random.Random(50)
        for j in range(48):
            x=520+j*58;y=288+rng.randint(-30,20)
            d.ellipse((x-42,y-31,x+42,y+24),fill="#e4e8f4")
    def frames(self,phase):
        im=self.backdrop.copy()
        for col,word in enumerate(("Feliz","Natal")):
            x=1920+col*1920
            plaque(im,(x+60,205,x+1860,990))
            lettering(im,word,(x+105,245,x+1815,955),"script",700)
            lines=COPY[phase%3][col]
            plaque(im,(x+150,1190,x+1770,1910),True)
            for j,t in enumerate(lines):
                lettering(im,t,(x+190,1250+j*290,x+1730,1510+j*290),"sans",185,j==1)
        yield 1,self.hero.copy()
        for p in range(2,14):
            j=ORDER.index(p);x=j%4*1920;y=j//4*1080
            yield p,im.crop((x,y,x+1920,y+1080))
        im.close()
    def close(self):
        self.hero.close();self.backdrop.close()

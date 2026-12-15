using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using System.Net;
using System.Security.Cryptography;
using System.Threading;

namespace MegaIP {
    public sealed class MediaInfo {
        public string sha256 {get;set;}
        public int size {get;set;}
        public int loop_seconds {get;set;}
        public int[] starts {get;set;}
        public bool Valid(){
            return sha256!=null&&System.Text.RegularExpressions.Regex.IsMatch(sha256,@"\A[0-9a-f]{64}\z")&&size>12&&size<=32*1024*1024&&loop_seconds>=4&&loop_seconds<=120&&starts!=null&&starts.Length>=1&&starts.Length<=8&&starts[0]==0&&starts.All(x=>x>=0&&x<loop_seconds)&&starts.SequenceEqual(starts.Distinct().OrderBy(x=>x));
        }
        public int Phase(double elapsed){
            double t=((elapsed%loop_seconds)+loop_seconds)%loop_seconds;
            for(int i=starts.Length-1;i>=0;i--)if(t>=starts[i])return i;
            return 0;
        }
    }
    sealed class TileBatch : IDisposable {
        public readonly string Hash;
        public readonly int Phase;
        readonly Dictionary<int,NativeTile> tiles;
        public TileBatch(string hash,int phase,Dictionary<int,NativeTile> tiles){Hash=hash;Phase=phase;this.tiles=tiles;}
        public NativeTile Tile(int panel){NativeTile b;return tiles.TryGetValue(panel,out b)?b:null;}
        public bool Matches(string hash,int phase){return Hash==hash&&Phase==phase;}
        public void Dispose(){foreach(var b in tiles.Values)b.Dispose();tiles.Clear();}
    }
    sealed class MediaPack {
        public readonly string Hash;
        readonly byte[][][] shots;
        MediaPack(string hash,byte[][][] shots){Hash=hash;this.shots=shots;}
        public static MediaPack Fetch(string server,MediaInfo info){
            if(info==null||!info.Valid())throw new InvalidDataException("Invalid media metadata");
            var req=(HttpWebRequest)WebRequest.Create(server+"/api/campaign/media/"+info.sha256);
            req.Timeout=8000;req.ReadWriteTimeout=8000;req.AllowAutoRedirect=false;req.Proxy=null;
            using(var watchdog=new Timer(_=>{try{req.Abort();}catch{}},null,60000,Timeout.Infinite))
            using(var response=(HttpWebResponse)req.GetResponse())
            using(var stream=response.GetResponseStream())
            using(var memory=new MemoryStream(info.size)){
                if(response.StatusCode!=HttpStatusCode.OK)throw new IOException("Media HTTP error");
                var buffer=new byte[65536];int n;
                while((n=stream.Read(buffer,0,buffer.Length))>0){
                    if(memory.Length+n>info.size)throw new InvalidDataException("Media too large");
                    memory.Write(buffer,0,n);
                }
                if(memory.Length!=info.size)throw new InvalidDataException("Incomplete media");
                memory.Position=0;
                using(var sha=SHA256.Create())if(BitConverter.ToString(sha.ComputeHash(memory)).Replace("-","").ToLowerInvariant()!=info.sha256)throw new InvalidDataException("Media hash mismatch");
                memory.Position=0;
                using(var reader=new BinaryReader(memory)){
                    if(new string(reader.ReadChars(4))!="MIP3"||reader.ReadInt32()!=info.loop_seconds||reader.ReadInt32()!=info.starts.Length)throw new InvalidDataException("Invalid media header");
                    var shots=new byte[info.starts.Length][][];
                    for(int i=0;i<shots.Length;i++){
                        if(reader.ReadInt32()!=info.starts[i])throw new InvalidDataException("Invalid media timing");
                        shots[i]=new byte[13][];
                        for(int p=0;p<13;p++){
                            int length=reader.ReadInt32();
                            if(length<2||length>4*1024*1024||memory.Length-memory.Position<length)throw new InvalidDataException("Invalid tile");
                            shots[i][p]=reader.ReadBytes(length);
                        }
                    }
                    if(memory.Position!=memory.Length)throw new InvalidDataException("Trailing media bytes");
                    return new MediaPack(info.sha256,shots);
                }
            }
        }
        public TileBatch Decode(int phase,int[] panels){
            var tiles=new Dictionary<int,NativeTile>();
            try{
                foreach(int p in panels.Distinct()){
                    int w=p==1?3840:1920,h=p==1?2160:1080;
                    using(var stream=new MemoryStream(shots[phase][p-1],false))
                    using(var image=Image.FromStream(stream,false,true)){
                        if(image.Width!=w||image.Height!=h)throw new InvalidDataException("Wrong native tile size");
                        tiles.Add(p,new NativeTile(image,w,h));
                    }
                }
                return new TileBatch(Hash,phase,tiles);
            }catch{foreach(var b in tiles.Values)b.Dispose();throw;}
        }
    }
    static class WallMotion {
        // Every output receives the same tick and phase; physical x positions
        // determine where a single light sweep appears across the installation.
        public static int Tick(double elapsed){return (int)(Math.Max(0,elapsed)*20)%120;}
        public static Rectangle Strip(Size size){return new Rectangle(0,Math.Max(0,size.Height-Math.Max(18,size.Height/32)),size.Width,Math.Max(18,size.Height/32));}
        // Outer Christmas panels receive a small moving 2.5D highlight over the
        // actual ornament/tree geometry. The center keeps the continuous fibre rail.
        public static Rectangle Region(Size size,int panel,bool cinematic=false){
            if(!cinematic||panel==1)return Strip(size);
            var t=Art.CampaignBounds(panel);
            if(t.X!=0&&t.X!=1440)return Strip(size);
            if(size.Width<=0||size.Height<=0)return Rectangle.Empty;
            float x=t.X==0? (t.Y==456?190:t.Y==726?240:193) : (t.Y==456?1730:t.Y==726?1680:1727);
            float y=t.Y==456?542:t.Y==726?760:1065;
            float sx=size.Width/(float)t.Width,sy=size.Height/(float)t.Height;
            var region=new Rectangle((int)Math.Floor((x-t.X-32)*sx),(int)Math.Floor((y-t.Y-32)*sy),(int)Math.Ceiling(64*sx)+2,(int)Math.Ceiling(64*sy)+2);
            return Rectangle.Intersect(new Rectangle(Point.Empty,size),region);
        }
        public static Rectangle Dirty(Size size,int panel,int tick,bool cinematic=false){
            if(tick<0||size.Width<=0||size.Height<=0)return Rectangle.Empty;
            var tile=Art.CampaignBounds(panel);var band=Region(size,panel,cinematic);
            if(cinematic&&panel!=1&&(tile.X==0||tile.X==1440))return band;
            float world=-400+tick/119f*2720f;
            float local=(world-tile.X)*size.Width/tile.Width;
            float radius=260f*size.Width/tile.Width;
            return Rectangle.Intersect(band,new Rectangle((int)Math.Floor(local-radius)-2,band.Top,(int)Math.Ceiling(2*radius)+4,band.Height));
        }
        static void JewelMotion(Graphics g,Rectangle region,int panel,int tick){
            if(region.Width<4||region.Height<4)return;
            var saved=g.Save();
            try{
                g.SetClip(region,System.Drawing.Drawing2D.CombineMode.Intersect);
                float cx=region.Left+region.Width*.5f,cy=region.Top+region.Height*.5f;
                double theta=tick*Math.PI/60+(panel%4)*Math.PI/6;
                float u=Math.Min(region.Width,region.Height);
                // A small orbit with front/back scale and luminance mimics real
                // depth; only the moving reflections are painted over the plate.
                for(int i=0;i<3;i++){
                    double a=theta+i*Math.PI*2/3;
                    float z=(float)(.5+.5*Math.Sin(a));
                    float x=cx+(float)Math.Cos(a)*u*.34f,y=cy+(float)Math.Sin(a)*u*.19f;
                    float radius=u*(.025f+.045f*z);
                    using(var halo=new SolidBrush(Color.FromArgb((int)(18+36*z),255,205,105)))
                        g.FillEllipse(halo,x-radius*2.1f,y-radius*2.1f,radius*4.2f,radius*4.2f);
                    using(var light=new SolidBrush(Color.FromArgb((int)(115+130*z),255,245,207))){
                        float h=radius*1.6f,w=radius*1.05f;
                        g.FillPolygon(light,new[]{new PointF(x,y-h),new PointF(x+w*.22f,y-h*.18f),new PointF(x+w,y),new PointF(x+w*.22f,y+h*.18f),new PointF(x,y+h),new PointF(x-w*.22f,y+h*.18f),new PointF(x-w,y),new PointF(x-w*.22f,y-h*.18f)});
                    }
                }
            }finally{g.Restore(saved);}
        }
        public static void Draw(Graphics g,Size size,int panel,int tick,bool cinematic=false){
            if(tick<0)return;
            var tile=Art.CampaignBounds(panel);var band=Region(size,panel,cinematic);
            if(cinematic&&panel!=1&&(tile.X==0||tile.X==1440)){JewelMotion(g,band,panel,tick);return;}
            float world=-400+tick/119f*2720f;
            float local=(world-tile.X)*size.Width/tile.Width;
            float radius=260f*size.Width/tile.Width;
            if(local+radius<0||local-radius>size.Width)return;
            // Paint only a thin accent strip, never a full-screen transparent layer.
            using(var brush=new System.Drawing.Drawing2D.LinearGradientBrush(new RectangleF(local-radius,band.Top,2*radius,Math.Max(1,band.Height)),Color.Transparent,Color.Transparent,0f)){
                var blend=new System.Drawing.Drawing2D.ColorBlend();
                blend.Colors=new[]{Color.Transparent,Color.FromArgb(210,255,223,150),Color.Transparent};
                blend.Positions=new[]{0f,.5f,1f};brush.InterpolationColors=blend;
                g.FillRectangle(brush,local-radius,band.Top+band.Height*.43f,2*radius,Math.Max(2,band.Height*.14f));
                // Small moving specular highlights share the world coordinate and tick.
                // They stay inside the existing dirty strip and sweep rectangle.
                for(int i=-2;i<=2;i++){
                    float px=local+i*radius*.31f;
                    if(px<0||px>size.Width)continue;
                    float pulse=.45f+.55f*(float)Math.Abs(Math.Sin((tick+i*11)*.19));
                    float ry=Math.Max(2,band.Height*.34f*pulse),rx=ry*1.5f,py=band.Top+band.Height*.5f;
                    using(var sparkle=new SolidBrush(Color.FromArgb((int)(160+90*pulse),255,239,191))){
                        g.FillPolygon(sparkle,new[]{new PointF(px,py-ry),new PointF(px+rx*.18f,py-ry*.18f),new PointF(px+rx,py),new PointF(px+rx*.18f,py+ry*.18f),new PointF(px,py+ry),new PointF(px-rx*.18f,py+ry*.18f),new PointF(px-rx,py),new PointF(px-rx*.18f,py-ry*.18f)});
                    }
                }
            }
        }
    }
}

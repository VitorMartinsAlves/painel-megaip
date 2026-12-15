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
        public static int Tick(double elapsed){return (int)(Math.Max(0,elapsed)*20)%600;}
        public static float Ease(double elapsed){
            double t=Math.Max(0,Math.Min(1,elapsed/1.35));return (float)(t*t*(3-2*t));
        }
        public static Rectangle Strip(Size size){return new Rectangle(0,Math.Max(0,size.Height-Math.Max(18,size.Height/32)),size.Width,Math.Max(18,size.Height/32));}
        public static Rectangle Region(Size size,int panel,bool cinematic=false){
            if(!cinematic)return Strip(size);
            var t=Art.CampaignBounds(panel);
            if(panel==1||t.Y==456)return new Rectangle(0,0,size.Width,Math.Max(1,size.Height*7/100));
            return Strip(size);
        }
        public static Rectangle Dirty(Size size,int panel,int tick,bool cinematic=false){
            if(tick<0||size.Width<=0||size.Height<=0)return Rectangle.Empty;
            if(cinematic)return Region(size,panel,true);
            var tile=Art.CampaignBounds(panel);var band=Strip(size);
            float world=-400+(tick%120)/119f*2720f;
            float local=(world-tile.X)*size.Width/tile.Width,radius=260f*size.Width/tile.Width;
            return Rectangle.Intersect(band,new Rectangle((int)Math.Floor(local-radius)-2,band.Top,(int)Math.Ceiling(2*radius)+4,band.Height));
        }
        // Three cached tiny transparent sprites, shared by the entire wall.
        static readonly Bitmap Aurora=Sprite(144,24,Color.FromArgb(65,58,247,184));
        static readonly Bitmap Mist=Sprite(100,20,Color.FromArgb(58,143,194,255));
        static readonly Bitmap Snow=Sprite(12,12,Color.FromArgb(230,238,248,255));
        static Bitmap Sprite(int w,int h,Color color){
            var b=new Bitmap(w,h,PixelFormat.Format32bppPArgb);
            using(var g=Graphics.FromImage(b))
            using(var path=new System.Drawing.Drawing2D.GraphicsPath()){
                path.AddEllipse(0,0,w-1,h-1);
                using(var brush=new System.Drawing.Drawing2D.PathGradientBrush(path)){
                    brush.CenterColor=color;brush.SurroundColors=new[]{Color.FromArgb(0,color)};g.FillPath(brush,path);
                }
            }
            return b;
        }
        static double Wrap(double x,double n){return ((x%n)+n)%n;}
        static void GameMotion(Graphics g,Size size,int panel,int tick){
            var tile=Art.CampaignBounds(panel);var band=Region(size,panel,true);
            if(band.Width<=0||band.Height<=0)return;
            var saved=g.Save();
            try{
                g.SetClip(band,System.Drawing.Drawing2D.CombineMode.Intersect);
                float scale=size.Width/(float)tile.Width;
                double t=tick/600.0,angle=t*Math.PI*2;
                bool sky=panel==1||tile.Y==456;
                // World-space trajectories continue across physical screen boundaries.
                // Slow aurora, faster mist and nearby snow are independent depth planes.
                for(int depth=0;depth<3;depth++){
                    if(!sky&&depth<2)continue;
                    Bitmap sprite=depth==0?Aurora:depth==1?Mist:Snow;
                    int count=depth==0?8:depth==1?13:62;
                    for(int i=0;i<count;i++){
                        double seed=i*137.507764+depth*91.7;
                        double x=Wrap(seed*(depth==2?2.31:4.13)+Math.Sin(angle+depth*.7+i*.37)*(depth==0?24:depth==1?66:132),1920);
                        double v=depth==2?Wrap(i*.618033988+t*3,1):.20+.60*(.5+.5*Math.Sin(i*1.83+angle*(depth+1)));
                        float w=(depth==0?160:depth==1?106:1.7f+(i%4)*.65f)*scale;
                        float h=depth==0?band.Height*.74f:depth==1?band.Height*.46f:w;
                        float local=(float)(x-tile.X)*scale;
                        if(local+w<0||local-w>size.Width)continue;
                        float y=band.Top+(float)v*band.Height;
                        g.DrawImage(sprite,new RectangleF(local-w/2,y-h/2,w,h));
                    }
                }
            }finally{g.Restore(saved);}
        }
        public static void Draw(Graphics g,Size size,int panel,int tick,bool cinematic=false){
            if(tick<0)return;
            if(cinematic){GameMotion(g,size,panel,tick);return;}
            var tile=Art.CampaignBounds(panel);var band=Strip(size);
            float world=-400+(tick%120)/119f*2720f;
            float local=(world-tile.X)*size.Width/tile.Width,radius=260f*size.Width/tile.Width;
            if(local+radius<0||local-radius>size.Width)return;
            using(var brush=new System.Drawing.Drawing2D.LinearGradientBrush(new RectangleF(local-radius,band.Top,2*radius,Math.Max(1,band.Height)),Color.Transparent,Color.Transparent,0f)){
                var blend=new System.Drawing.Drawing2D.ColorBlend();
                blend.Colors=new[]{Color.Transparent,Color.FromArgb(210,255,223,150),Color.Transparent};
                blend.Positions=new[]{0f,.5f,1f};brush.InterpolationColors=blend;
                g.FillRectangle(brush,local-radius,band.Top+band.Height*.43f,2*radius,Math.Max(2,band.Height*.14f));
            }
        }
    }
}

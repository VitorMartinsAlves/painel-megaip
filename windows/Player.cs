using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Net;
using System.Runtime.InteropServices;
using System.Text;
using System.Web.Script.Serialization;
using System.Windows.Forms;

namespace MegaIP {
    public sealed class Month {
        public int? installed {get;set;}
        public int? cancelled {get;set;}
        public int? additional {get;set;}
        public int? Cancel {get {return cancelled.HasValue || additional.HasValue ? (int?)((cancelled??0)+(additional??0)) : null;}}
    }
    public sealed class Data {
        public int year {get;set;}
        public int? goal {get;set;}
        public string slogan {get;set;}
        public string footer {get;set;}
        public int[] compare {get;set;}
        public Month[] months {get;set;}
        public Dictionary<string,bool> published {get;set;}
    }
    public sealed class SceneLayer {
        public string type {get;set;}
        public string color {get;set;}
        public string color2 {get;set;}
        public string text {get;set;}
        public string motion {get;set;}
        public float x {get;set;}
        public float y {get;set;}
        public float w {get;set;}
        public float h {get;set;}
        public float size {get;set;}
        public float speed {get;set;}
        public float amount {get;set;}
        public int count {get;set;}
        public float[] points {get;set;}
        public float? @from {get;set;}
        public float? until {get;set;}
        public float? fade {get;set;}
        public float? opacity {get;set;}
        public string font {get;set;}
        public string variant {get;set;}
    }
    public sealed class Scene {
        public int version {get;set;}
        public int loop_seconds {get;set;}
        public SceneLayer[] layers {get;set;}
        static bool Range(float value,float min,float max){return !Single.IsNaN(value)&&value>=min&&value<=max;}
        static bool ColorOk(string value){return value!=null&&System.Text.RegularExpressions.Regex.IsMatch(value,@"\A#[0-9a-fA-F]{6}\z");}
        public bool Valid(){
            if(version!=1||loop_seconds<4||loop_seconds>120||layers==null||layers.Length<1||layers.Length>160)return false;
            int particles=0;
            foreach(var l in layers){
                if(l==null||!Range(l.x,-200,2200)||!Range(l.y,-200,2200)||!Range(l.amount,0,.5f)||!Range(l.speed,0,120)||l.motion!=null&&l.motion!="pulse"&&l.motion!="sway")return false;
                if(l.type!="logo"&&!ColorOk(l.color))return false;
                if(!Range(l.opacity??1,0,1)||!Range(l.@from??0,0,loop_seconds)||!Range(l.until??loop_seconds,0,loop_seconds)||!Range(l.fade??0,0,6)||(l.until??loop_seconds)<=(l.@from??0)||2*(l.fade??0)>(l.until??loop_seconds)-(l.@from??0))return false;
                if(l.font!=null&&(l.type!="text"||(l.font!="serif"&&l.font!="sans")))return false;
                if(l.variant!=null&&(l.type!="logo"||(l.variant!="brand"&&l.variant!="white")))return false;
                switch(l.type){
                    case "gradient": if(!ColorOk(l.color2))return false;break;
                    case "rect":case "ellipse":case "logo":case "glow": if(!Range(l.w,1,2000)||!Range(l.h,1,2000))return false;break;
                    case "ribbon":if(l.points==null||l.points.Length!=8||l.points.Any(v=>!Range(v,-200,2200))||!Range(l.size,1,2000))return false;break;
                    case "polygon":if(l.points==null||l.points.Length<6||l.points.Length>80||l.points.Length%2!=0||l.points.Any(v=>!Range(v,-200,2200)))return false;break;
                    case "text":if(String.IsNullOrEmpty(l.text)||l.text.Length>100||!Range(l.size,1,2000)||!Range(l.w,1,2000))return false;break;
                    case "snow":particles+=l.count;if(l.count<1||particles>256||!Range(l.size,1,30))return false;break;
                    case "star":if(!Range(l.size,1,2000))return false;break;
                    default:return false;
                }
            }
            return true;
        }
    }
    public sealed class Campaign {
        public Scene scene {get;set;}
        public string kind {get;set;}
        public long started_at {get;set;}
        public long ends_at {get;set;}
        public static double Now(){return (DateTime.UtcNow-new DateTime(1970,1,1,0,0,0,DateTimeKind.Utc)).TotalSeconds;}
        public bool Active(double now){return (scene!=null?scene.Valid():kind=="christmas") && started_at>0 && ends_at>started_at && ends_at-started_at<=3600 && now>=started_at && now<ends_at;}
    }
    public sealed class Snapshot {
        public Campaign campaign {get;set;}
        public Dictionary<string,MediaInfo> campaign_media {get;set;}
        public string campaign_prefetch {get;set;}
        public long version {get;set;}
        public string updated {get;set;}
        public Data data {get;set;}
        public Dictionary<string,int> mapping {get;set;}
    }
    public sealed class Config {
        public string server {get;set;}
        public Dictionary<string,int> monitors {get;set;}
        public int interval_seconds {get;set;}
        public bool? keep_display_awake {get;set;}
        public bool? auto_update {get;set;}
    }
    public sealed class Cached {
        public string server {get;set;}
        public string json {get;set;}
    }
    static class Log {
        static readonly object Gate=new object();
        public static void Write(string message) {
            try { lock(Gate) {
                string dir=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"MegaIP");
                Directory.CreateDirectory(dir);string path=Path.Combine(dir,"player.log");
                if(File.Exists(path)&&new FileInfo(path).Length>131072)File.Delete(path);
                File.AppendAllText(path,DateTime.Now.ToString("s")+" "+message+Environment.NewLine,Encoding.UTF8);
            }}catch{}
        }
    }
    static class Protocol {
        public static readonly int[] Panels = {4,8,9,6,5,10,7,12,3,2,11,13};
        static JavaScriptSerializer Serializer() {return new JavaScriptSerializer { MaxJsonLength=65536 };}
        public static T Parse<T>(string raw) {return Serializer().Deserialize<T>(raw);}
        public static string Json(object value) {return Serializer().Serialize(value);}
        public static Config LoadConfig(string path) {
            var c=Parse<Config>(File.ReadAllText(path,Encoding.UTF8));
            Uri u;
            if(c==null || !Uri.TryCreate(c.server,UriKind.Absolute,out u) ||
               (u.Scheme!="http" && u.Scheme!="https") || u.UserInfo!="" || u.AbsolutePath!="/" || u.Query!="" || u.Fragment!="")
                throw new InvalidDataException("Informe o endereço HTTP(S) do servidor, sem caminho.");
            c.server=u.GetLeftPart(UriPartial.Authority);
            if(c.monitors==null || c.monitors.Count!=13 ||
               !c.monitors.Values.OrderBy(x=>x).SequenceEqual(Enumerable.Range(1,13)) ||
               c.monitors.Keys.Any(x=>String.IsNullOrWhiteSpace(x)))
                throw new InvalidDataException("Mapeie os 13 painéis sem duplicatas.");
            if(c.interval_seconds==0) c.interval_seconds=5;
            if(c.interval_seconds<3 || c.interval_seconds>120) throw new InvalidDataException("Intervalo entre 3 e 120 segundos.");
            return c;
        }
        public static Snapshot Decode(string raw) {
            var s=Parse<Snapshot>(raw);
            if(s==null || s.version<0 || s.data==null || s.mapping==null ||
               s.data.year<2000 || s.data.year>2100 || s.data.months==null || s.data.months.Length!=12 ||
               s.data.compare==null || s.data.compare.Length!=2 || s.data.compare.Any(x=>x<1 || x>12) ||
               s.data.compare[0]==s.data.compare[1] || s.data.slogan==null || s.data.footer==null ||
               s.data.slogan.Length>180 || s.data.footer.Length>100 || s.data.goal<0 || s.data.goal>100000000)
                throw new InvalidDataException("Resposta inválida.");
            for(int i=0;i<12;i++) {
                int month;
                if(!s.mapping.TryGetValue(Panels[i].ToString(CultureInfo.InvariantCulture),out month) || month!=i+1)
                    throw new InvalidDataException("Mapeamento incompatível.");
                var m=s.data.months[i];
                if(m==null || new[]{m.installed,m.cancelled,m.additional}.Any(n=>n<0 || n>100000000))
                    throw new InvalidDataException("Indicador inválido.");
            }
            return s;
        }
        public static string Fetch(string server) {
            var req=(HttpWebRequest)WebRequest.Create(server+"/api/state");
            req.Timeout=5000; req.ReadWriteTimeout=5000; req.AllowAutoRedirect=false;
            req.Proxy=null; req.Accept="application/json"; req.UserAgent="MegaIP-Native/2";
            using(var deadline=new System.Threading.Timer(_=>{try{req.Abort();}catch{}},null,8000,System.Threading.Timeout.Infinite))
            using(var res=(HttpWebResponse)req.GetResponse())
            using(var stream=res.GetResponseStream())
            using(var buffer=new MemoryStream()) {
                if(res.StatusCode!=HttpStatusCode.OK) throw new IOException("HTTP "+res.StatusCode);
                byte[] chunk=new byte[4096]; int n;
                while((n=stream.Read(chunk,0,chunk.Length))>0) {
                    if(buffer.Length+n>65536) throw new InvalidDataException("Resposta muito grande.");
                    buffer.Write(chunk,0,n);
                }
                return Encoding.UTF8.GetString(buffer.ToArray());
            }
        }
        public static bool Visible(Data data,int panel) {
            bool value;
            return data.published==null || !data.published.TryGetValue(panel.ToString(CultureInfo.InvariantCulture),out value) || value;
        }
        public static string Signature(Snapshot s,int panel) {
            if(s==null) return "";
            if(!Visible(s.data,panel)) return "hidden";
            if(panel==1) return Json(s.data);
            return s.data.year.ToString(CultureInfo.InvariantCulture)+":"+Json(s.data.months[s.mapping[panel.ToString(CultureInfo.InvariantCulture)]-1]);
        }
        public static string LoadCache(string path,string server) {
            try {var c=Parse<Cached>(File.ReadAllText(path,Encoding.UTF8)); if(c.server==server){Decode(c.json);return c.json;}} catch {}
            return null;
        }
        public static void SaveCache(string path,string server,string raw) {
            string temp=path+".tmp";
            try {
                Directory.CreateDirectory(Path.GetDirectoryName(path));
                File.WriteAllText(temp,Json(new Cached{server=server,json=raw}),Encoding.UTF8);
                if(File.Exists(path)) File.Replace(temp,path,null); else File.Move(temp,path);
            } finally {if(File.Exists(temp)) File.Delete(temp);}
        }
    }
    static class Art {
        static readonly string[] Names={"Janeiro","Fevereiro","Março","Abril","Maio","Junho","Julho","Agosto","Setembro","Outubro","Novembro","Dezembro"};
        static readonly CultureInfo Pt=CultureInfo.GetCultureInfo("pt-BR");
        static readonly Color White=Color.White, Green=Color.FromArgb(57,220,124), Dark=Color.FromArgb(5,7,6);
        static Color Hex(string s){return ColorTranslator.FromHtml(s);}
        static string Fmt(long? n){return n.HasValue?n.Value.ToString("N0",Pt):"—";}
        static void Rect(Graphics g,float x,float y,float w,float h,Color color){using(var b=new SolidBrush(color))g.FillRectangle(b,x,y,w,h);}
        static void Text(Graphics g,string value,float x,float y,float size,Color color,bool bold=true,float max=1800,StringAlignment align=StringAlignment.Center,string family="Arial"){
            if(String.IsNullOrEmpty(value))return;
            using(var format=new StringFormat(StringFormat.GenericTypographic)){
                format.Alignment=align;format.LineAlignment=StringAlignment.Center;format.FormatFlags|=StringFormatFlags.NoWrap;
                var style=bold?FontStyle.Bold:FontStyle.Regular;
                using(var measure=new Font(family,size,style,GraphicsUnit.Pixel)){
                    float width=g.MeasureString(value,measure,Int32.MaxValue,format).Width;
                    if(width>max)size*=max/width;
                }
                using(var font=new Font(family,Math.Max(1,size),style,GraphicsUnit.Pixel))
                using(var brush=new SolidBrush(color))g.DrawString(value,font,brush,new PointF(x,y),format);
            }
        }
        static void Donut(Graphics g,float x,float y,float r,long?[] values,Color[] colors){
            float width=116; var bounds=new RectangleF(x-r,y-r,r*2,r*2);
            using(var pen=new Pen(Hex("#303530"),width))g.DrawEllipse(pen,bounds);
            long total=values.Sum(v=>v??0);
            if(total<=0)return;
            float start=-90;
            for(int i=0;i<values.Length;i++){
                float sweep=360f*(values[i]??0)/total;
                if(sweep>0)using(var pen=new Pen(colors[i],width))g.DrawArc(pen,bounds,start,Math.Min(360,sweep));
                start+=sweep;
            }
        }
        static long? Total(IEnumerable<int?> values) {
            var known=values.Where(x=>x.HasValue).Select(x=>(long)x.Value).ToArray();
            return known.Length==0?(long?)null:known.Sum();
        }
        public static void Draw(Graphics g,Size size,Snapshot s,int panel,bool offline,string identify) {
            using(var black=new SolidBrush(Color.Black))g.FillRectangle(black,0,0,size.Width,size.Height);
            if(size.Width<=0 || size.Height<=0)return;
            float scale=Math.Min(size.Width/1920f,size.Height/1080f);
            var state=g.Save();
            try {
                g.TranslateTransform((size.Width-1920*scale)/2,(size.Height-1080*scale)/2);
                g.ScaleTransform(scale,scale);
                g.SmoothingMode=SmoothingMode.AntiAlias;
                g.TextRenderingHint=System.Drawing.Text.TextRenderingHint.AntiAliasGridFit;
                if(identify!=null) {
                    Rect(g,0,0,1920,1080,Dark);Text(g,identify,960,400,96,Green);Text(g,size.Width+" × "+size.Height,960,575,75,White);Text(g,"ESC para sair",960,750,48,White);
                } else if(s==null) {
                    if(panel!=1)EmptyMonthly(g);else {Text(g,"MEGA IP",960,435,180,Green);Text(g,"Aguardando dados do servidor",960,625,65,White);}
                } else if(!Protocol.Visible(s.data,panel)) EmptyMonthly(g);
                else if(panel==1) Consolidated(g,s.data); else Monthly(g,s.data,s.mapping[panel.ToString(CultureInfo.InvariantCulture)]-1);
                if(offline && identify==null) {
                    Rect(g,1270,1024,650,56,Hex("#ad5900"));
                    Text(g,s==null?"SEM CONEXÃO":"SEM CONEXÃO · Últimos dados disponíveis",1595,1052,26,White);
                }
            } finally {g.Restore(state);}
        }
        // Matching reference artwork for the lightweight native player.
        static readonly Color MonthlyRed=Hex("#ff1929"), MonthlyYellow=Hex("#fec430");
        static readonly Bitmap MonthlyLogo=LoadLogo("iVBORw0KGgoAAAANSUhEUgAAAMMAAAB2AgMAAAAIFs//AAAADFBMVEUAAAAAyBz///8AAADMcfcfAAAAAXRSTlMAQObYZgAABKBJREFUeNrtmDGL3EYUx38zJ8FxaVRoXV8VjsVFykCKTMBFIM0Qdo98hnyK/RLpU5rdJciFIZCAJ5B8A2MfuLleMpGLGIPEKsWMtBpJo9UH8DQn7c1f8/7vvfnPmwefx9Ihgv+JNQCHhYht/yU3FxHbwXtznEc4c0KQMWKlJlbtQcQli9yosvbpauCIAICrJ4/uSfqATdDZq8k14h9nIvflg/0bzTiptd36Ih4zH5h05urc4X64CgEOD72Xt2tAvvERPsCLMvDuDoR1V+erdA5AZYBkxHySghtFx721Kv76eg4A+S08eTxbJXQ1D6BozXKIDSszC6AxjoL0UyAIgNIFTwLECvhqHkAFKIcQuu7WzsKJZbrcFZvmb0drFIeBWYmNR8qLNgWPE1u4it2nKktdgjpqgAxyEFt9QaQkHFIMoMgN8YZpJgowCEASCYUCksoQ67Gi2ZFYIpbHs87SMIAIqEEZJHX1DwaKWYB1veORGlUqGgOafF6kjWMe/5FAwc0v5Obn5+v9fsd+v4P1/tc2C8seHUnxw39QGZK0Mlg9vIE1csfNzs579WcXQ5CkZVKQIZTovnQL7K7dw3BI+Ovb15XbtS73d0zPru2cQr9XGUKBJ9G3ANcTTpbwql3i1lPWXcC9Ej6oDKEaM/XNaR4cIKVI3C+n+x0f793DNKIBVGOWrdDaHFs3THpzGHTpQpktPs8tQjXj02cWEVMQ8uhk3pNghr/fs59bwxq1bAkiQDhPBYls+5klgYhyoZ9aTexo3C32VXN5Xu3xUJX3jf0DrHcfkXtOE0oqQSyhUXbKKHuqveOisBuQ3uF5mjs83MwIkovED/1N2A/a4yVk4tbouerTDZx+ks9DAazCifFmdtd2zv10sTYuAelVio8XsrbdtWZhHiZup0aXo9HL3CHz3TyNelQt3beZeLOfpFGGtt0pFD+zXHF6EtWqKCM6jwEaSJJxsf845YTURVr6p4Npg3+aMKqN22q77PrUFiyLmaetmC9FCNUAGpBd5sYasUV8p9CalWKlWG164SucNsouX5KIyO4zmwcq6a+hG0PcvJy0Kjlrx1mVYgrQxVlF24I2g6hEQAMV1EXLQjeGmPSLxFujmJYo66gCdMkLWm0Py6C1SVWGmKROS5A9Dfac2X/RTYbQ8PKb1FXIF0KxobBliM58Xw2Na8vYDZVBKBoa8RQkTReQwU2gO9KqjCQFwQv92q2RtKZrKKEG0d3mtlQZ8TMFVPpfa5Xx7KldodLdWvOMWAuAuDGFW0MAlDV1fzuaEog4GISmAgzvt3ZyrAe3/InDuY6ooypujudKZh4AEDUxR8ujDkb9fGOyhUJ+1hKhwgDlXyNbpQ6aFatONdyNyZ0f8XzTBGG6G5P0dDvc1njabQbpjt50HkBSmX7XIL9tr9I+6e97CfybV8mU/rVzrnHiEFU/ubvAeYDjoBY1o77EoHGSD6vXoud6a9Fm3ALwr4bW5tblwzaIl6jiYjNmeJ++6jUFAiP/fVwh+9RCpdKw7/N2vQzQ68m8u5vvdE1coye6aVO7Wcx0r6Z7DiKYSqEOgpjOv3xpBfV5zI3/AUM2aw/cHpWNAAAAAElFTkSuQmCC");
        static readonly Bitmap MonthlyLogoWhite=LoadLogo("iVBORw0KGgoAAAANSUhEUgAAAMMAAAB2AgMAAAAIFs//AAAADFBMVEUAAAD///////8AAAA4fh26AAAAAXRSTlMAQObYZgAABKBJREFUeNrtmDGL3EYUx38zJ8FxaVRoXV8VjsVFykCKTMBFIM0Qdo98hnyK/RLpU5rdJciFIZCAJ5B8A2MfuLleMpGLGIPEKsWMtBpJo9UH8DQn7c1f8/7vvfnPmwefx9Ihgv+JNQCHhYht/yU3FxHbwXtznEc4c0KQMWKlJlbtQcQli9yosvbpauCIAICrJ4/uSfqATdDZq8k14h9nIvflg/0bzTiptd36Ih4zH5h05urc4X64CgEOD72Xt2tAvvERPsCLMvDuDoR1V+erdA5AZYBkxHySghtFx721Kv76eg4A+S08eTxbJXQ1D6BozXKIDSszC6AxjoL0UyAIgNIFTwLECvhqHkAFKIcQuu7WzsKJZbrcFZvmb0drFIeBWYmNR8qLNgWPE1u4it2nKktdgjpqgAxyEFt9QaQkHFIMoMgN8YZpJgowCEASCYUCksoQ67Gi2ZFYIpbHs87SMIAIqEEZJHX1DwaKWYB1veORGlUqGgOafF6kjWMe/5FAwc0v5Obn5+v9fsd+v4P1/tc2C8seHUnxw39QGZK0Mlg9vIE1csfNzs579WcXQ5CkZVKQIZTovnQL7K7dw3BI+Ovb15XbtS73d0zPru2cQr9XGUKBJ9G3ANcTTpbwql3i1lPWXcC9Ej6oDKEaM/XNaR4cIKVI3C+n+x0f793DNKIBVGOWrdDaHFs3THpzGHTpQpktPs8tQjXj02cWEVMQ8uhk3pNghr/fs59bwxq1bAkiQDhPBYls+5klgYhyoZ9aTexo3C32VXN5Xu3xUJX3jf0DrHcfkXtOE0oqQSyhUXbKKHuqveOisBuQ3uF5mjs83MwIkovED/1N2A/a4yVk4tbouerTDZx+ks9DAazCifFmdtd2zv10sTYuAelVio8XsrbdtWZhHiZup0aXo9HL3CHz3TyNelQt3beZeLOfpFGGtt0pFD+zXHF6EtWqKCM6jwEaSJJxsf845YTURVr6p4Npg3+aMKqN22q77PrUFiyLmaetmC9FCNUAGpBd5sYasUV8p9CalWKlWG164SucNsouX5KIyO4zmwcq6a+hG0PcvJy0Kjlrx1mVYgrQxVlF24I2g6hEQAMV1EXLQjeGmPSLxFujmJYo66gCdMkLWm0Py6C1SVWGmKROS5A9Dfac2X/RTYbQ8PKb1FXIF0KxobBliM58Xw2Na8vYDZVBKBoa8RQkTReQwU2gO9KqjCQFwQv92q2RtKZrKKEG0d3mtlQZ8TMFVPpfa5Xx7KldodLdWvOMWAuAuDGFW0MAlDV1fzuaEog4GISmAgzvt3ZyrAe3/InDuY6ooypujudKZh4AEDUxR8ujDkb9fGOyhUJ+1hKhwgDlXyNbpQ6aFatONdyNyZ0f8XzTBGG6G5P0dDvc1njabQbpjt50HkBSmX7XIL9tr9I+6e97CfybV8mU/rVzrnHiEFU/ubvAeYDjoBY1o77EoHGSD6vXoud6a9Fm3ALwr4bW5tblwzaIl6jiYjNmeJ++6jUFAiP/fVwh+9RCpdKw7/N2vQzQ68m8u5vvdE1coye6aVO7Wcx0r6Z7DiKYSqEOgpjOv3xpBfV5zI3/AUM2aw/cHpWNAAAAAElFTkSuQmCC");
        static Bitmap LoadLogo(string encoded){
            using(var ms=new MemoryStream(Convert.FromBase64String(encoded)))
            using(var im=Image.FromStream(ms))return new Bitmap(im);
        }
        static void Shape(Graphics g,string commands,Color color){
            var tokens=commands.Split(new[]{' '},StringSplitOptions.RemoveEmptyEntries);
            int i=0;
            using(var p=new GraphicsPath(FillMode.Winding)){
                PointF last=PointF.Empty,first=PointF.Empty;
                Func<PointF> next=()=>new PointF(float.Parse(tokens[i++],CultureInfo.InvariantCulture),float.Parse(tokens[i++],CultureInfo.InvariantCulture));
                while(i<tokens.Length){
                    switch(tokens[i++]){
                        case "M":p.StartFigure();last=first=next();break;
                        case "L":var to=next();p.AddLine(last,to);last=to;break;
                        case "C":var a=next();var b=next();var c=next();p.AddBezier(last,a,b,c);last=c;break;
                        case "Z":p.CloseFigure();last=first;break;
                        default:throw new InvalidDataException("Invalid artwork path");
                    }
                }
                using(var brush=new SolidBrush(color))g.FillPath(brush,p);
            }
        }
        // Fixed Inter Black artwork, matching the SVG renderer; no installed font required.
        sealed class Glyph {
            public readonly int Advance;
            public readonly string Path;
            public Glyph(int advance,string path){Advance=advance;Path=path;}
        }
        static readonly string[] MonthlyTitles={"Janeiro","Fevereiro","Março","Abril","Maio","JUNHO","JULHO","Agosto","Setembro","Outubro","Novembro","Dezembro"};
        static readonly Dictionary<char,Glyph> MonthlyGlyphs=new Dictionary<char,Glyph>{
            {'0',new Glyph(71,"M 36 1 C 56 1 68 -13 68 -36 C 68 -60 56 -74 36 -74 C 15 -74 3 -60 3 -36 C 3 -13 15 1 36 1 Z M 36 -15 C 28 -15 24 -23 24 -36 C 24 -50 28 -58 36 -58 C 43 -58 47 -50 47 -36 C 47 -23 43 -15 36 -15 Z")},
            {'1',new Glyph(61,"M 4 -61 L 29 -73 L 43 -73 L 43 -16 L 58 -16 L 58 0 L 4 0 L 4 -16 L 20 -16 L 20 -49 L 4 -49 Z")},
            {'2',new Glyph(65,"M 5 0 L 61 0 L 61 -16 L 32 -16 L 39 -22 C 56 -36 60 -43 60 -51 C 60 -65 49 -74 31 -74 C 14 -74 3 -64 3 -49 L 22 -49 C 22 -55 26 -58 31 -58 C 37 -58 41 -55 41 -50 C 41 -44 37 -41 32 -37 L 5 -14 Z")},
            {'3',new Glyph(67,"M 33 1 C 51 1 63 -8 63 -21 C 63 -30 58 -36 46 -37 L 46 -38 C 55 -39 61 -44 61 -53 C 61 -65 50 -74 33 -74 C 17 -74 5 -64 5 -51 L 24 -51 C 24 -55 28 -58 33 -58 C 38 -58 42 -56 42 -51 C 42 -47 38 -44 32 -44 L 24 -44 L 24 -30 L 32 -30 C 38 -30 43 -27 43 -23 C 43 -18 39 -15 33 -15 C 28 -15 24 -18 24 -22 L 4 -22 C 4 -9 16 1 33 1 Z")},
            {'4',new Glyph(70,"M 4 -11 L 39 -11 L 39 0 L 58 0 L 58 -11 L 67 -11 L 67 -27 L 58 -27 L 58 -73 L 33 -73 L 4 -27 Z M 40 -27 L 24 -27 L 39 -52 L 40 -52 Z")},
            {'5',new Glyph(65,"M 32 1 C 50 1 61 -10 61 -25 C 61 -39 52 -49 39 -49 C 31 -49 25 -45 23 -41 L 24 -57 L 57 -57 L 57 -73 L 8 -73 L 5 -33 L 22 -29 C 24 -33 28 -35 32 -35 C 38 -35 42 -31 42 -24 C 42 -18 38 -14 32 -14 C 27 -14 22 -17 22 -22 L 3 -22 C 3 -9 15 1 32 1 Z")},
            {'6',new Glyph(67,"M 35 1 C 52 1 64 -9 64 -25 C 64 -38 55 -48 42 -48 C 34 -48 26 -44 23 -37 C 23 -49 27 -57 35 -57 C 39 -57 43 -55 44 -51 L 63 -51 C 62 -63 51 -74 35 -74 C 16 -74 3 -59 3 -36 C 3 -9 18 1 35 1 Z M 35 -14 C 29 -14 25 -18 25 -24 C 25 -30 29 -35 35 -35 C 41 -35 45 -30 45 -24 C 45 -18 41 -14 35 -14 Z")},
            {'7',new Glyph(59,"M 8 0 L 28 0 L 57 -57 L 57 -73 L 3 -73 L 3 -57 L 36 -57 Z")},
            {'8',new Glyph(68,"M 34 1 C 52 1 64 -8 64 -20 C 64 -29 57 -36 48 -37 L 48 -38 C 56 -39 62 -46 62 -54 C 62 -65 50 -74 34 -74 C 18 -74 6 -65 6 -54 C 6 -46 12 -39 20 -38 L 20 -37 C 11 -36 3 -29 3 -20 C 3 -8 16 1 34 1 Z M 34 -13 C 28 -13 24 -16 24 -21 C 24 -27 28 -30 34 -30 C 40 -30 44 -26 44 -21 C 44 -16 40 -13 34 -13 Z M 34 -44 C 29 -44 25 -47 25 -52 C 25 -56 29 -59 34 -59 C 39 -59 42 -56 42 -52 C 42 -47 39 -44 34 -44 Z")},
            {'9',new Glyph(67,"M 32 1 C 51 1 64 -14 64 -37 C 64 -64 50 -74 33 -74 C 15 -74 3 -63 3 -48 C 3 -34 12 -25 25 -25 C 34 -25 41 -29 44 -35 C 44 -24 41 -16 32 -16 C 28 -16 25 -18 24 -22 L 4 -22 C 6 -9 16 1 32 1 Z M 33 -38 C 27 -38 23 -42 23 -48 C 23 -54 27 -59 33 -59 C 39 -59 43 -54 43 -48 C 43 -42 39 -38 33 -38 Z")},
            {'.',new Glyph(29,"M 5 -16 L 21 -16 L 21 0 L 5 0 Z")},
            {'A',new Glyph(79,"M 2 0 L 24 0 L 28 -14 L 51 -14 L 55 0 L 77 0 L 53 -73 L 26 -73 Z M 33 -29 C 35 -38 37 -47 39 -57 C 41 -47 44 -38 46 -29 Z")},
            {'D',new Glyph(72,"M 33 0 C 55 0 69 -14 69 -36 C 69 -59 55 -73 32 -73 L 5 -73 L 5 0 Z M 24 -17 L 24 -56 L 31 -56 C 43 -56 49 -52 49 -36 C 49 -21 43 -17 32 -17 Z")},
            {'F',new Glyph(58,"M 5 0 L 24 0 L 24 -25 L 53 -25 L 53 -40 L 24 -40 L 24 -57 L 56 -57 L 56 -73 L 5 -73 Z")},
            {'H',new Glyph(75,"M 5 0 L 24 0 L 24 -29 L 51 -29 L 51 0 L 70 0 L 70 -73 L 51 -73 L 51 -45 L 24 -45 L 24 -73 L 5 -73 Z")},
            {'J',new Glyph(60,"M 29 1 C 45 1 55 -8 55 -23 L 55 -73 L 35 -73 L 35 -22 C 35 -17 33 -14 29 -14 C 24 -14 22 -17 22 -22 L 22 -27 L 2 -27 L 2 -23 C 2 -8 12 1 29 1 Z")},
            {'L',new Glyph(57,"M 5 0 L 54 0 L 54 -16 L 24 -16 L 24 -73 L 5 -73 Z")},
            {'M',new Glyph(96,"M 5 0 L 25 0 L 25 -28 C 25 -33 24 -46 24 -56 C 26 -45 29 -34 31 -28 L 40 0 L 56 0 L 65 -28 C 66 -34 69 -46 72 -57 C 72 -47 71 -34 71 -28 L 71 0 L 91 0 L 91 -73 L 60 -73 L 53 -50 C 52 -45 50 -33 48 -24 C 46 -33 44 -45 42 -50 L 36 -73 L 5 -73 Z")},
            {'N',new Glyph(77,"M 5 0 L 25 0 L 25 -27 C 25 -31 24 -39 24 -48 C 27 -40 30 -34 35 -27 L 51 0 L 72 0 L 72 -73 L 52 -73 L 52 -46 C 52 -41 53 -32 53 -24 C 50 -33 47 -38 44 -44 L 26 -73 L 5 -73 Z")},
            {'O',new Glyph(78,"M 39 1 C 59 1 74 -12 74 -36 C 74 -61 59 -74 39 -74 C 19 -74 3 -61 3 -36 C 3 -12 19 1 39 1 Z M 39 -16 C 29 -16 24 -23 24 -36 C 24 -49 29 -57 39 -57 C 49 -57 54 -49 54 -36 C 54 -23 49 -16 39 -16 Z")},
            {'S',new Glyph(67,"M 34 1 C 53 1 64 -7 64 -21 C 64 -33 57 -40 41 -44 L 35 -45 C 28 -46 25 -48 25 -52 C 25 -55 28 -58 34 -58 C 40 -58 44 -55 44 -50 L 63 -50 C 63 -64 52 -74 34 -74 C 17 -74 5 -64 5 -51 C 5 -39 13 -33 25 -30 L 33 -29 C 41 -27 44 -25 44 -21 C 44 -18 40 -15 34 -15 C 26 -15 22 -19 22 -26 L 3 -26 C 3 -7 15 1 34 1 Z")},
            {'U',new Glyph(72,"M 36 1 C 55 1 67 -10 67 -26 L 67 -73 L 48 -73 L 48 -28 C 48 -21 43 -16 36 -16 C 29 -16 24 -21 24 -28 L 24 -73 L 5 -73 L 5 -26 C 5 -10 17 1 36 1 Z")},
            {'a',new Glyph(60,"M 20 1 C 27 1 33 -2 36 -8 L 36 0 L 55 0 L 55 -37 C 55 -47 45 -55 29 -55 C 14 -55 6 -48 4 -39 L 22 -37 C 22 -40 25 -42 29 -42 C 33 -42 35 -40 35 -37 C 35 -34 32 -33 22 -32 C 11 -32 2 -27 2 -15 C 2 -4 10 1 20 1 Z M 27 -12 C 23 -12 21 -13 21 -16 C 21 -19 23 -21 27 -22 C 31 -22 33 -23 35 -24 L 35 -19 C 35 -14 31 -12 27 -12 Z")},
            {'b',new Glyph(65,"M 40 1 C 52 1 62 -8 62 -27 C 62 -47 51 -55 40 -55 C 32 -55 27 -51 25 -45 L 25 -73 L 5 -73 L 5 0 L 24 0 L 24 -9 L 25 -9 C 27 -3 32 1 40 1 Z M 33 -14 C 27 -14 24 -19 24 -27 C 24 -35 27 -40 33 -40 C 38 -40 41 -35 41 -27 C 41 -19 38 -14 33 -14 Z")},
            {'e',new Glyph(61,"M 31 1 C 45 1 54 -5 57 -15 L 40 -18 C 39 -15 36 -13 32 -13 C 26 -13 23 -16 22 -23 L 58 -23 L 58 -27 C 58 -45 47 -55 31 -55 C 14 -55 3 -44 3 -27 C 3 -9 14 1 31 1 Z M 22 -33 C 23 -39 26 -42 31 -42 C 36 -42 39 -39 39 -33 Z")},
            {'g',new Glyph(65,"M 31 22 C 48 22 60 13 60 -2 L 60 -55 L 40 -55 L 40 -45 C 38 -51 32 -55 24 -55 C 14 -55 3 -47 3 -27 C 3 -8 13 -1 25 -1 C 32 -1 37 -4 39 -9 L 40 -9 L 40 0 C 40 6 37 8 31 8 C 26 8 23 7 22 4 L 5 6 C 6 16 16 22 31 22 Z M 32 -15 C 26 -15 23 -19 23 -27 C 23 -35 26 -40 32 -40 C 37 -40 40 -35 40 -27 C 40 -19 37 -15 32 -15 Z")},
            {'i',new Glyph(30,"M 5 0 L 25 0 L 25 -55 L 5 -55 Z M 15 -60 C 20 -60 24 -64 24 -69 C 24 -74 20 -78 15 -78 C 9 -78 5 -74 5 -69 C 5 -64 9 -60 15 -60 Z")},
            {'l',new Glyph(30,"M 25 -73 L 5 -73 L 5 0 L 25 0 Z")},
            {'m',new Glyph(94,"M 5 0 L 25 0 L 25 -32 C 25 -37 27 -39 31 -39 C 35 -39 38 -37 38 -32 L 38 0 L 57 0 L 57 -32 C 57 -37 59 -39 63 -39 C 67 -39 70 -37 70 -32 L 70 0 L 89 0 L 89 -37 C 89 -48 82 -55 72 -55 C 65 -55 57 -52 54 -42 C 51 -52 47 -55 40 -55 C 33 -55 27 -52 24 -43 L 23 -55 L 5 -55 Z")},
            {'n',new Glyph(65,"M 25 -31 C 25 -36 28 -39 33 -39 C 37 -39 40 -36 40 -31 L 40 0 L 60 0 L 60 -35 C 60 -47 52 -55 41 -55 C 32 -55 26 -50 24 -42 L 23 -55 L 5 -55 L 5 0 L 25 0 Z")},
            {'o',new Glyph(62,"M 31 1 C 49 1 59 -10 59 -27 C 59 -44 49 -55 31 -55 C 13 -55 3 -44 3 -27 C 3 -10 13 1 31 1 Z M 31 -14 C 26 -14 23 -19 23 -27 C 23 -36 26 -41 31 -41 C 36 -41 39 -36 39 -27 C 39 -19 36 -14 31 -14 Z")},
            {'r',new Glyph(43,"M 5 0 L 25 0 L 25 -28 C 25 -35 29 -39 35 -39 C 37 -39 40 -38 42 -38 L 42 -54 C 40 -55 39 -55 37 -55 C 31 -55 27 -52 25 -44 L 24 -44 L 24 -55 L 5 -55 Z")},
            {'s',new Glyph(59,"M 29 1 C 45 1 56 -6 56 -18 C 56 -26 51 -31 40 -33 L 29 -35 C 24 -35 23 -37 23 -39 C 23 -41 26 -42 29 -42 C 33 -42 36 -41 37 -37 L 54 -40 C 53 -49 43 -55 29 -55 C 13 -55 4 -49 4 -38 C 4 -29 9 -23 20 -21 L 30 -20 C 34 -19 36 -18 36 -16 C 36 -13 34 -12 30 -12 C 25 -12 22 -15 21 -19 L 3 -16 C 4 -6 15 1 29 1 Z")},
            {'t',new Glyph(40,"M 37 -55 L 28 -55 L 28 -68 L 8 -68 L 8 -55 L 1 -55 L 1 -40 L 8 -40 L 8 -16 C 8 -5 14 1 26 1 C 30 1 34 0 38 -1 L 36 -15 C 35 -15 32 -14 31 -14 C 29 -14 28 -15 28 -18 L 28 -40 L 37 -40 Z")},
            {'u',new Glyph(65,"M 24 1 C 33 1 39 -5 41 -12 L 42 0 L 60 0 L 60 -55 L 40 -55 L 40 -24 C 40 -19 37 -15 32 -15 C 27 -15 25 -19 25 -24 L 25 -55 L 5 -55 L 5 -20 C 5 -8 12 1 24 1 Z")},
            {'v',new Glyph(63,"M 20 0 L 43 0 L 63 -55 L 42 -55 L 35 -30 C 34 -25 33 -20 32 -14 C 31 -20 30 -25 28 -30 L 21 -55 L 1 -55 Z")},
            {'z',new Glyph(59,"M 6 0 L 53 0 L 53 -15 L 31 -15 L 53 -43 L 53 -55 L 6 -55 L 6 -40 L 29 -40 L 6 -11 Z")},
            {'ç',new Glyph(60,"M 24 20 L 32 20 C 40 20 44 18 44 12 C 44 7 40 4 34 4 L 34 1 C 48 0 56 -8 57 -20 L 39 -23 C 39 -17 36 -14 32 -14 C 26 -14 23 -18 23 -27 C 23 -36 26 -41 32 -41 C 36 -41 38 -38 39 -32 L 57 -35 C 56 -47 46 -55 31 -55 C 13 -55 3 -44 3 -27 C 3 -12 12 -1 27 1 L 26 8 L 31 8 C 34 8 35 9 35 11 C 35 13 34 14 31 14 L 24 14 Z")},
        };
        static void MonthlyArtwork(Graphics g,string value,bool title){
            int advance=value.Sum(ch=>MonthlyGlyphs[ch].Advance);
            float scale=Math.Min(title?2.32f:6.08f,(title?1160f:1400f)/advance);
            var saved=g.Save();
            try{
                g.TranslateTransform((title?960:980)-advance*scale/2,title?405:740+36.5f*scale);
                g.ScaleTransform(scale,scale);
                foreach(char ch in value){
                    var glyph=MonthlyGlyphs[ch];
                    Shape(g,glyph.Path,White);
                    g.TranslateTransform(glyph.Advance,0);
                }
            }finally{g.Restore(saved);}
        }
        // Physical wall coordinates, independent of Windows desktop coordinates.
        // One 1920x1266 composition, 12 equal 480x270 tiles and a wider panel above.
        public static Rectangle CampaignBounds(int panel){
            if(panel==1)return new Rectangle(576,0,768,432);
            int i=Array.IndexOf(Protocol.Panels,panel);
            if(i<0)throw new ArgumentOutOfRangeException("panel");
            return new Rectangle((i%4)*480,456+(i/4)*270,480,270);
        }
        public static void DrawCampaign(Graphics g,double seconds){
            double t=((seconds%24)+24)%24;
            g.SmoothingMode=SmoothingMode.AntiAlias;
            g.TextRenderingHint=System.Drawing.Text.TextRenderingHint.AntiAliasGridFit;
            using(var bg=new LinearGradientBrush(new Rectangle(0,0,1920,1266),Hex("#06170f"),Hex("#0e633c"),LinearGradientMode.Vertical))
                g.FillRectangle(bg,0,0,1920,1266);
            // Moving light ribbons share the same coordinates across display bezels.
            for(int j=0;j<3;j++){
                float dy=(float)(22*Math.Sin(t*Math.PI/6+j));
                using(var pen=new Pen(Color.FromArgb(35+j*12,110,255,178),3+j*2))
                    g.DrawBezier(pen,-120,1160+j*26+dy,580,880+j*42,1300,1400-j*40,2040,1040+j*30+dy);
            }
            // Deterministic particles: no per-screen random state or network traffic.
            for(int i=0;i<76;i++){
                float x=(float)((i*137.507+28*Math.Sin(t*Math.PI/12+i)+1920)%1920);
                float y=(float)((i*83.7+t*(i%3+1)*52.75)%1266);
                float radius=1.5f+i%4;
                using(var brush=new SolidBrush(Color.FromArgb(105+i%4*38,255,243,203)))
                    g.FillEllipse(brush,x-radius,y-radius,radius*2,radius*2);
            }
            // The original brand bitmap is already embedded in the player.
            float logoWidth=(float)(445+8*Math.Sin(t*Math.PI/6));
            float logoHeight=logoWidth*118/195;
            g.DrawImage(MonthlyLogoWhite,new RectangleF(960-logoWidth/2,183-logoHeight/2,logoWidth,logoHeight));
            Text(g,"CONECTANDO PESSOAS",960,354,30,Hex("#e8cd83"),true,690);
            Text(g,"FELIZ",480,591,156,White,true,850);
            Text(g,"NATAL",1440,591,156,White,true,850);
            using(var pen=new Pen(Hex("#e7c76e"),3)){g.DrawLine(pen,110,679,1810,679);}
            double phase=t<12?t: t-12;
            float fade=(float)Math.Min(1,Math.Min(phase,12-phase)/0.8);
            var greeting=Color.FromArgb((int)(255*fade),255,241,207);
            Text(g,t<12?"Que a união nos conecte":"Obrigado por fazer parte",480,850,53,greeting,true,860);
            Text(g,t<12?"a um novo ano de conquistas":"da nossa história!",1440,850,53,greeting,true,860);
            Text(g,"MEGA IP CONNECT",960,1045,53,White,true,1400);
            Text(g,"Boas festas • Boas conexões",960,1120,40,Hex("#e8cd83"),false,1460);
            // Gold stars on the outside edges.
            for(int i=0;i<4;i++){
                float x=i%2==0?100:1820,y=i<2?500:986;
                float r=(float)(23+5*Math.Sin(t*Math.PI/3+i));
                PointF[] points=new PointF[8];
                for(int j=0;j<8;j++){double a=j*Math.PI/4-Math.PI/2;float rr=j%2==0?r:r*.26f;points[j]=new PointF(x+rr*(float)Math.Cos(a),y+rr*(float)Math.Sin(a));}
                using(var brush=new SolidBrush(Hex("#f5d583")))g.FillPolygon(brush,points);
            }
        }
        static float LayerAlpha(SceneLayer l,double t,int loop){
            double start=l.@from??0,end=l.until??loop,fade=l.fade??0;
            if(t<start||t>=end)return 0;
            double a=fade>0?Math.Min(1,Math.Min(t-start,end-t)/fade):1;
            return (float)(a*a*(3-2*a)*(l.opacity??1));
        }
        public static void DrawScene(Graphics g,Scene scene,double seconds){
            if(scene==null){DrawCampaign(g,seconds);return;}
            double t=((seconds%scene.loop_seconds)+scene.loop_seconds)%scene.loop_seconds;
            g.Clear(Hex("#041b12"));
            g.SmoothingMode=SmoothingMode.AntiAlias;
            g.TextRenderingHint=System.Drawing.Text.TextRenderingHint.AntiAliasGridFit;
            foreach(var l in scene.layers){
                double cycles=Math.Max(1,Math.Round(scene.loop_seconds/Math.Max(.5,l.speed)));
                float pulse=l.motion=="pulse"?(float)(1+l.amount*Math.Sin(2*Math.PI*t/scene.loop_seconds*cycles)):1f;
                float alpha=LayerAlpha(l,t,scene.loop_seconds);
                if(alpha<=0)continue;
                Color color=Color.FromArgb((int)Math.Round(255*alpha),l.type=="logo"?White:Hex(l.color));
                float sway=l.motion=="sway"?(float)(l.amount*100*Math.Sin(2*Math.PI*t/scene.loop_seconds*cycles)):0;
                switch(l.type){
                    case "gradient":
                        using(var brush=new LinearGradientBrush(new Rectangle(0,0,1920,1266),color,Hex(l.color2),LinearGradientMode.Vertical))g.FillRectangle(brush,0,0,1920,1266);
                        break;
                    case "rect":Rect(g,l.x,l.y,l.w,l.h,color);break;
                    case "ellipse":
                        using(var brush=new SolidBrush(color))g.FillEllipse(brush,l.x+l.w*(1-pulse)/2,l.y+l.h*(1-pulse)/2,l.w*pulse,l.h*pulse);
                        break;
                    case "polygon":
                        var points=new PointF[l.points.Length/2];for(int i=0;i<points.Length;i++)points[i]=new PointF(l.points[i*2],l.points[i*2+1]);
                        using(var brush=new SolidBrush(color))g.FillPolygon(brush,points);break;
                    case "text":Text(g,l.text,l.x,l.y+sway,l.size*pulse,color,true,l.w,StringAlignment.Center,l.font=="serif"?"Georgia":"Arial");break;
                    case "logo":
                        using(var attrs=new System.Drawing.Imaging.ImageAttributes()){
                            var cm=new System.Drawing.Imaging.ColorMatrix();cm.Matrix33=alpha;attrs.SetColorMatrix(cm);
                            var logo=l.variant=="brand"?MonthlyLogo:MonthlyLogoWhite;
                            g.DrawImage(logo,Rectangle.Round(new RectangleF(l.x-l.w*pulse/2,l.y-l.h*pulse/2+sway,l.w*pulse,l.h*pulse)),0,0,logo.Width,logo.Height,GraphicsUnit.Pixel,attrs);
                        }break;
                    case "glow":
                        using(var path=new GraphicsPath()){
                            path.AddEllipse(l.x-l.w*pulse/2,l.y-l.h*pulse/2+sway,l.w*pulse,l.h*pulse);
                            using(var brush=new PathGradientBrush(path)){brush.CenterColor=color;brush.SurroundColors=new[]{Color.FromArgb(0,color)};g.FillPath(brush,path);}
                        }break;
                    case "ribbon":
                        using(var pen=new Pen(color,l.size)){
                            pen.StartCap=LineCap.Round;pen.EndCap=LineCap.Round;
                            g.DrawBezier(pen,l.points[0],l.points[1]+sway,l.points[2],l.points[3]+sway,l.points[4],l.points[5]-sway,l.points[6],l.points[7]+sway);
                        }break;
                    case "snow":
                        for(int i=0;i<l.count;i++){
                            double turns=Math.Max(1,Math.Round(Math.Max(1,l.speed)*scene.loop_seconds/1266.0))+(i%2);
                            float x=(float)((i*137.507+22*Math.Sin(t*2*Math.PI/scene.loop_seconds+i)+1920)%1920);
                            float y=(float)((i*83.7+t/scene.loop_seconds*1266*turns)%1266);
                            float r=l.size*(.35f+(i%4)*.22f);
                            using(var brush=new SolidBrush(Color.FromArgb((int)((95+i%4*40)*alpha),color)))g.FillEllipse(brush,x-r,y-r,2*r,2*r);
                        }break;
                    case "star":
                        var star=new PointF[8];for(int j=0;j<8;j++){double angle=j*Math.PI/4-Math.PI/2;float r=l.size*pulse*(j%2==0?1f:.25f);star[j]=new PointF(l.x+r*(float)Math.Cos(angle),l.y+r*(float)Math.Sin(angle));}
                        using(var brush=new SolidBrush(color))g.FillPolygon(brush,star);break;
                }
            }
        }
        public static void DrawCampaignSlice(Graphics g,Size size,Bitmap frame,int panel){
            if(size.Width<=0||size.Height<=0)return;
            Rectangle source=CampaignBounds(panel);
            g.InterpolationMode=InterpolationMode.Bilinear;
            g.DrawImage(frame,new Rectangle(Point.Empty,size),source,GraphicsUnit.Pixel);
        }
        static void EmptyMonthly(Graphics g){
            Rect(g,0,0,1920,1080,Color.Black);
            Shape(g,"M 999 80 C 840 70 720 179 686 307 C 679 330 680 351 687 360 C 711 369 850 395 892 382 C 902 377 897 365 903 340 C 913 305 943 274 976 272 C 1032 266 1060 311 1059 351 C 1061 413 1023 448 951 518 C 897 576 875 647 875 722 C 875 744 1041 745 1041 727 C 1041 655 1080 605 1135 550 C 1212 474 1260 416 1257 350 C 1259 205 1135 86 999 80 Z M 952 805 C 1015 805 1063 847 1063 902 C 1063 958 1014 999 952 999 C 891 999 843 959 843 902 C 843 847 890 805 952 805 Z",MonthlyRed);
            g.DrawImage(MonthlyLogo,new Rectangle(58,913,205,124));
        }
        static void Rocket(Graphics g,float x=1528,float y=220,float scale=1,bool consolidated=false){
            var state=g.Save();
            try{
                g.TranslateTransform(x,y);g.ScaleTransform(scale,scale);
            Shape(g,"M 283 16 C 274 4 256 9 235 13 C 187 20 157 44 122 85 C 77 80 47 108 23 137 C 15 149 28 157 41 150 C 54 143 64 140 74 140 L 74 154 C 49 164 28 183 17 202 L 34 198 C 16 220 7 243 6 265 C 19 272 44 263 61 253 L 58 266 C 83 255 106 237 120 206 L 135 209 C 132 224 121 241 118 247 C 115 257 125 263 134 257 C 170 233 193 203 195 167 C 247 132 278 82 287 34 C 289 26 287 20 283 16 Z",Hex("#101010"));
            Shape(g,"M 115 93 C 79 88 48 118 28 145 C 50 136 64 132 81 133 Z M 186 173 C 184 210 153 239 126 253 C 140 229 142 215 142 203 Z M 100 124 L 154 183 L 131 200 L 127 200 L 81 148 Z M 206 29 C 235 19 272 10 279 24 C 281 40 271 70 259 91 Z",Hex(consolidated?"#21dc7b":"#ff1929"));
            Shape(g,"M 86 158 C 67 162 48 174 32 188 L 57 188 C 31 207 15 234 13 261 C 36 264 60 245 77 230 L 71 251 C 94 234 110 217 117 193 Z",Hex("#ffdb3e"));
            Shape(g,"M 90 164 L 62 177 L 79 182 C 52 201 32 227 26 250 C 50 244 73 219 92 206 L 88 225 C 101 214 111 202 113 190 Z M 203 31 C 168 45 143 74 101 120 L 157 183 C 204 153 239 126 258 94 Z M 268 25 C 254 22 238 28 227 32 C 223 37 231 38 238 35 L 267 29 Z",Hex("#ffffff"));
            Shape(g,"M 187 71 C 203 71 217 84 217 100 C 217 116 204 129 188 129 C 172 129 159 116 159 100 C 159 84 172 71 187 71 Z M 153 119 C 160 119 165 124 165 131 C 165 138 160 142 153 142 C 146 142 142 138 142 131 C 142 124 147 119 153 119 Z M 90 155 L 104 141 L 106 144 L 92 158 Z M 102 169 L 118 153 L 120 156 L 104 172 Z M 113 181 L 129 167 L 131 170 L 115 184 Z M 119 190 L 136 181 L 138 184 L 121 193 Z",Hex("#101010"));
            Shape(g,"M 188 74 C 202 74 214 86 214 100 C 214 115 202 126 188 126 C 173 126 162 115 162 100 C 162 86 173 74 188 74 Z M 153 122 C 158 122 162 126 162 131 C 162 136 158 139 153 139 C 148 139 145 136 145 131 C 145 126 148 122 153 122 Z",Hex(consolidated?"#ff182f":"#21dc7b"));
            Shape(g,"M 174 89 C 180 77 194 76 204 86 C 208 92 205 94 201 91 C 192 84 182 85 176 91 Z",Hex("#ffffff"));
            }finally{g.Restore(state);}
        }
        static void Monthly(Graphics g,Data d,int i) {
            var m=d.months[i];
            if(!m.installed.HasValue){EmptyMonthly(g);return;}
            long balance=(long)m.installed.Value-(m.Cancel??0);
            Rect(g,0,0,1920,1080,MonthlyRed);
            Rect(g,0,0,1920,153,MonthlyYellow);
            string header="Inst. "+Fmt(m.installed)+" - Canc. "+Fmt(m.cancelled)+(m.additional.HasValue?" + Canc. "+Fmt(m.additional)+" = "+Fmt(m.Cancel):"")+" / Resultado "+Fmt(balance);
            Text(g,header,960,77,72,Color.Black,true,1830);
            MonthlyArtwork(g,MonthlyTitles[i],true);
            MonthlyArtwork(g,Fmt(m.installed),false);
            Rocket(g);
            g.DrawImage(MonthlyLogoWhite,new Rectangle(78,925,198,120));
        }
        // Colors sampled from the original screenshot, shared with the SVG renderer.
        static readonly Color ChartGreen=Hex("#1aa63b"), ChartRed=Hex("#ff182f"), ChartLightRed=Hex("#fe5759"), ChartGray=Hex("#dbd9dc"), ChartWhite=Color.White, SloganGreen=Hex("#15963e"), FooterGreen=Hex("#19c779");
        static void ColoredLine(Graphics g,string value,string pattern,Color highlight,float x,float y,float size,float max,RectangleF clip,bool boldHighlight=false){
            if(String.IsNullOrEmpty(value))return;
            var parts=new List<KeyValuePair<string,Color>>();
            int start=0;
            foreach(System.Text.RegularExpressions.Match match in System.Text.RegularExpressions.Regex.Matches(value,pattern)){
                var group=match.Groups[1];
                if(group.Index>start)parts.Add(new KeyValuePair<string,Color>(value.Substring(start,group.Index-start),White));
                parts.Add(new KeyValuePair<string,Color>(group.Value,highlight));
                start=group.Index+group.Length;
            }
            if(start<value.Length)parts.Add(new KeyValuePair<string,Color>(value.Substring(start),White));
            var saved=g.Save();
            try{
                g.SetClip(clip,CombineMode.Intersect);
                using(var format=new StringFormat(StringFormat.GenericTypographic)){
                    format.Alignment=StringAlignment.Near;format.LineAlignment=StringAlignment.Center;
                    format.FormatFlags|=StringFormatFlags.NoWrap|StringFormatFlags.MeasureTrailingSpaces;
                    Func<KeyValuePair<string,Color>,FontStyle> style=p=>boldHighlight&&p.Value!=White?FontStyle.Bold:FontStyle.Regular;
                    Func<float,float[]> widths=fontSize=>parts.Select(p=>{
                        using(var font=new Font("Arial",Math.Max(1,fontSize),style(p),GraphicsUnit.Pixel))
                            return g.MeasureString(p.Key,font,Int32.MaxValue,format).Width;
                    }).ToArray();
                    float total=widths(size).Sum();
                    if(total>max)size*=max/total;
                    var measured=widths(size);
                    float left=x-measured.Sum()/2;
                    for(int i=0;i<parts.Count;i++){
                        using(var font=new Font("Arial",Math.Max(1,size),style(parts[i]),GraphicsUnit.Pixel))
                        using(var brush=new SolidBrush(parts[i].Value))g.DrawString(parts[i].Key,font,brush,new PointF(left,y),format);
                        left+=measured[i];
                    }
                }
            }finally{g.Restore(saved);}
        }
        static void ChartLabel(Graphics g,float x,float y,string label,long? value,float width,float size){
            Text(g,label,x,y,size,ChartWhite,true,width);
            Text(g,Fmt(value),x,y+29,size+3,ChartWhite,true,width);
        }
        static void Indicator(Graphics g,float y,string label,long? value,Color color){
            Text(g,label,895,y,42,ChartWhite,false,470);
            using(var path=new GraphicsPath()){
                path.AddArc(717,y+27,69,69,90,180);
                path.AddArc(1004,y+27,69,69,270,180);
                path.CloseFigure();
                using(var brush=new SolidBrush(color))g.FillPath(brush,path);
            }
            Text(g,Fmt(value),895,y+61.5f,62,ChartWhite,true,326);
        }
        internal static long?[] AnnualMetrics(Data d){
            long? installed=Total(d.months.Select(m=>m.installed)),cancelled=Total(d.months.Select(m=>m.Cancel));
            long? remaining=d.goal.HasValue&&installed.HasValue?(long?)Math.Max(0,d.goal.Value-installed.Value):null;
            return new[]{installed,cancelled,remaining};
        }
        static void Consolidated(Graphics g,Data d) {
            Rect(g,0,0,1920,1080,Color.Black);
            ColoredLine(g,d.slogan,@"(?i)\b(MEGA(?:\s+IP)?)\b",SloganGreen,960,65,58,1800,new RectangleF(55,15,1810,105),true);
            var a=d.months[d.compare[0]-1];var b=d.months[d.compare[1]-1];
            string na=Names[d.compare[0]-1].ToUpper(Pt),nb=Names[d.compare[1]-1].ToUpper(Pt);
            string code=d.compare[0].ToString("D2",CultureInfo.InvariantCulture);
            long?[] monthly={a.installed,a.Cancel};
            Donut(g,384,526,175,monthly.All(v=>v.HasValue)?monthly:new long?[2],new[]{ChartGreen,ChartLightRed});
            ChartLabel(g,310,246,"CANCEL. "+code,a.Cancel,245,27);
            ChartLabel(g,460,785,"INST. "+code,a.installed,240,27);
            Indicator(g,390,"CANC. "+na,a.Cancel,ChartRed);
            Indicator(g,527,"INSTALADAS "+nb,b.installed,ChartGreen);
            var annual=AnnualMetrics(d);
            Donut(g,1487,517,176,annual.All(v=>v.HasValue)?annual:new long?[3],new[]{ChartGreen,ChartRed,ChartGray});
            ChartLabel(g,1817,498,"INSTALADAS",annual[0],172,23);
            ChartLabel(g,1405,774,"CANC.",annual[1],210,24);
            ChartLabel(g,1220,415,"FALTA",annual[2],76,23);
            ColoredLine(g,d.footer,@"-\s*(\d+)",FooterGreen,850,920,110,1120,new RectangleF(270,855,1160,145));
            Rocket(g,1450,838,.61f,true);
        }
    }
    sealed class PanelForm : Form {
        readonly int panel;readonly string identify;readonly Action quit;
        Snapshot data;bool offline=true;string signature="";bool allowClose;
        NativeTile campaignTile,previousTile;int accent=-1;float reveal=1;bool cinematic;
        public PanelForm(Screen screen,int panel,string identify,Action quit){
            this.panel=panel;this.identify=identify;this.quit=quit;
            FormBorderStyle=FormBorderStyle.None;StartPosition=FormStartPosition.Manual;
            AutoScaleMode=AutoScaleMode.None;ShowInTaskbar=false;TopMost=true;BackColor=Color.Black;KeyPreview=true;
            Bounds=screen.Bounds;Text="Mega IP - "+panel;
            // No double buffer or full-screen bitmap: GDI+ draws only on WM_PAINT.
            SetStyle(ControlStyles.UserPaint|ControlStyles.AllPaintingInWmPaint|ControlStyles.Opaque|ControlStyles.ResizeRedraw,true);
            KeyDown+=(sender,e)=>{if(e.KeyCode==Keys.Escape)quit();};
            FormClosing+=(sender,e)=>{if(!allowClose && e.CloseReason==CloseReason.UserClosing)e.Cancel=true;};
        }
        public int Panel {get{return panel;}}
        public void CloseForRebuild(){allowClose=true;Close();Dispose();}
        public void EnsurePlacement(Rectangle expected){
            // The OS can minimize or move a window without changing Screen.AllScreens.
            if(WindowState!=FormWindowState.Normal)WindowState=FormWindowState.Normal;
            if(Bounds!=expected)Bounds=expected;
            if(!Visible)Show();
        }
        protected override void OnPaintBackground(PaintEventArgs e){}
        // Set every form's immutable frame before any form is painted.
        public void SetMedia(NativeTile tile,NativeTile previous,float progress,int tick,bool cinematicMode=false){
            var oldTile=campaignTile;
            bool changed=tile!=campaignTile||previous!=previousTile;
            float old=reveal;int oldTick=accent;bool oldMode=cinematic;
            campaignTile=tile;previousTile=previous;reveal=progress;accent=tick;cinematic=cinematicMode;
            if(changed||old>progress){
                if(progress==0&&previous==oldTile&&old>=1){var strip=WallMotion.Dirty(ClientSize,panel,oldTick,oldMode);if(strip.Width>0&&strip.Height>0)Invalidate(strip);return;}
                if(progress==1&&old==1&&tile==oldTile)return;
                Invalidate();return;
            }
            if(progress!=old){
                int feather=Math.Max(8,ClientSize.Height/45);
                int a=Math.Max(0,(int)(ClientSize.Height*old)-feather),b=Math.Min(ClientSize.Height,(int)(ClientSize.Height*progress)+feather);
                if(b>a)Invalidate(new Rectangle(0,a,ClientSize.Width,b-a));
            }else if((tick!=oldTick||cinematic!=oldMode)&&tile!=null&&progress>=1){
                var before=WallMotion.Dirty(ClientSize,panel,oldTick,oldMode);var after=WallMotion.Dirty(ClientSize,panel,tick,cinematic);
                if(before.Width>0&&before.Height>0)Invalidate(before);if(after.Width>0&&after.Height>0)Invalidate(after);
            }
        }
        void PaintMedia(Graphics g,NativeTile tile,Rectangle clip){
            if(clip.Width<=0||clip.Height<=0)return;
            var saved=g.Save();
            try{
                g.SetClip(clip,System.Drawing.Drawing2D.CombineMode.Intersect);
                if(tile==null)Art.Draw(g,ClientSize,data,panel,offline,identify);
                else tile.Paint(g,ClientSize,clip);
            }finally{g.Restore(saved);}
        }
        protected override void OnPaint(PaintEventArgs e){
            int y=(int)(ClientSize.Height*reveal);
            if(reveal<=0)PaintMedia(e.Graphics,previousTile,e.ClipRectangle);
            else if(reveal>=1)PaintMedia(e.Graphics,campaignTile,e.ClipRectangle);
            else{
                // Ease and feather the moving edge; only this small band needs alpha blending.
                int feather=Math.Max(8,ClientSize.Height/45),a=Math.Max(0,y-feather),b=Math.Min(ClientSize.Height,y+feather);
                var top=Rectangle.Intersect(e.ClipRectangle,new Rectangle(0,0,ClientSize.Width,a));
                var bottom=Rectangle.Intersect(e.ClipRectangle,new Rectangle(0,b,ClientSize.Width,ClientSize.Height-b));
                PaintMedia(e.Graphics,campaignTile,top);PaintMedia(e.Graphics,previousTile,bottom);
                for(int j=0;j<8;j++){
                    int sy=a+(b-a)*j/8,ey=a+(b-a)*(j+1)/8;
                    var strip=Rectangle.Intersect(e.ClipRectangle,new Rectangle(0,sy,ClientSize.Width,ey-sy));
                    if(strip.Width<=0||strip.Height<=0)continue;
                    float alpha=1-(j+.5f)/8;
                    if(campaignTile!=null){PaintMedia(e.Graphics,previousTile,strip);campaignTile.PaintAlpha(e.Graphics,ClientSize,strip,alpha);}
                    else{PaintMedia(e.Graphics,null,strip);if(previousTile!=null)previousTile.PaintAlpha(e.Graphics,ClientSize,strip,1-alpha);}
                }
            }
            if(campaignTile!=null&&reveal>=1&&e.ClipRectangle.IntersectsWith(WallMotion.Region(ClientSize,panel,cinematic)))WallMotion.Draw(e.Graphics,ClientSize,panel,accent,cinematic);
        }
        public void Apply(Snapshot next,bool disconnected){
            string sig=Protocol.Signature(next,panel);
            data=next;
            if(sig!=signature || disconnected!=offline){signature=sig;offline=disconnected;if(campaignTile==null&&reveal>=1)Invalidate();}
        }
    }
    sealed class Wall : ApplicationContext {
        readonly Config config;readonly bool identify;readonly string cachePath;
        readonly Dictionary<string,PanelForm> forms=new Dictionary<string,PanelForm>();
        readonly Timer timer=new Timer();readonly BackgroundWorker worker=new BackgroundWorker();
        readonly Timer animation=new Timer{Interval=50};
        readonly BackgroundWorker mediaWorker=new BackgroundWorker();
        readonly BackgroundWorker diagnosticsWorker=new BackgroundWorker();
        readonly LoadGovernor governor=new LoadGovernor();readonly WallMeter meter=new WallMeter();
        DateTime nextDiagnostics=DateTime.UtcNow.AddSeconds(5);bool lowMemory;
        MediaPack mediaPack;TileBatch prepared,shown,retiring;
        readonly System.Diagnostics.Stopwatch motionClock=new System.Diagnostics.Stopwatch();
        readonly System.Diagnostics.Stopwatch wipeClock=new System.Diagnostics.Stopwatch();
        long campaignStart;double startOffset;float reveal=1;int lastAccent=-1;
        long lastMotionStamp;
        DateTime retryMedia=DateTime.MinValue;
        bool campaignDisplayed,leaving;
        int[] mediaPanels;
        readonly BackgroundWorker updateWorker=new BackgroundWorker();
        DateTime nextUpdate=DateTime.UtcNow.AddSeconds(30);
        readonly bool allowUpdates;Action ready;
        readonly Func<string,string> fetch;
        Snapshot state;string raw;string cachedRaw;bool offline=true;bool closing;string topology=null;
        bool reportedNetwork=false;
        readonly Action<Snapshot,bool> onPoll;
        public Wall(Config config,bool identify,string cachePath,Func<string,string> fetch=null,Action<Snapshot,bool> onPoll=null,bool allowUpdates=false,Action ready=null){
            this.config=config;this.identify=identify;this.cachePath=cachePath;this.fetch=fetch??Protocol.Fetch;this.onPoll=onPoll;
            this.allowUpdates=allowUpdates;this.ready=ready;
            mediaPanels=identify?new int[0]:config.monitors.Values.Distinct().ToArray();
            lowMemory=meter.Available>=0&&meter.Available<256;
            diagnosticsWorker.DoWork+=(s,e)=>{try{WallMeter.Send(config.server,(WallReport)e.Argument);}catch{}};
            mediaWorker.DoWork+=(s,e)=>{
                var watch=System.Diagnostics.Stopwatch.StartNew();
                var request=(Tuple<MediaInfo,int,MediaPack>)e.Argument;
                var pack=request.Item3;
                if(pack==null||pack.Hash!=request.Item1.sha256)pack=MediaPack.Fetch(config.server,request.Item1);
                var batch=pack.Decode(request.Item2,mediaPanels);
                e.Result=new Tuple<MediaPack,TileBatch,double>(pack,batch,watch.Elapsed.TotalMilliseconds);
            };
            mediaWorker.RunWorkerCompleted+=(s,e)=>{
                if(e.Error!=null){if(!closing){Log.Write("Campanha: "+e.Error.Message);retryMedia=DateTime.UtcNow.AddSeconds(30);}return;}
                var result=(Tuple<MediaPack,TileBatch,double>)e.Result;
                if(closing){result.Item2.Dispose();return;}
                meter.DecodeMs=result.Item3;
                if(lowMemory){result.Item2.Dispose();return;}
                mediaPack=result.Item1;if(prepared!=null)prepared.Dispose();prepared=result.Item2;
                UpdateCampaign();
            };
            updateWorker.DoWork+=(s,e)=>e.Result=Updater.Check(config.server);
            updateWorker.RunWorkerCompleted+=(s,e)=>{
                if(closing||offline||e.Error!=null||CampaignRunning())return;
                string hash=e.Result as string;
                if(hash!=null&&Updater.Begin(hash))Quit();
            };
            if(!identify){raw=Protocol.LoadCache(cachePath,config.server);cachedRaw=raw;if(raw!=null)state=Protocol.Decode(raw);}
            RefreshScreens();
            worker.DoWork+=(s,e)=>{
                var next=this.fetch(config.server);
                // Avoid JSON parsing, disk writes and per-panel signatures on identical responses.
                Snapshot snapshot=next==raw?null:Protocol.Decode(next);
                if(next!=cachedRaw)try{Protocol.SaveCache(cachePath,config.server,next);cachedRaw=next;}catch(Exception ex){Log.Write("Cache: "+ex.GetType().Name);}
                e.Result=new Tuple<string,Snapshot>(next,snapshot);
            };
            worker.RunWorkerCompleted+=(s,e)=>{
                if(closing)return;
                bool wasOffline=offline,changed=false;
                if(e.Error!=null){
                    offline=true;
                    if(!reportedNetwork||!wasOffline)Log.Write("Servidor indisponível: "+e.Error.GetType().Name);
                }else{
                    var result=(Tuple<string,Snapshot>)e.Result;
                    if(result.Item2!=null){raw=result.Item1;state=result.Item2;changed=true;}
                    offline=false;
                    if(!reportedNetwork||wasOffline)Log.Write("Servidor conectado.");
                }
                reportedNetwork=true;
                if(changed||offline!=wasOffline)foreach(var f in forms.Values)f.Apply(state,offline);
                UpdateCampaign();
                if(this.onPoll!=null)this.onPoll(state,offline);
            };
            // First tick runs after Application.Run installs the WinForms message loop.
            // Explicit UI context also covers startup with no matched monitor.
            timer.Interval=100;
            timer.Tick+=(s,e)=>{
                timer.Interval=identify?2000:config.interval_seconds*1000;
                RefreshScreens();Poll();
                if(!identify&&DateTime.UtcNow>=nextDiagnostics)ReportPerformance();
                if(this.ready!=null){var signal=this.ready;this.ready=null;signal();}
                if(this.allowUpdates&&!offline&&!CampaignRunning()&&DateTime.UtcNow>=nextUpdate&&!updateWorker.IsBusy){
                    nextUpdate=DateTime.UtcNow.AddMinutes(5);updateWorker.RunWorkerAsync();
                }
            };
            animation.Tick+=(s,e)=>UpdateCampaign();
            timer.Start();
        }
        void ReportPerformance(){
            nextDiagnostics=DateTime.UtcNow.AddSeconds(10);meter.Sample();governor.Pressure(meter.Cpu,meter.Available);
            if(meter.Available>=0){if(meter.Available<256)lowMemory=true;else if(meter.Available>=384)lowMemory=false;}
            var r=meter.Report();r.configured=config.monitors.Count;r.connected=forms.Count;r.panels=forms.Values.Select(f=>f.Panel).OrderBy(p=>p).ToArray();
            r.pixels=forms.Values.Sum(f=>(long)f.ClientSize.Width*f.ClientSize.Height);r.mode=offline?"offline":lowMemory?"protected":leaving?"transition":campaignDisplayed?"campaign":"indicators";
            r.target_fps=campaignDisplayed?governor.Fps:0;r.phase=shown==null?-1:shown.Phase;r.low_memory=lowMemory;
            if(!diagnosticsWorker.IsBusy)diagnosticsWorker.RunWorkerAsync(r);
            if(lowMemory&&prepared!=null){prepared.Dispose();prepared=null;}
        }
        bool CampaignRunning(){return campaignDisplayed||leaving;}
        MediaInfo FindMedia(string id){
            MediaInfo info;
            return state!=null&&id!=null&&state.campaign_media!=null&&state.campaign_media.TryGetValue(id,out info)&&info.Valid()?info:null;
        }
        void Prepare(MediaInfo info,int phase){
            if(info==null||closing||lowMemory||mediaWorker.IsBusy||DateTime.UtcNow<retryMedia||prepared!=null&&prepared.Matches(info.sha256,phase))return;
            if(prepared!=null){prepared.Dispose();prepared=null;}
            mediaWorker.RunWorkerAsync(new Tuple<MediaInfo,int,MediaPack>(info,phase,mediaPack));
        }
        [DllImport("dwmapi.dll")] static extern int DwmFlush();
        bool ChristmasMotion {get{return state!=null&&state.campaign!=null&&state.campaign.kind=="christmas";}}
        void Present(TileBatch current,TileBatch previous,float progress,int tick){
            var watch=System.Diagnostics.Stopwatch.StartNew();
            // Paint all windows from the same immutable phase, then commit the
            // complete batch before the next timer tick. No queued mutable bitmap.
            foreach(var f in forms.Values)f.SetMedia(current==null?null:current.Tile(f.Panel),previous==null?null:previous.Tile(f.Panel),progress,tick,ChristmasMotion);
            foreach(var f in forms.Values)if(!f.IsDisposed)f.Update();
            if(tick<0&&(progress==0||progress==1))try{DwmFlush();}catch{}
            double ms=watch.Elapsed.TotalMilliseconds;meter.Record(ms);
            // Measure work duration plus missed scheduling deadlines in steady effects.
            long stamp=System.Diagnostics.Stopwatch.GetTimestamp();double pressure=ms;
            if(tick>=0&&lastMotionStamp!=0&&governor.Fps>0){double gap=1000.0*(stamp-lastMotionStamp)/System.Diagnostics.Stopwatch.Frequency;pressure=Math.Max(pressure,gap-1000.0/governor.Fps);}
            lastMotionStamp=tick>=0?stamp:0;governor.Observe(pressure);
        }
        void FinishWipe(){
            reveal=1;wipeClock.Reset();
            if(retiring!=null){
                foreach(var f in forms.Values)f.SetMedia(shown==null?null:shown.Tile(f.Panel),null,1,-1,ChristmasMotion);
                retiring.Dispose();retiring=null;
            }
            if(leaving){leaving=false;campaignDisplayed=false;motionClock.Reset();campaignStart=0;lastAccent=-1;}
        }
        void StartWipe(TileBatch next,bool exit){
            if(retiring!=null)retiring.Dispose();
            retiring=shown;shown=next;reveal=0;wipeClock.Restart();leaving=exit;campaignDisplayed=!exit;
            if(!governor.Wipe){Present(shown,retiring,1,-1);FinishWipe();}
            else Present(shown,retiring,0,-1);
        }
        void UpdateCampaign(){
            if(closing){
                animation.Stop();
                foreach(var f in forms.Values)f.SetMedia(null,null,1,-1);
                foreach(var batch in new[]{shown,retiring,prepared})if(batch!=null)batch.Dispose();
                shown=retiring=prepared=null;return;
            }
            if(identify)return;
            double now=Campaign.Now();
            var c=state==null?null:state.campaign;
            // Unknown or unavailable media falls back to the commercial panels.
            var info=c!=null&&c.started_at>0&&c.ends_at>now&&c.started_at<=now&&!offline&&!lowMemory?FindMedia(c.kind):null;
            if(info==null){
                if(campaignDisplayed&&!leaving){
                    // End the current shot first; then reveal the live indicators.
                    if(reveal<1){Present(shown,retiring,1,-1);FinishWipe();}
                    StartWipe(null,true);
                }
                if(leaving){
                    reveal=!governor.Wipe?1:WallMotion.Ease(wipeClock.Elapsed.TotalSeconds);
                    Present(null,retiring,reveal,-1);
                    if(reveal>=1)FinishWipe();
                }
                if(leaving){if(!animation.Enabled)animation.Start();return;}
                animation.Stop();
                if(lowMemory){mediaPack=null;if(prepared!=null){prepared.Dispose();prepared=null;}}
                if(!offline&&state!=null&&!lowMemory)Prepare(FindMedia(state.campaign_prefetch),0);
                return;
            }
            if(campaignStart!=c.started_at){
                meter.Sample();governor.NewCampaign(meter.Cpu,meter.Available);
                campaignStart=c.started_at;startOffset=Math.Max(0,now-c.started_at);motionClock.Restart();
            }
            double elapsed=startOffset+motionClock.Elapsed.TotalSeconds;
            int phase=info.Phase(elapsed);
            if(leaving){
                reveal=!governor.Wipe?1:WallMotion.Ease(wipeClock.Elapsed.TotalSeconds);
                Present(null,retiring,reveal,-1);if(reveal>=1){FinishWipe();campaignStart=c.started_at;startOffset=Math.Max(0,now-c.started_at);motionClock.Restart();}
                if(!animation.Enabled)animation.Start();return;
            }
            if(reveal<1){
                reveal=!governor.Wipe?1:WallMotion.Ease(wipeClock.Elapsed.TotalSeconds);
                Present(shown,retiring,reveal,-1);
                if(reveal>=1)FinishWipe();
            }else if(shown==null||!shown.Matches(info.sha256,phase)){
                if(prepared!=null&&prepared.Matches(info.sha256,phase)){
                    var next=prepared;prepared=null;StartWipe(next,false);
                }else{
                    Prepare(info,phase);
                    if(shown!=null)UpdateAccent(elapsed);
                }
            }else{
                UpdateAccent(elapsed);
                if(info.starts.Length>1)Prepare(info,(phase+1)%info.starts.Length);
            }
            animation.Interval=governor.Fps==0?200:Math.Max(50,1000/governor.Fps);
            if(!animation.Enabled)animation.Start();
        }
        void UpdateAccent(double elapsed){
            int fps=governor.Fps;int tick=fps==0?-1:WallMotion.Tick(Math.Floor(elapsed*fps)/fps);
            if(tick!=lastAccent){lastAccent=tick;Present(shown,null,1,tick);}
        }
        void Poll(){if(!identify && !worker.IsBusy && !closing)worker.RunWorkerAsync();}
        void RefreshScreens(){
            var screens=Screen.AllScreens;
            string signature=String.Join("|",screens.OrderBy(s=>s.DeviceName).Select(s=>s.DeviceName+":"+s.Bounds.ToString()).ToArray());
            bool changed=signature!=topology;
            if(changed){
                topology=signature;
                Log.Write("Topologia: "+signature);
            }
            // Preserve existing windows whose monitor and bounds are unchanged.
            var live=screens.ToDictionary(s=>s.DeviceName);
            foreach(var name in forms.Keys.ToArray()){
                Screen screen;
                if(!live.TryGetValue(name,out screen)||forms[name].IsDisposed){
                    if(!forms[name].IsDisposed)forms[name].CloseForRebuild();forms.Remove(name);
                }else forms[name].EnsurePlacement(screen.Bounds);
            }
            foreach(var screen in screens){
                if(forms.ContainsKey(screen.DeviceName))continue;
                int panel=0;
                if(!identify && !config.monitors.TryGetValue(screen.DeviceName,out panel))continue;
                var f=new PanelForm(screen,panel,identify?screen.DeviceName:null,Quit);
                if(!identify)f.Apply(state,offline);
                f.SetMedia(shown==null?null:shown.Tile(panel),retiring==null?null:retiring.Tile(panel),reveal,lastAccent,ChristmasMotion);
                forms.Add(screen.DeviceName,f);f.Show();f.Bounds=screen.Bounds;
            }
            if(changed&&!identify){
                var missing=config.monitors.Keys.Where(name=>!forms.ContainsKey(name)).ToArray();
                if(missing.Length>0)Log.Write("Saídas mapeadas ausentes: "+String.Join(", ",missing));
            }
        }
        internal PanelForm TestWindow(string name){return forms[name];}
        internal int TestPhase {get{return shown==null?-1:shown.Phase;}}
        public void Quit(){
            if(closing)return;closing=true;timer.Stop();timer.Dispose();UpdateCampaign();animation.Dispose();
            foreach(var f in forms.Values)f.CloseForRebuild();forms.Clear();ExitThread();
        }
    }
    static class Program {
        [DllImport("kernel32.dll")]static extern uint SetThreadExecutionState(uint flags);
        const uint ES_CONTINUOUS=0x80000000, ES_SYSTEM_REQUIRED=1, ES_DISPLAY_REQUIRED=2;
        [DllImport("user32.dll")]static extern bool SetProcessDPIAware();
        [DllImport("shcore.dll")]static extern int SetProcessDpiAwareness(int value);
        static void Dpi(){try{if(SetProcessDpiAwareness(2)==0)return;}catch{}try{SetProcessDPIAware();}catch{}}
        static void SelfTest(){
            Updater.SelfTest();LoadGovernor.SelfTest();
            using(var source=new Bitmap(64,64))using(var sg=Graphics.FromImage(source))using(var dest=new Bitmap(64,64))using(var dg=Graphics.FromImage(dest)){
                sg.Clear(Color.Red);using(var blue=new SolidBrush(Color.Blue))sg.FillRectangle(blue,0,0,64,32);sg.Flush();
                using(var tile=new NativeTile(source,64,64)){
                    dg.Clear(Color.Green);tile.Paint(dg,dest.Size,new Rectangle(0,0,64,32));dg.Flush();
                    if(dest.GetPixel(20,20).ToArgb()!=Color.Blue.ToArgb()||dest.GetPixel(20,50).ToArgb()!=Color.Green.ToArgb())throw new Exception("Native tile clip or orientation");
                    tile.Paint(dg,dest.Size,new Rectangle(0,32,64,32));dg.Flush();
                    if(dest.GetPixel(20,50).ToArgb()!=Color.Red.ToArgb())throw new Exception("Native tile bottom");
                }
            }
            var mediaTest=new MediaInfo{sha256=new string('a',64),size=100,loop_seconds=28,starts=new[]{0,6,19}};
            if(!mediaTest.Valid()||mediaTest.Phase(0)!=0||mediaTest.Phase(6)!=1||mediaTest.Phase(19)!=2||mediaTest.Phase(28)!=0||WallMotion.Tick(1)!=20)throw new Exception("Media clock");
            if(WallMotion.Ease(0)!=0||WallMotion.Ease(.675)<.499f||WallMotion.Ease(.675)>.501f||WallMotion.Ease(2)!=1)throw new Exception("Transition easing");
            var strip=WallMotion.Dirty(new Size(1920,1080),4,25);if(strip.Height>34||strip.Width>1920)throw new Exception("Invalid dirty strip");
            foreach(int panel in new[]{4,6,5,12,3,13}){
                var area=WallMotion.Region(new Size(1920,1080),panel,true);
                if(area.IsEmpty||area.Width*area.Height>1920*1080*.08||area!=WallMotion.Dirty(new Size(1920,1080),panel,25,true))throw new Exception("Christmas motion exceeded pixel budget");
                using(var bitmap=new Bitmap(1920,1080))using(var graphics=Graphics.FromImage(bitmap))WallMotion.Draw(graphics,bitmap.Size,panel,25,true);
            }
            var months=Enumerable.Range(1,12).Select(i=>new Month{installed=i*100,cancelled=10,additional=2}).ToArray();
            var snap=new Snapshot{version=1,data=new Data{year=2026,goal=15000,slogan="MEGA IP",footer="12 -10",compare=new[]{9,10},months=months},
                mapping=Protocol.Panels.Select((p,i)=>new{p,i}).ToDictionary(x=>x.p.ToString(),x=>x.i+1)};
            var decoded=Protocol.Decode(Protocol.Json(snap));
            if(decoded.data.months[0].Cancel!=12 || decoded.mapping["4"]!=1)throw new Exception("Invalid state");
            string before=Protocol.Signature(decoded,4),other=Protocol.Signature(decoded,8),annual=Protocol.Signature(decoded,1);
            decoded.data.months[0].installed=896;
            if(before==Protocol.Signature(decoded,4)||other!=Protocol.Signature(decoded,8)||annual==Protocol.Signature(decoded,1))throw new Exception("Invalid redraw");
            var temp=Path.Combine(Path.GetTempPath(),"megaip-"+Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(temp);
            try{
                string p=Path.Combine(temp,"cache.json"),json=Protocol.Json(snap);
                Protocol.SaveCache(p,"http://localhost",json);Protocol.SaveCache(p,"http://localhost",json);
                if(Protocol.LoadCache(p,"http://localhost")!=json||Protocol.LoadCache(p,"http://other")!=null)throw new Exception("Invalid cache");
            }finally{Directory.Delete(temp,true);}
            for(int p=1;p<=13;p++)using(var bitmap=new Bitmap(p==1?3840:1920,p==1?2160:1080))using(var g=Graphics.FromImage(bitmap)){
                Art.Draw(g,bitmap.Size,decoded,p,false,null);
                if(p!=1&&bitmap.GetPixel(10,10).ToArgb()!=ColorTranslator.FromHtml("#fec430").ToArgb())throw new Exception("Invalid frame");
            }
            using(var bitmap=new Bitmap(1920,1080))using(var g=Graphics.FromImage(bitmap)){
                decoded.data.months[0].installed=null;
                Art.Draw(g,bitmap.Size,decoded,4,false,null);
                if(bitmap.GetPixel(10,10).ToArgb()!=Color.Black.ToArgb()||bitmap.GetPixel(950,900).ToArgb()!=ColorTranslator.FromHtml("#ff1929").ToArgb())throw new Exception("Invalid empty month artwork");
                Art.Draw(g,bitmap.Size,null,4,false,null);
                if(bitmap.GetPixel(950,900).ToArgb()!=ColorTranslator.FromHtml("#ff1929").ToArgb())throw new Exception("Invalid unpublished artwork");
                decoded.data.published=new Dictionary<string,bool>{{"1",false},{"4",false}};
                decoded=Protocol.Decode(Protocol.Json(decoded));
                foreach(int hidden in new[]{1,4}){
                    Art.Draw(g,bitmap.Size,decoded,hidden,false,null);
                    if(bitmap.GetPixel(950,900).ToArgb()!=ColorTranslator.FromHtml("#ff1929").ToArgb()||Protocol.Signature(decoded,hidden)!="hidden")throw new Exception("Invalid hidden panel");
                }
                if(!Protocol.Visible(decoded.data,8))throw new Exception("Unrelated visibility changed");
                decoded.data.published["4"]=true;
                decoded.data.months[0].installed=0;
                Art.Draw(g,bitmap.Size,decoded,4,false,null);
                if(bitmap.GetPixel(10,10).ToArgb()!=ColorTranslator.FromHtml("#fec430").ToArgb()||bitmap.GetPixel(10,200).ToArgb()!=ColorTranslator.FromHtml("#ff1929").ToArgb())throw new Exception("Zero must be published as a value");
            }
            // Reference annual composition: cancellations remain visible even when the gross goal is met.
            var example=new Data{goal=14400,compare=new[]{11,10},slogan="EU SOU MEGA, SOU MEGA IP",footer="12 -11, 12 -11, 12 -11",
                months=Enumerable.Range(0,12).Select(i=>new Month()).ToArray()};
            example.months[10]=new Month{installed=7998,cancelled=1878};
            var metrics=Art.AnnualMetrics(example);
            if(metrics[0]!=7998||metrics[1]!=1878||metrics[2]!=6402)throw new Exception("Invalid annual metrics");
            example.goal=7998;
            if(Art.AnnualMetrics(example)[2]!=0)throw new Exception("Invalid completed gross goal");
            example.goal=null;
            if(Art.AnnualMetrics(example)[2]!=null)throw new Exception("Undefined goal must stay unknown");
            example.goal=14400;example.months[10].cancelled=57;example.months[10].installed=600;example.months[9].installed=7398;example.months[9].cancelled=1821;
            using(var bitmap=new Bitmap(1920,1080))using(var g=Graphics.FromImage(bitmap)){
                var reference=new Snapshot{data=example};
                Art.Draw(g,bitmap.Size,reference,1,false,null);
                if(bitmap.GetPixel(10,10).ToArgb()!=Color.Black.ToArgb())throw new Exception("Reference background");
                if(bitmap.GetPixel(559,526).ToArgb()!=ColorTranslator.FromHtml("#1aa63b").ToArgb())throw new Exception("Monthly installation sector");
                if(bitmap.GetPixel(384,526).ToArgb()!=Color.Black.ToArgb())throw new Exception("Reference center must be empty");
                if(bitmap.GetPixel(750,451).ToArgb()!=ColorTranslator.FromHtml("#ff182f").ToArgb())throw new Exception("Cancellation indicator");
                if(bitmap.GetPixel(1487,693).ToArgb()!=ColorTranslator.FromHtml("#ff182f").ToArgb())throw new Exception("Annual cancellation sector");
                if(bitmap.GetPixel(1311,517).ToArgb()!=ColorTranslator.FromHtml("#dbd9dc").ToArgb())throw new Exception("Annual remaining sector");
                example.footer=new string('9',100);Art.Draw(g,bitmap.Size,reference,1,false,null);
                for(int yy=860;yy<1000;yy+=3)for(int xx=1430;xx<1450;xx++)if(bitmap.GetPixel(xx,yy).ToArgb()!=Color.Black.ToArgb())throw new Exception("Footer leaked into rocket spacing");
            }
            var dynamicScene=new Scene{version=1,loop_seconds=24,layers=new[]{new SceneLayer{type="gradient",color="#041b12",color2="#0a4931"},new SceneLayer{type="text",text="Future event",x=720,y=566,size=80,w=440,color="#f7d477"},new SceneLayer{type="logo",x=960,y=190,w=500,h=300}}};
            if(!dynamicScene.Valid())throw new Exception("Scene validation");
            using(var canvas=new Bitmap(1920,1266))using(var graphics=Graphics.FromImage(canvas)){
                Art.DrawScene(graphics,dynamicScene,3);
                if(canvas.GetPixel(100,500).ToArgb()==Color.Black.ToArgb())throw new Exception("Dynamic scene blank");
            }
            dynamicScene.layers[0].color="bad";if(dynamicScene.Valid())throw new Exception("Invalid scene color");
            var campaign=new Campaign{kind="christmas",started_at=100,ends_at=160};
            if(!campaign.Active(100)||campaign.Active(160)||campaign.Active(99))throw new Exception("Campaign expiry");
            if(Art.CampaignBounds(1)!=new Rectangle(576,0,768,432)||Art.CampaignBounds(4)!=new Rectangle(0,456,480,270)||Art.CampaignBounds(13)!=new Rectangle(1440,996,480,270))throw new Exception("Physical wall mapping");
            using(var frame=new Bitmap(1920,1266))using(var g=Graphics.FromImage(frame)){
                Art.DrawCampaign(g,6);
                for(int p=1;p<=13;p++)using(var tile=new Bitmap(480,270))using(var tg=Graphics.FromImage(tile)){
                    Art.DrawCampaignSlice(tg,tile.Size,frame,p);
                    if(tile.GetPixel(20,20).ToArgb()==Color.Black.ToArgb())throw new Exception("Campaign blank tile "+p);
                }
            }
            try {Protocol.Decode("{}");throw new Exception("Accepted invalid snapshot");}catch(InvalidDataException){}
        }
        static int LoopTest(bool withWindow){
            var dir=Path.Combine(Path.GetTempPath(),"megaip-loop-"+Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(dir);
            string cache=Path.Combine(dir,"state.json");
            var snapshot=new Snapshot{version=1,data=new Data{year=2026,goal=15000,slogan="MEGA",footer="",compare=new[]{9,10},
                months=Enumerable.Range(1,12).Select(i=>new Month{installed=i}).ToArray()},
                mapping=Protocol.Panels.Select((x,i)=>new{x,i}).ToDictionary(x=>x.x.ToString(),x=>x.i+1)};
            string first=Protocol.Json(snapshot);snapshot.data.months[0].installed=896;snapshot.version=2;string last=Protocol.Json(snapshot);
            int calls=0,seen=0,exit=1,ui=System.Threading.Thread.CurrentThread.ManagedThreadId;
            var primary=Screen.PrimaryScreen;
            string display=withWindow?primary.DeviceName:"absent-display";
            var config=new Config{server="http://localhost",interval_seconds=1,monitors=new Dictionary<string,int>{{display,4}}};
            Wall wall=null;
            using(var watchdog=new Timer{Interval=12000}){
                try{
                    wall=new Wall(config,false,cache,_=>{
                        if(System.Threading.Thread.CurrentThread.ManagedThreadId==ui)throw new Exception("Network on UI");
                        int n=System.Threading.Interlocked.Increment(ref calls);
                        if(n==2)throw new IOException("test disconnect");
                        return n==1?first:last;
                    },(s,offline)=>{
                        try{
                            seen++;
                            if(System.Threading.Thread.CurrentThread.ManagedThreadId!=ui)throw new Exception("Callback not on UI");
                            if(seen==1){
                                if(offline||s.version!=1)throw new Exception("Initial poll");
                                if(withWindow){
                                    var form=wall.TestWindow(display);
                                    form.Close();
                                    if(form.IsDisposed)throw new Exception("Accidental close");
                                    form.Location=new Point(primary.Bounds.X+30,primary.Bounds.Y+30);
                                    form.WindowState=FormWindowState.Minimized;
                                }
                            }
                            if(seen==2){
                                if(!offline||s.version!=1)throw new Exception("Offline fallback");
                                if(withWindow){
                                    var form=wall.TestWindow(display);
                                    if(form.IsDisposed||form.WindowState!=FormWindowState.Normal||form.Bounds!=primary.Bounds||!form.Visible)
                                        throw new Exception("Window not restored");
                                }
                            }
                            if(seen==3&&(offline||s.version!=2||s.data.months[0].installed!=896))throw new Exception("Reconnect");
                            if(seen==4){
                                if(offline||s.version!=2||Protocol.LoadCache(cache,config.server)!=last)throw new Exception("Unchanged poll");
                                exit=0;wall.Quit();
                            }
                        }catch{wall.Quit();}
                    });
                    watchdog.Tick+=(s,e)=>wall.Quit();watchdog.Start();Application.Run(wall);
                    return exit;
                }finally{watchdog.Stop();Directory.Delete(dir,true);}
            }
        }
        [STAThread]static int Main(string[] args){
            if(args.Length==3&&args[0]=="--apply-update"){int parent;if(!Int32.TryParse(args[1],out parent)||parent<=0)return 1;return Updater.Apply(parent,args[2]);}
            if(args.Contains("--update-probe")){try{Protocol.LoadConfig(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"player.json"));Updater.SelfTest();return 0;}catch{return 1;}}
            if(args.Contains("--self-test")){try{SelfTest();return 0;}catch(Exception e){Console.Error.WriteLine(e);return 1;}}
            if(args.Contains("--media-loop-test")){
                Dpi();Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
                System.Threading.SynchronizationContext.SetSynchronizationContext(new WindowsFormsSynchronizationContext());
                string server=args[Array.IndexOf(args,"--media-loop-test")+1];
                string dir=Path.Combine(Path.GetTempPath(),"megaip-media-"+Guid.NewGuid().ToString("N"));Directory.CreateDirectory(dir);
                try{
                    var cfg=new Config{server=server,interval_seconds=1,monitors=new Dictionary<string,int>{{Screen.PrimaryScreen.DeviceName,4}}};
                    var wall=new Wall(cfg,false,Path.Combine(dir,"cache.json"));
                    var phases=new HashSet<int>();int exit=1;
                    using(var check=new Timer{Interval=100})using(var timeout=new Timer{Interval=23000}){
                        check.Tick+=(s,e)=>{if(wall.TestPhase>=0)phases.Add(wall.TestPhase);if(phases.Count>=2){exit=0;wall.Quit();}};
                        timeout.Tick+=(s,e)=>wall.Quit();check.Start();timeout.Start();Application.Run(wall);
                    }return exit;
                }finally{Directory.Delete(dir,true);}
            }
            if(args.Contains("--probe-diagnostics")){
                try{int i=Array.IndexOf(args,"--probe-diagnostics");var meter=new WallMeter();var report=meter.Report();report.configured=13;report.connected=0;report.panels=new int[0];report.mode="indicators";report.phase=-1;WallMeter.Send(args[i+1],report);return 0;}catch{return 1;}
            }
            if(args.Contains("--stress-wall")){
                try{
                    int i=Array.IndexOf(args,"--stress-wall");string url=args[i+1];var snap=Protocol.Decode(Protocol.Fetch(url));
                    var info=snap.campaign_media["christmas"];var pack=MediaPack.Fetch(url,info);
                    int[] all=Enumerable.Range(1,13).ToArray();
                    var watch=System.Diagnostics.Stopwatch.StartNew();double decode;
                    using(var first=pack.Decode(0,all))using(var second=pack.Decode(Math.Min(1,info.starts.Length-1),all))
                    using(var destination=new Bitmap(3840,2160,System.Drawing.Imaging.PixelFormat.Format32bppRgb))
                    using(var g=Graphics.FromImage(destination)){
                        decode=watch.Elapsed.TotalMilliseconds;watch.Restart();
                        for(int frame=0;frame<60;frame++){
                            for(int p=1;p<=13;p++){
                                var tile=(frame<30?first:second).Tile(p);
                                var size=tile.Size;
                                var clip=frame%30==0?new Rectangle(Point.Empty,size):WallMotion.Dirty(size,p,WallMotion.Tick(frame/20.0));
                                tile.Paint(g,size,clip);
                                if(frame%30!=0&&clip.Width>0&&clip.Height>0)WallMotion.Draw(g,size,p,WallMotion.Tick(frame/20.0));
                            }
                        }
                        g.Flush(System.Drawing.Drawing2D.FlushIntention.Sync);
                        var report=new {panels=13,pixels=33177600,frames=60,decode_ms=decode,render_ms=watch.Elapsed.TotalMilliseconds,blits=NativeTile.Blits,fallbacks=NativeTile.Fallbacks};
                        File.WriteAllText(args[i+2],Protocol.Json(report),Encoding.UTF8);
                        if(NativeTile.Blits+NativeTile.Fallbacks==0)return 1;
                    }return 0;
                }catch(Exception e){Console.Error.WriteLine(e);return 1;}
            }
            if(args.Contains("--probe-media")){
                try{
                    int i=Array.IndexOf(args,"--probe-media");string url=args[i+1];var snapshot=Protocol.Decode(Protocol.Fetch(url));
                    var info=snapshot.campaign_media["christmas"];var pack=MediaPack.Fetch(url,info);
                    for(int phase=0;phase<info.starts.Length;phase++)using(var batch=pack.Decode(phase,Enumerable.Range(1,13).ToArray())){
                        for(int p=1;p<=13;p++){var tile=batch.Tile(p);if(tile.Width!=(p==1?3840:1920)||tile.Height!=(p==1?2160:1080))return 1;}
                    }return 0;
                }catch(Exception e){Console.Error.WriteLine(e);return 1;}
            }
            if(args.Contains("--probe-campaign")){
                try{
                    int i=Array.IndexOf(args,"--probe-campaign");var snapshot=Protocol.Decode(Protocol.Fetch(args[i+1]));
                    if(snapshot.campaign==null||snapshot.campaign.scene==null||!snapshot.campaign.scene.Valid())return 1;
                    using(var bitmap=new Bitmap(1920,1266))using(var graphics=Graphics.FromImage(bitmap)){Art.DrawScene(graphics,snapshot.campaign.scene,6);return bitmap.GetPixel(100,500).ToArgb()!=Color.Black.ToArgb()?0:1;}
                }catch{return 1;}
            }
            if(args.Contains("--probe-state")){
                try{
                    int i=Array.IndexOf(args,"--probe-state");
                    var snapshot=Protocol.Decode(Protocol.Fetch(args[i+1]));
                    return snapshot.data.months[0].installed==896 && snapshot.mapping["4"]==1 ? 0:1;
                }catch(Exception e){Console.Error.WriteLine(e);return 1;}
            }
            Dpi();Application.SetUnhandledExceptionMode(UnhandledExceptionMode.ThrowException);Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
            System.Threading.SynchronizationContext.SetSynchronizationContext(new WindowsFormsSynchronizationContext());
            if(args.Contains("--loop-test")){try{return LoopTest(false)==0?LoopTest(true):1;}catch(Exception e){Console.Error.WriteLine(e);return 1;}}
            bool identify=args.Contains("--identify");
            bool owner;using(var mutex=new System.Threading.Mutex(true,@"Local\MegaIP.NativeWall",out owner)){
                if(!owner)return 0;
                try{
                    string path=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"player.json");
                    int index=Array.IndexOf(args,"--config");if(index>=0){if(index+1>=args.Length)throw new ArgumentException("Informe o arquivo de configuração.");path=Path.GetFullPath(args[index+1]);}
                    Config config=identify?null:Protocol.LoadConfig(path);
                    string cache=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"MegaIP","state.json");
                    Log.Write("Player iniciado"+(identify?" (identificação).":"."));
                    // UI exceptions should not silently leave one or more monitors frozen.
                    bool awake=!identify && (config.keep_display_awake??true);
                    if(awake&&SetThreadExecutionState(ES_CONTINUOUS|ES_SYSTEM_REQUIRED|ES_DISPLAY_REQUIRED)==0)
                        Log.Write("Windows recusou a solicitação para manter as telas ativas.");
                    Action ready=null;
                    if(args.Length==2&&args[0]=="--update-ready")ready=()=>Updater.Ready(args[1]);
                    try{Application.Run(new Wall(config,identify,cache,allowUpdates:!identify&&index<0&&(config.auto_update??true),ready:ready));return 0;}
                    finally{if(awake)SetThreadExecutionState(ES_CONTINUOUS);}
                }catch(Exception e){Log.Write("Falha fatal: "+e.GetType().Name+" "+e.Message);MessageBox.Show(e.Message,"Painel Mega IP",MessageBoxButtons.OK,MessageBoxIcon.Error);return 1;}
            }
        }
    }
}

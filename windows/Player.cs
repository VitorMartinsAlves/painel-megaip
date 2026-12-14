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
    }
    public sealed class Snapshot {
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
        public static string Signature(Snapshot s,int panel) {
            if(s==null) return "";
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
        static void Text(Graphics g,string value,float x,float y,float size,Color color,bool bold=true,float max=1800,StringAlignment align=StringAlignment.Center){
            if(String.IsNullOrEmpty(value))return;
            using(var format=new StringFormat(StringFormat.GenericTypographic)){
                format.Alignment=align;format.LineAlignment=StringAlignment.Center;format.FormatFlags|=StringFormatFlags.NoWrap;
                var style=bold?FontStyle.Bold:FontStyle.Regular;
                using(var measure=new Font("Arial",size,style,GraphicsUnit.Pixel)){
                    float width=g.MeasureString(value,measure,Int32.MaxValue,format).Width;
                    if(width>max)size*=max/width;
                }
                using(var font=new Font("Arial",Math.Max(1,size),style,GraphicsUnit.Pixel))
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
            g.Clear(Color.Black);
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
                } else if(panel==1) Consolidated(g,s.data); else Monthly(g,s.data,s.mapping[panel.ToString(CultureInfo.InvariantCulture)]-1);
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
        static void Heavy(Graphics g,string value,float cx,float y,float height,float width){
            using(var p=new GraphicsPath()){
                using(var font=new Font("Arial Black",100,FontStyle.Regular,GraphicsUnit.Pixel)){
                    var style=font.FontFamily.IsStyleAvailable(FontStyle.Regular)?FontStyle.Regular:FontStyle.Bold;
                    p.AddString(value,font.FontFamily,(int)style,100,PointF.Empty,StringFormat.GenericTypographic);
                }
                var b=p.GetBounds();
                if(b.Width<=0||b.Height<=0)return;
                using(var matrix=new Matrix(width/b.Width,0,0,height/b.Height,cx-width/2-b.X*width/b.Width,y-b.Y*height/b.Height))p.Transform(matrix);
                using(var brush=new SolidBrush(White))g.FillPath(brush,p);
            }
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
            Heavy(g,Names[i],945,245,195,Math.Min(Names[i].Length*143,1400));
            string value=Fmt(m.installed);
            Heavy(g,value,945,512,465,Math.Min(value.Length*422,1470));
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
        public void CloseForRebuild(){allowClose=true;Close();Dispose();}
        public void EnsurePlacement(Rectangle expected){
            // The OS can minimize or move a window without changing Screen.AllScreens.
            if(WindowState!=FormWindowState.Normal)WindowState=FormWindowState.Normal;
            if(Bounds!=expected)Bounds=expected;
            if(!Visible)Show();
        }
        protected override void OnPaintBackground(PaintEventArgs e){}
        protected override void OnPaint(PaintEventArgs e){Art.Draw(e.Graphics,ClientSize,data,panel,offline,identify);}
        public void Apply(Snapshot next,bool disconnected){
            string sig=Protocol.Signature(next,panel);
            if(sig!=signature || disconnected!=offline){signature=sig;offline=disconnected;data=next;Invalidate();}
        }
    }
    sealed class Wall : ApplicationContext {
        readonly Config config;readonly bool identify;readonly string cachePath;
        readonly Dictionary<string,PanelForm> forms=new Dictionary<string,PanelForm>();
        readonly Timer timer=new Timer();readonly BackgroundWorker worker=new BackgroundWorker();
        readonly Func<string,string> fetch;
        Snapshot state;string raw;string cachedRaw;bool offline=true;bool closing;string topology=null;
        bool reportedNetwork=false;
        readonly Action<Snapshot,bool> onPoll;
        public Wall(Config config,bool identify,string cachePath,Func<string,string> fetch=null,Action<Snapshot,bool> onPoll=null){
            this.config=config;this.identify=identify;this.cachePath=cachePath;this.fetch=fetch??Protocol.Fetch;this.onPoll=onPoll;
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
                if(this.onPoll!=null)this.onPoll(state,offline);
            };
            // First tick runs after Application.Run installs the WinForms message loop.
            // Explicit UI context also covers startup with no matched monitor.
            timer.Interval=100;
            timer.Tick+=(s,e)=>{
                timer.Interval=identify?2000:config.interval_seconds*1000;
                RefreshScreens();Poll();
            };
            timer.Start();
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
                forms.Add(screen.DeviceName,f);f.Show();f.Bounds=screen.Bounds;
            }
            if(changed&&!identify){
                var missing=config.monitors.Keys.Where(name=>!forms.ContainsKey(name)).ToArray();
                if(missing.Length>0)Log.Write("Saídas mapeadas ausentes: "+String.Join(", ",missing));
            }
        }
        internal PanelForm TestWindow(string name){return forms[name];}
        public void Quit(){
            if(closing)return;closing=true;timer.Stop();timer.Dispose();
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
            if(args.Contains("--self-test")){try{SelfTest();return 0;}catch(Exception e){Console.Error.WriteLine(e);return 1;}}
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
                    try{Application.Run(new Wall(config,identify,cache));return 0;}
                    finally{if(awake)SetThreadExecutionState(ES_CONTINUOUS);}
                }catch(Exception e){Log.Write("Falha fatal: "+e.GetType().Name+" "+e.Message);MessageBox.Show(e.Message,"Painel Mega IP",MessageBoxButtons.OK,MessageBoxIcon.Error);return 1;}
            }
        }
    }
}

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
    }
    public sealed class Cached {
        public string server {get;set;}
        public string json {get;set;}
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
            float width=95; var bounds=new RectangleF(x-r,y-r,r*2,r*2);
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
                    Text(g,"MEGA IP",960,435,180,Green);Text(g,"Aguardando dados do servidor",960,625,65,White);
                } else if(panel==1) Consolidated(g,s.data); else Monthly(g,s.data,s.mapping[panel.ToString(CultureInfo.InvariantCulture)]-1);
                if(offline && identify==null) {
                    Rect(g,1270,1024,650,56,Hex("#ad5900"));
                    Text(g,s==null?"SEM CONEXÃO":"SEM CONEXÃO · Últimos dados disponíveis",1595,1052,26,White);
                }
            } finally {g.Restore(state);}
        }
        static void Monthly(Graphics g,Data d,int i) {
            var m=d.months[i];long? balance=m.installed.HasValue?(long?)m.installed.Value-(m.Cancel??0):null;
            Rect(g,0,0,1920,1080,m.installed.HasValue?Hex("#e51c36"):Hex("#101411"));
            Rect(g,0,0,1920,108,Hex("#f8d34b"));
            Text(g,"INST. "+Fmt(m.installed)+"   |   CANC. "+Fmt(m.cancelled)+"   |   ADIC. "+Fmt(m.additional)+"   |   SALDO "+Fmt(balance),960,54,48,Hex("#1c211a"));
            Text(g,Names[i].ToUpper(Pt),960,250,124,White);
            Text(g,Fmt(m.installed),960,555,m.installed.HasValue?420:300,m.installed.HasValue?White:Green);
            Text(g,m.installed.HasValue?"INSTALAÇÕES":"AGUARDANDO RESULTADO",960,825,70,White);
            Text(g,"MEGA IP",68,1005,40,White,true,400,StringAlignment.Near);
            Text(g,d.year.ToString(),1850,1005,40,White,true,400,StringAlignment.Far);
        }
        static void Consolidated(Graphics g,Data d) {
            Rect(g,0,0,1920,1080,Dark);
            Text(g,d.slogan,960,90,54,White);
            Text(g,"INDICADORES COMERCIAIS  •  "+d.year,960,160,29,Green);
            var a=d.months[d.compare[0]-1];var b=d.months[d.compare[1]-1];
            string na=Names[d.compare[0]-1].ToUpper(Pt),nb=Names[d.compare[1]-1].ToUpper(Pt);
            string[] labels={"INST. "+na,"CANC. "+na,"INST. "+nb,"CANC. "+nb};
            long?[] values={a.installed,a.Cancel,b.installed,b.Cancel};
            Color[] colors={Hex("#20da75"),Hex("#ff304f"),Hex("#169f41"),Hex("#ff6470")};
            Text(g,"COMPARATIVO MENSAL",355,244,36,White);
            Donut(g,355,485,180,values,colors);Text(g,"2 MESES",355,485,40,White);
            for(int i=0;i<4;i++){
                int y=285+i*132;Text(g,labels[i],960,y,37,White,true,500);
                Rect(g,740,y+35,440,74,colors[i]);Text(g,Fmt(values[i]),960,y+72,60,White,true,420);
                int ly=750+i*46;Rect(g,120,ly-12,25,25,colors[i]);Text(g,labels[i],165,ly,26,White,true,280,StringAlignment.Near);
                Text(g,Fmt(values[i]),595,ly,32,White,true,145,StringAlignment.Far);
            }
            long? installed=Total(d.months.Select(m=>m.installed)),cancelled=Total(d.months.Select(m=>m.Cancel));
            long? remaining=d.goal.HasValue&&installed.HasValue?(long?)Math.Max(0,d.goal.Value-installed.Value):null;
            Color[] annualColors={Hex("#169f41"),Hex("#ff304f"),Hex("#d2d6d2")};
            string[] annualLabels={"INSTALAÇÕES","CANCELAMENTOS","FALTA PARA META"};
            long?[] annualValues={installed,cancelled,remaining};
            Text(g,"ACUMULADO ANUAL",1565,244,36,White);
            Donut(g,1565,485,180,new[]{installed,remaining},new[]{annualColors[0],annualColors[2]});
            Text(g,d.goal.HasValue?Fmt(d.goal):"SEM META",1565,465,49,White,true,260);
            Text(g,"META BRUTA",1565,520,27,Hex("#b9c8bc"));
            for(int i=0;i<3;i++){
                int y=750+i*53;Rect(g,1300,y-12,25,25,annualColors[i]);
                Text(g,annualLabels[i],1345,y,27,White,true,305,StringAlignment.Near);
                Text(g,Fmt(annualValues[i]),1810,y,36,White,true,155,StringAlignment.Far);
            }
            Text(g,d.footer,960,1000,64,Green,true,1400);Text(g,"MEGA IP",48,1035,40,Green,true,260,StringAlignment.Near);
        }
    }
    sealed class PanelForm : Form {
        readonly int panel;readonly string identify;readonly Action quit;
        Snapshot data;bool offline=true;string signature="";
        public PanelForm(Screen screen,int panel,string identify,Action quit){
            this.panel=panel;this.identify=identify;this.quit=quit;
            FormBorderStyle=FormBorderStyle.None;StartPosition=FormStartPosition.Manual;
            AutoScaleMode=AutoScaleMode.None;ShowInTaskbar=false;TopMost=true;BackColor=Color.Black;KeyPreview=true;
            Bounds=screen.Bounds;Text="Mega IP - "+panel;
            // No double buffer or full-screen bitmap: GDI+ draws only on WM_PAINT.
            SetStyle(ControlStyles.UserPaint|ControlStyles.AllPaintingInWmPaint|ControlStyles.Opaque,true);
            KeyDown+=(sender,e)=>{if(e.KeyCode==Keys.Escape)quit();};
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
        Snapshot state;string raw;bool offline=true;bool closing;string topology="";
        public Wall(Config config,bool identify,string cachePath){
            this.config=config;this.identify=identify;this.cachePath=cachePath;
            if(!identify){raw=Protocol.LoadCache(cachePath,config.server);if(raw!=null)state=Protocol.Decode(raw);}
            RefreshScreens();
            worker.DoWork+=(s,e)=>{
                var next=Protocol.Fetch(config.server);var snapshot=Protocol.Decode(next);
                if(next!=raw)try{Protocol.SaveCache(cachePath,config.server,next);}catch{}
                e.Result=new Tuple<string,Snapshot>(next,snapshot);
            };
            worker.RunWorkerCompleted+=(s,e)=>{
                if(closing)return;
                if(e.Error!=null){offline=true;}else{var result=(Tuple<string,Snapshot>)e.Result;raw=result.Item1;state=result.Item2;offline=false;}
                foreach(var f in forms.Values)f.Apply(state,offline);
            };
            timer.Interval=identify?2000:config.interval_seconds*1000;
            timer.Tick+=(s,e)=>{RefreshScreens();Poll();};
            timer.Start();Poll();
        }
        void Poll(){if(!identify && !worker.IsBusy && !closing)worker.RunWorkerAsync();}
        void RefreshScreens(){
            var screens=Screen.AllScreens;
            string signature=String.Join("|",screens.OrderBy(s=>s.DeviceName).Select(s=>s.DeviceName+":"+s.Bounds.ToString()).ToArray());
            if(signature==topology)return;
            topology=signature;
            foreach(var f in forms.Values){f.Close();f.Dispose();}
            forms.Clear();
            foreach(var screen in screens){
                int panel=0;
                if(!identify && !config.monitors.TryGetValue(screen.DeviceName,out panel))continue;
                var f=new PanelForm(screen,panel,identify?screen.DeviceName:null,Quit);
                if(!identify)f.Apply(state,offline);
                forms.Add(screen.DeviceName,f);f.Show();f.Bounds=screen.Bounds;
            }
        }
        void Quit(){
            if(closing)return;closing=true;timer.Stop();timer.Dispose();
            foreach(var f in forms.Values){f.Close();f.Dispose();}forms.Clear();ExitThread();
        }
    }
    static class Program {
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
                if(p!=1&&bitmap.GetPixel(10,10).ToArgb()!=ColorTranslator.FromHtml("#f8d34b").ToArgb())throw new Exception("Invalid frame");
            }
            try {Protocol.Decode("{}");throw new Exception("Accepted invalid snapshot");}catch(InvalidDataException){}
        }
        [STAThread]static int Main(string[] args){
            if(args.Contains("--self-test")){try{SelfTest();return 0;}catch(Exception e){Console.Error.WriteLine(e);return 1;}}
            Dpi();Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
            bool identify=args.Contains("--identify");
            bool owner;using(var mutex=new System.Threading.Mutex(true,@"Local\MegaIP.NativeWall",out owner)){
                if(!owner)return 0;
                try{
                    string path=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"player.json");
                    int index=Array.IndexOf(args,"--config");if(index>=0){if(index+1>=args.Length)throw new ArgumentException("Informe o arquivo de configuração.");path=Path.GetFullPath(args[index+1]);}
                    Config config=identify?null:Protocol.LoadConfig(path);
                    string cache=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"MegaIP","state.json");
                    if(!identify && !Screen.AllScreens.Any(s=>config.monitors.ContainsKey(s.DeviceName)))throw new InvalidDataException("Nenhuma saída corresponde à configuração. Execute o modo Identify.");
                    Application.Run(new Wall(config,identify,cache));return 0;
                }catch(Exception e){MessageBox.Show(e.Message,"Painel Mega IP",MessageBoxButtons.OK,MessageBoxIcon.Error);return 1;}
            }
        }
    }
}

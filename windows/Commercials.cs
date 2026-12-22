using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Net;
using System.Security.Cryptography;
using System.Globalization;
using System.Reflection;
using System.Text.RegularExpressions;

namespace MegaIP {
    public sealed class Commercial {
        public string id {get;set;}
        public string title {get;set;}
        public string profile {get;set;}
        public string sha256 {get;set;}
        public int size {get;set;}
        public int duration {get;set;}
        public bool loop {get;set;}
        public long loop_anchor {get;set;}
        public long started_at {get;set;}
        public long ends_at {get;set;}
        public static double Now(){return (DateTime.UtcNow-new DateTime(1970,1,1,0,0,0,DateTimeKind.Utc)).TotalSeconds;}
        public bool Valid(bool standalone=false){
            return id!=null&&Regex.IsMatch(id,@"\A[0-9a-f]{32}\z")&&sha256!=null&&Regex.IsMatch(sha256,@"\A[0-9a-f]{64}\z")
                &&size>0&&size<480*1024*1024&&duration>=1&&duration<=1800&&started_at>0&&ends_at-started_at==duration;
        }
        public string Key {get{return id+(loop?":loop:"+loop_anchor:":"+started_at);}}
    }
    public sealed class CommercialManifest {
        public Commercial active {get;set;}
        public Commercial next {get;set;}
        public Commercial[] queue {get;set;}
    }
    // The native renderer is embedded in the existing self-updating executable.
    sealed class CommercialScreen {
        public readonly int Panel;
        public readonly Rectangle Bounds;
        public CommercialScreen(int panel,Rectangle bounds){Panel=panel;Bounds=bounds;}
    }
    sealed class CommercialPlayer : IDisposable {
        readonly string server,cache;
        readonly bool standalone;
        readonly BackgroundWorker worker=new BackgroundWorker();
        readonly Dictionary<string,string> verified=new Dictionary<string,string>();
        Process child,retiring;
        DateTime lastSample=DateTime.MinValue,healthySince=DateTime.MinValue;
        bool warnedSlow;
        string executablePath;
        string running,failed,heartbeat;
        public bool Showing {get{return Running&&heartbeat!=null&&File.Exists(heartbeat);}}
        public double FrameRate {get;private set;}
        public int Presented {get;private set;}
        public int Skipped {get;private set;}
        public string LastResult {get;private set;}
        public long ChildRam {get{try{return child==null?0:child.WorkingSet64/1048576;}catch{return 0;}}}
        public int ChildPid {get{try{return child==null?0:child.Id;}catch{return 0;}}}
        string playingProfile,playingHash;
        int? sourceWidth,sourceHeight;
        double? submissionMean,submissionMax;
        public VideoPerformance Performance(){
            if(!Showing||LastResult!="playing")return null;
            return new VideoPerformance{profile=playingProfile,width=sourceWidth,height=sourceHeight,expected_fps=playingProfile==null?(int?)null:24,
                fps=FrameRate,frames=Presented,skipped=Skipped,submit_mean_ms=submissionMean,submit_max_ms=submissionMax};
        }

        DateTime launched,retry=DateTime.MinValue;
        long launchStart,repeatNotBefore;
        bool disposed;
        string desiredMedia;
        DateTime retryPlayback=DateTime.MinValue;
        int attempts;
        string attemptKey, lastBlockReason;
        public FleetReport Report(){return new FleetReport{state=LastResult??"unknown",media=desiredMedia,performance=Performance()};}
        public bool Running {get{return child!=null;}}
        public CommercialPlayer(string server,string output=null){
            this.server=server;standalone=output!=null;LastResult="idle";
            cache=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"MegaIP","commercials"+(output==null?"":("-"+output)));
            worker.DoWork+=(s,e)=>{var clip=(Commercial)e.Argument;e.Result=new KeyValuePair<string,string>(clip.sha256,Download(clip));};
            worker.RunWorkerCompleted+=(s,e)=>{
                if(disposed)return;
                if(e.Error!=null){LastResult="cache-error";Log.Write("Falha no cache do vídeo: "+e.Error.GetType().Name+" (0x"+e.Error.HResult.ToString("X8")+")","error","download");retry=DateTime.UtcNow.AddSeconds(10);return;}
                var result=(KeyValuePair<string,string>)e.Result;verified[result.Key]=result.Value;Log.Write("Vídeo verificado no cache: "+result.Key.Substring(0,12),"info","download");
            };
        }
        static string Hash(string path){using(var sha=SHA256.Create())using(var f=File.OpenRead(path))return BitConverter.ToString(sha.ComputeHash(f)).Replace("-","").ToLowerInvariant();}
        string Download(Commercial clip){
            Directory.CreateDirectory(cache);
            string path=Path.Combine(cache,clip.sha256+".mp4"),temp=path+".part";
            if(File.Exists(path)&&new FileInfo(path).Length==clip.size&&Hash(path)==clip.sha256){File.SetLastWriteTimeUtc(path,DateTime.UtcNow);return path;}
            try{
                var req=(HttpWebRequest)WebRequest.Create(server+"/api/commercials/media/"+clip.id+"/"+clip.sha256);
                req.Timeout=10000;req.ReadWriteTimeout=10000;req.Proxy=null;req.AllowAutoRedirect=false;
                using(var deadline=new System.Threading.Timer(_=>{try{req.Abort();}catch{}},null,600000,System.Threading.Timeout.Infinite))
                using(var response=(HttpWebResponse)req.GetResponse())
                using(var source=response.GetResponseStream())
                using(var output=File.Create(temp)){
                    if(response.StatusCode!=HttpStatusCode.OK||response.ContentLength!=clip.size)throw new IOException("Video length");
                    byte[] buffer=new byte[65536];int n;long total=0;
                    while((n=source.Read(buffer,0,buffer.Length))>0){
                        total+=n;if(total>clip.size)throw new IOException("Video too large");
                        output.Write(buffer,0,n);
                    }
                    if(total!=clip.size)throw new IOException("Incomplete video");
                }
                if(Hash(temp)!=clip.sha256)throw new IOException("Video checksum");
                if(File.Exists(path))File.Replace(temp,path,null);else File.Move(temp,path);
                // Keep recent files, with a bounded cache. A file currently
                // opened by the renderer cannot be removed; it will be pruned next time.
                var old=new DirectoryInfo(cache).GetFiles("*.mp4").OrderByDescending(f=>f.LastWriteTimeUtc).ToArray();
                long totalBytes=0;
                foreach(var f in old){totalBytes+=f.Length;if(totalBytes>1024L*1024*1024&&f.FullName!=path)try{f.Delete();}catch{}}
                return path;
            }finally{try{if(File.Exists(temp))File.Delete(temp);}catch{}}
        }
        bool RendererRetired(){
            if(retiring==null)return true;
            try{if(!retiring.HasExited)return false;}catch{}
            retiring.Dispose();retiring=null;return true;
        }
        internal static bool CanPrepareNext(bool standalone,bool playing,bool retiring){
            return standalone||(!playing&&!retiring);
        }
        void Prepare(Commercial c){
            if(c==null||!c.Valid(standalone)||disposed||worker.IsBusy||DateTime.UtcNow<retry||(!standalone&&(child!=null||!RendererRetired())))return;
            string path;
            if(verified.TryGetValue(c.sha256,out path)&&File.Exists(path))return;
            if(child==null)LastResult="downloading";
            Log.Write("Preparando vídeo "+c.id+"; bytes="+c.size,"info","download");
            worker.RunWorkerAsync(c);
        }
        public void Tick(CommercialManifest manifest,bool offline,CommercialScreen[] screens){
            if(disposed)return;
            bool retired=RendererRetired();
            double now=Commercial.Now();
            var active=manifest==null?null:manifest.active;
            var next=manifest==null?null:manifest.next;
            if(manifest!=null&&manifest.queue!=null){
                var clips=new[]{active,next}.Concat(manifest.queue).Where(c=>c!=null&&c.Valid(standalone)).OrderBy(c=>c.started_at).ToArray();
                active=clips.LastOrDefault(c=>c.started_at<=now&&now<c.ends_at);
                next=clips.FirstOrDefault(c=>c.started_at>now);
            }
            if(next!=null&&next.Valid(standalone)&&now<next.ends_at&&((active==null||!active.Valid(standalone)||active.ends_at<=now)&&next.started_at-now<=10||next.started_at<=now&&active!=null&&next.started_at>=active.started_at))active=next;
            {
                desiredMedia=active==null?null:active.id;
                var key=active==null?null:active.Key;
                if(key!=attemptKey){attemptKey=key;attempts=0;repeatNotBefore=0;retryPlayback=DateTime.MinValue;healthySince=DateTime.MinValue;Log.Write(active==null?"Nenhum vídeo ativo; aguardando programação.":"Programação: mídia "+(active.Valid(standalone)?active.id:"invalida")+"; loop="+active.loop+"; telas="+screens.Length+"; início="+active.started_at+"; fim="+active.ends_at,"info","schedule");}
                if(active==null&&child==null)LastResult=next==null?"no-program":"waiting";
                else if(active!=null&&!active.Valid(true))LastResult="invalid-media";
            }
            bool valid=!offline&&active!=null&&active.Valid(standalone)&&active.started_at-now<=10&&(now<active.ends_at||active.loop)&&screens.Length>0;
            string blockReason=offline?"offline/protecao":active==null?(next==null?"sem-programacao":"aguardando-horario"):!active.Valid(standalone)?"midia-invalida":screens.Length==0?"sem-telas":active.started_at-now>10?"aguardando-horario":!valid?"horario-expirado":null;
            if(blockReason!=lastBlockReason){
                lastBlockReason=blockReason;
                if(blockReason!=null)Log.Write("Reprodução não iniciada: "+blockReason,blockReason=="midia-invalida"||blockReason=="sem-telas"?"warn":"info","schedule");
            }
            if(child!=null){
                if(!valid||running!=active.Key||playingHash!=active.sha256){LastResult=offline?"interrupted":"finished";Stop();}
                else {
                    bool stalled=false;
                    try{
                        stalled=child.HasExited||
                            now>launchStart+5&&(DateTime.UtcNow-launched).TotalSeconds>8&&
                            (!File.Exists(heartbeat)||(DateTime.UtcNow-File.GetLastWriteTimeUtc(heartbeat)).TotalSeconds>5);
                    }catch{stalled=true;}
                    if(stalled){
                        LastResult=ExitStatus();
                        bool normalRepeat=!standalone&&active.loop&&LastResult=="finished";
                        if(normalRepeat){
                            // One-shot ended normally. Schedule the next cycle
                            // without treating normal EOF as a renderer failure.
                            repeatNotBefore=launchStart+active.duration;
                            failed=null;attempts=0;retryPlayback=DateTime.MinValue;
                            Log.Write("Ciclo concluído; próximo vídeo às "+repeatNotBefore+" (reprodução legada).","info","renderer");
                        }else{
                            failed=running;
                            attempts++;retryPlayback=DateTime.UtcNow.AddSeconds(attempts>=3?60:5);
                            string detail=RendererError();
                            Log.Write("Renderer encerrou: "+LastResult+"; mídia="+(active.Valid(standalone)?active.id:"invalida")+"; loop="+active.loop+"; quadros="+Presented+"; tentativa="+attempts+detail,LastResult=="finished"&&!active.loop?"info":"error","renderer");
                        }
                        Stop();
                    }
                    else if(Showing)ReadMetrics();
                }
            }
            if(offline)return;
            if(valid&&(standalone||!active.loop||WallLoopSlot(active,now,repeatNotBefore)<=now+10)&&(failed!=active.Key||(active.loop||attempts<3)&&DateTime.UtcNow>=retryPlayback)&&child==null&&retired&&RendererRetired()&&(standalone||!worker.IsBusy)){
                string path;
                if(verified.TryGetValue(active.sha256,out path)&&File.Exists(path)){
                    try{Start(active,path,screens);}catch(Exception e){failed=active.Key;attempts++;retryPlayback=DateTime.UtcNow.AddSeconds(attempts>=3?60:5);LastResult="launch-error";Stop();Log.Write("Falha ao iniciar vídeo "+active.id+": "+e.GetType().Name+" (0x"+e.HResult.ToString("X8")+")","error","renderer");}
                }else Prepare(active);
            }
            if(CanPrepareNext(standalone,child!=null,!RendererRetired())&&next!=null&&next.Valid(standalone)&&next.started_at-now<=180&&next.started_at>=now)Prepare(next);
        }
        // Derive the legacy one-shot slot even when a cached manifest is older
        // than one cycle, or the decoder finished just before the scheduled end.
        internal static long WallLoopSlot(Commercial clip,double now,long notBefore){
            long start=clip.started_at;
            if(now>=clip.ends_at)start+=(long)Math.Floor((now-start)/clip.duration)*clip.duration;
            return Math.Max(start,notBefore);
        }
        void Start(Commercial c,string path,CommercialScreen[] screens){
            long start=!standalone&&c.loop?WallLoopSlot(c,Commercial.Now(),repeatNotBefore):c.started_at;
            long end=start+c.duration;
            heartbeat=Path.Combine(cache,Guid.NewGuid().ToString("N")+".heartbeat");
            if(executablePath==null||!File.Exists(executablePath))executablePath=ExtractRenderer(cache);
            string executable=executablePath;
            var info=new ProcessStartInfo(executable){UseShellExecute=false,CreateNoWindow=true,WorkingDirectory=cache,ErrorDialog=false};
            info.EnvironmentVariables["MEGA_LOOP"]=standalone&&c.loop?"1":"0";
            info.EnvironmentVariables["MEGA_VIDEO"]=path;
            info.EnvironmentVariables["MEGA_HEARTBEAT"]=heartbeat;
            info.EnvironmentVariables["MEGA_PARENT"]=Process.GetCurrentProcess().Id.ToString();
            info.EnvironmentVariables["MEGA_START"]=start.ToString(CultureInfo.InvariantCulture);
            info.EnvironmentVariables["MEGA_END"]=end.ToString(CultureInfo.InvariantCulture);
            info.EnvironmentVariables["MEGA_SCREENS"]=String.Join(";",screens.Select(r=>String.Format(CultureInfo.InvariantCulture,"{0},{1},{2},{3},{4}",r.Panel,r.Bounds.X,r.Bounds.Y,r.Bounds.Width,r.Bounds.Height)).ToArray());
            child=Process.Start(info);
            if(child==null)throw new IOException("Cannot start media");
            running=c.Key;playingHash=c.sha256;playingProfile=c.profile=="1080p"||c.profile=="900p"||c.profile=="720p"?c.profile:null;sourceWidth=sourceHeight=null;submissionMean=submissionMax=null;launchStart=start;launched=DateTime.UtcNow;FrameRate=0;Presented=Skipped=0;LastResult="starting";lastSample=DateTime.MinValue;healthySince=DateTime.MinValue;warnedSlow=false;
            Log.Write("Renderer iniciado: mídia="+c.id+"; loop="+c.loop+"; telas="+screens.Length+(standalone?"":"; motor=legado-compartilhado; loop-nativo=False"),"info","renderer");
        }
        public void Stop(){
            if(child!=null){
                try{if(!child.HasExited)child.Kill();}catch{}
                // Kill is asynchronous. Do not create another D3D device while
                // the previous process is still releasing its GPU surfaces.
                retiring=child;child=null;
            }
            if(heartbeat!=null)try{File.Delete(heartbeat);File.Delete(heartbeat+".tmp");File.Delete(heartbeat+".error");}catch{}
            FrameRate=0;
            heartbeat=null;running=null;playingHash=null;playingProfile=null;sourceWidth=sourceHeight=null;submissionMean=submissionMax=null;
        }
        public void Dispose(){disposed=true;Stop();if(retiring!=null){try{if(!retiring.HasExited)retiring.Kill();}catch{}retiring.Dispose();retiring=null;}}
        internal static void SelfTest(){
            TestMetrics();
            if(CanPrepareNext(false,true,false)||CanPrepareNext(false,false,true)||!CanPrepareNext(false,false,false)||!CanPrepareNext(true,true,false))
                throw new Exception("Wall must not prefetch while GPU is active");
            TestRendererPackage();
            var c=new Commercial{id=new string('a',32),sha256=new string('b',64),size=100,duration=30,started_at=100,ends_at=130};
            if(!c.Valid())throw new Exception("Commercial validation");
            var normal=new Commercial{id=new string('a',32),sha256=new string('b',64),size=150*1024*1024,duration=128,started_at=100,ends_at=228};
            if(!normal.Valid()||!normal.Valid(true))throw new Exception("Normal media limit");
            normal.loop=true;normal.loop_anchor=100;if(normal.Key!=normal.id+":loop:100"||!normal.Valid())throw new Exception("Loop scope");
            if(WallLoopSlot(normal,99,0)!=100||WallLoopSlot(normal,228,0)!=228||
                WallLoopSlot(normal,480,0)!=356||WallLoopSlot(normal,227,228)!=228)
                throw new Exception("Wall legacy loop slot");
            normal.duration=1801;normal.ends_at=1901;if(normal.Valid(true))throw new Exception("Normal media duration");
            c.id="../file";if(c.Valid())throw new Exception("Commercial path");
            c.id=new string('a',32);c.ends_at=131;if(c.Valid())throw new Exception("Commercial timing");
        }
        static string ExtractRenderer(string directory){
            Directory.CreateDirectory(directory);
            using(var input=Assembly.GetExecutingAssembly().GetManifestResourceStream("MegaIP.VideoRenderer.exe")){
                if(input==null||input.Length<1024||input.Length>3*1024*1024)throw new InvalidDataException("Native video renderer missing");
                string hash;
                using(var sha=SHA256.Create())hash=BitConverter.ToString(sha.ComputeHash(input)).Replace("-","").ToLowerInvariant();
                string path=Path.Combine(directory,"renderer-"+hash+".exe");
                if(File.Exists(path)&&Hash(path)==hash)return path;
                string temp=path+".tmp";
                try{
                    input.Position=0;
                    using(var output=File.Create(temp))input.CopyTo(output);
                    if(Hash(temp)!=hash)throw new InvalidDataException("Renderer checksum");
                    if(File.Exists(path))File.Replace(temp,path,null);else File.Move(temp,path);
                    foreach(var old in Directory.GetFiles(directory,"renderer-*.exe"))if(old!=path)try{File.Delete(old);}catch{}
                    return path;
                }finally{if(File.Exists(temp))File.Delete(temp);}
            }
        }
        string RendererError(){
            try{if(heartbeat!=null){var f=new FileInfo(heartbeat+".error");if(f.Exists&&f.Length<=256)return "; "+File.ReadAllText(f.FullName);}}catch{}
            return "";
        }
        string ExitStatus(){try{return child!=null&&child.HasExited?(child.ExitCode==0?"finished":"exit-"+child.ExitCode.ToString("X8")):"watchdog";}catch{return "unknown";}}
        // Use the classic Framework overload explicitly. Mono's default runtime
        // exposes a newer Split(char, StringSplitOptions) which is absent on
        // Windows .NET Framework, even when the caller omits the optional argument.
        internal static bool TryMetrics(string raw,out int presented,out int skipped,out double fps){
            presented=0;skipped=0;fps=0;
            if(String.IsNullOrWhiteSpace(raw))return false;
            var fields=raw.Trim().Split(new char[]{' '},StringSplitOptions.RemoveEmptyEntries);
            return (fields.Length==3||fields.Length==7)&&Int32.TryParse(fields[0],out presented)&&Int32.TryParse(fields[1],out skipped)&&presented>=0&&skipped>=0&&
                Double.TryParse(fields[2],NumberStyles.Float,CultureInfo.InvariantCulture,out fps)&&fps>=0&&fps<=120;
        }
        internal static bool TrySubmissionMetrics(string raw,out int width,out int height,out double mean,out double max){
            width=height=0;mean=max=0;
            if(String.IsNullOrWhiteSpace(raw))return false;
            var f=raw.Trim().Split(new char[]{' '},StringSplitOptions.RemoveEmptyEntries);
            return f.Length==7&&Int32.TryParse(f[3],out width)&&Int32.TryParse(f[4],out height)&&width>0&&width<=1920&&height>0&&height<=1920
                &&Double.TryParse(f[5],NumberStyles.Float,CultureInfo.InvariantCulture,out mean)&&Double.TryParse(f[6],NumberStyles.Float,CultureInfo.InvariantCulture,out max)
                &&mean>=0&&mean<=max&&max<=3600000;
        }
        void ReadMetrics(){
            try{
                var now=DateTime.UtcNow;
                // The renderer writes at 1 Hz. Never count the same heartbeat
                // twice or read the video cache every 500ms.
                var written=File.GetLastWriteTimeUtc(heartbeat);
                if(written<=lastSample)return;
                double fps;int presented,skipped;
                var raw=File.ReadAllText(heartbeat);
                if(!TryMetrics(raw,out presented,out skipped,out fps))return;
                int w,h;double mean,max;
                if(TrySubmissionMetrics(raw,out w,out h,out mean,out max)){sourceWidth=w;sourceHeight=h;submissionMean=mean;submissionMax=max;}
                lastSample=written;
                if(LastResult!="playing")Log.Write("Primeiro quadro recebido; reprodução ativa.","info","renderer");
                FrameRate=fps;Presented=presented;Skipped=skipped;LastResult="playing";
                if(fps>=18){
                    if(healthySince==DateTime.MinValue)healthySince=now;
                    if((now-healthySince).TotalSeconds>=30){attempts=0;failed=null;}
                }else healthySince=DateTime.MinValue;
                if(!standalone&&presented>2&&(now-launched).TotalSeconds>=5&&fps<18&&!warnedSlow){
                    warnedSlow=true;
                    Log.Write("FPS baixo ("+fps.ToString("F1",CultureInfo.InvariantCulture)+") no motor legado compartilhado; sem redução de resolução ou reinício por FPS.","warn","renderer");
                }
            }catch(Exception e){Log.Write("Falha ao ler heartbeat: "+e.GetType().Name,"warn","renderer");}
        }
        internal static void TestMetrics(){
            int frames,skips;double fps;
            if(!TryMetrics("24  1 23.50\r\n",out frames,out skips,out fps)||frames!=24||skips!=1||fps!=23.5)
                throw new Exception("Framework heartbeat parsing");
            int w,h;double mean,max;
            if(!TryMetrics("24 1 23.5 1600 900 1.2 2.3",out frames,out skips,out fps)||!TrySubmissionMetrics("24 1 23.5 1600 900 1.2 2.3",out w,out h,out mean,out max)||w!=1600||h!=900||mean!=1.2||max!=2.3)throw new Exception("Extended heartbeat");
            if(TrySubmissionMetrics("24 1 23.5 1600 900 NaN 2.3",out w,out h,out mean,out max))throw new Exception("Invalid timing");
            foreach(var raw in new[]{null,"","24 1","-1 0 24","1 0 NaN","1 0 121"})
                if(TryMetrics(raw,out frames,out skips,out fps))throw new Exception("Invalid heartbeat accepted");
        }
        internal static void TestRendererPackage(){
            string dir=Path.Combine(Path.GetTempPath(),"megaip-renderer-test-"+Guid.NewGuid().ToString("N"));
            try{
                var path=ExtractRenderer(dir);
                using(var proc=Process.Start(new ProcessStartInfo(path,"--self-test"){UseShellExecute=false,CreateNoWindow=true})){
                    if(proc==null)throw new Exception("Cannot launch renderer");
                    if(!proc.WaitForExit(10000)){try{proc.Kill();}catch{}throw new Exception("Renderer probe timeout");}
                    if(proc.ExitCode!=0)throw new Exception("Renderer probe failed "+proc.ExitCode);
                }
            }finally{try{Directory.Delete(dir,true);}catch{}}
        }
    }
}

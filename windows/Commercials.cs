using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;

namespace MegaIP {
    public sealed class Commercial {
        public string id {get;set;}
        public string title {get;set;}
        public string sha256 {get;set;}
        public int size {get;set;}
        public int duration {get;set;}
        public long started_at {get;set;}
        public long ends_at {get;set;}
        public static double Now(){return (DateTime.UtcNow-new DateTime(1970,1,1,0,0,0,DateTimeKind.Utc)).TotalSeconds;}
        public bool Valid(){
            return id!=null&&Regex.IsMatch(id,@"\A[0-9a-f]{32}\z")&&sha256!=null&&Regex.IsMatch(sha256,@"\A[0-9a-f]{64}\z")
                &&size>0&&size<100*1024*1024&&duration>=1&&duration<=120&&started_at>0&&ends_at-started_at==duration;
        }
        public string Key {get{return id+":"+started_at;}}
    }
    public sealed class CommercialManifest {
        public Commercial active {get;set;}
        public Commercial next {get;set;}
    }
    // Only one WPF MediaPlayer is opened per wall. A shared DrawingBrush presents
    // its decoded video on every mapped display. No per-monitor FFmpeg process,
    // GDI frame copies, browser tabs or dependency on an internet stream.
    sealed class CommercialPlayer : IDisposable {
        readonly string server,cache;
        readonly BackgroundWorker worker=new BackgroundWorker();
        readonly Dictionary<string,string> verified=new Dictionary<string,string>();
        Process child;
        string running,failed,heartbeat;
        DateTime launched,retry=DateTime.MinValue;
        bool disposed;
        public bool Running {get{return child!=null;}}
        public CommercialPlayer(string server){
            this.server=server;
            cache=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"MegaIP","commercials");
            worker.DoWork+=(s,e)=>{var clip=(Commercial)e.Argument;e.Result=new KeyValuePair<string,string>(clip.sha256,Download(clip));};
            worker.RunWorkerCompleted+=(s,e)=>{
                if(disposed)return;
                if(e.Error!=null){Log.Write("Comercial cache: "+e.Error.GetType().Name);retry=DateTime.UtcNow.AddSeconds(10);return;}
                var result=(KeyValuePair<string,string>)e.Result;verified[result.Key]=result.Value;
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
                using(var deadline=new System.Threading.Timer(_=>{try{req.Abort();}catch{}},null,120000,System.Threading.Timeout.Infinite))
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
                // opened by WPF cannot be removed; it will be pruned next time.
                var old=new DirectoryInfo(cache).GetFiles("*.mp4").OrderByDescending(f=>f.LastWriteTimeUtc).ToArray();
                long totalBytes=0;
                foreach(var f in old){totalBytes+=f.Length;if(totalBytes>500L*1024*1024&&f.FullName!=path)try{f.Delete();}catch{}}
                return path;
            }finally{try{if(File.Exists(temp))File.Delete(temp);}catch{}}
        }
        void Prepare(Commercial c){
            if(c==null||!c.Valid()||disposed||worker.IsBusy||DateTime.UtcNow<retry)return;
            string path;
            if(verified.TryGetValue(c.sha256,out path)&&File.Exists(path))return;
            worker.RunWorkerAsync(c);
        }
        public void Tick(CommercialManifest manifest,bool offline,Rectangle[] screens){
            if(disposed)return;
            double now=Commercial.Now();
            var active=manifest==null?null:manifest.active;
            var next=manifest==null?null:manifest.next;
            if((active==null||!active.Valid()||active.ends_at<=now)&&next!=null&&next.Valid()&&next.started_at-now<=5&&now<next.ends_at)active=next;
            bool valid=!offline&&active!=null&&active.Valid()&&active.started_at-now<=5&&now<active.ends_at&&screens.Length>0;
            if(child!=null){
                if(!valid||running!=active.Key)Stop();
                else {
                    bool stalled=false;
                    try{
                        stalled=child.HasExited||
                            (DateTime.UtcNow-launched).TotalSeconds>15&&
                            (!File.Exists(heartbeat)||(DateTime.UtcNow-File.GetLastWriteTimeUtc(heartbeat)).TotalSeconds>8);
                    }catch{stalled=true;}
                    if(stalled){failed=running;Log.Write("Comercial interrompido: retorno aos indicadores.");Stop();}
                }
            }
            if(offline)return;
            if(valid&&failed!=active.Key&&child==null){
                string path;
                if(verified.TryGetValue(active.sha256,out path)&&File.Exists(path)){
                    try{Start(active,path,screens);}catch(Exception e){failed=active.Key;Stop();Log.Write("Comercial: "+e.GetType().Name);}
                }else Prepare(active);
            }
            if(next!=null&&next.Valid()&&next.started_at-now<=180&&next.started_at>=now)Prepare(next);
        }
        void Start(Commercial c,string path,Rectangle[] screens){
            heartbeat=Path.Combine(cache,Guid.NewGuid().ToString("N")+".heartbeat");
            // The script is embedded in the signed-off player build, not fetched
            // as executable code from the media endpoint.
            var ps=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.System),"WindowsPowerShell","v1.0","powershell.exe");
            var args="-NoLogo -NoProfile -NonInteractive -STA -WindowStyle Hidden -EncodedCommand "+Convert.ToBase64String(Encoding.Unicode.GetBytes(Script));
            var info=new ProcessStartInfo(ps,args){UseShellExecute=false,CreateNoWindow=true,WorkingDirectory=cache};
            info.EnvironmentVariables["MEGA_VIDEO"]=path;
            info.EnvironmentVariables["MEGA_HEARTBEAT"]=heartbeat;
            info.EnvironmentVariables["MEGA_PARENT"]=Process.GetCurrentProcess().Id.ToString();
            info.EnvironmentVariables["MEGA_START"]=c.started_at.ToString();
            info.EnvironmentVariables["MEGA_END"]=c.ends_at.ToString();
            info.EnvironmentVariables["MEGA_SCREENS"]=Protocol.Json(screens.Select(r=>new {x=r.X,y=r.Y,w=r.Width,h=r.Height}).ToArray());
            child=Process.Start(info);
            if(child==null)throw new IOException("Cannot start media");
            running=c.Key;launched=DateTime.UtcNow;
        }
        public void Stop(){
            if(child!=null){
                try{if(!child.HasExited)child.Kill();}catch{}
                child.Dispose();child=null;
            }
            if(heartbeat!=null)try{File.Delete(heartbeat);}catch{}
            heartbeat=null;running=null;
        }
        public void Dispose(){disposed=true;Stop();}
        internal static void SelfTest(){
            var c=new Commercial{id=new string('a',32),sha256=new string('b',64),size=100,duration=30,started_at=100,ends_at=130};
            if(!c.Valid())throw new Exception("Commercial validation");
            c.id="../file";if(c.Valid())throw new Exception("Commercial path");
            c.id=new string('a',32);c.ends_at=131;if(c.Valid())throw new Exception("Commercial timing");
        }
        const string Script=@"
$ErrorActionPreference='Stop'
Add-Type -AssemblyName PresentationFramework,PresentationCore,WindowsBase
Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public static class MegaPlacement { [DllImport(""user32.dll"")] public static extern bool SetWindowPos(IntPtr h,IntPtr after,int x,int y,int cx,int cy,uint flags); [DllImport(""user32.dll"")] public static extern bool SetProcessDPIAware(); }'
[void][MegaPlacement]::SetProcessDPIAware()
$app=New-Object System.Windows.Application
$app.ShutdownMode=[System.Windows.ShutdownMode]::OnExplicitShutdown
$player=New-Object System.Windows.Media.MediaPlayer
$player.Volume=0
$screens=@(ConvertFrom-Json $env:MEGA_SCREENS)
$script:opened=$false
$script:prepared=$false
$script:lastPosition=-1.0
$script:lastAdvance=[DateTime]::UtcNow
$script:windows=@()
$epoch=[DateTime]::SpecifyKind([DateTime]'1970-01-01',[DateTimeKind]::Utc)
function Clock { ([DateTime]::UtcNow-$epoch).TotalSeconds }
function Start-Playback {
    if(!$script:prepared -or $script:opened -or (Clock) -lt [long]$env:MEGA_START){return}
    foreach($window in $script:windows){
        $s=$window.Tag
        $window.Show()
        $hwnd=(New-Object System.Windows.Interop.WindowInteropHelper($window)).Handle
        [void][MegaPlacement]::SetWindowPos($hwnd,[IntPtr](-1),$s.x,$s.y,$s.w,$s.h,0x0010)
    }
    $player.Position=[TimeSpan]::FromSeconds([Math]::Max(0,(Clock)-[long]$env:MEGA_START))
    $player.Play()
    $script:opened=$true
    $script:lastAdvance=[DateTime]::UtcNow
}
$timer=New-Object System.Windows.Threading.DispatcherTimer
$timer.Interval=[TimeSpan]::FromMilliseconds(500)
$timer.Add_Tick({
    try {
        $parent=Get-Process -Id ([int]$env:MEGA_PARENT) -ErrorAction SilentlyContinue
        if(!$parent -or (Clock) -ge [long]$env:MEGA_END){$app.Shutdown();return}
        Start-Playback
        if($script:opened){
            $position=$player.Position.TotalSeconds
            if($position -gt $script:lastPosition+.01){
                $script:lastPosition=$position
                $script:lastAdvance=[DateTime]::UtcNow
                [IO.File]::WriteAllText($env:MEGA_HEARTBEAT,'playing')
            }
        }
        if(($script:opened -or !$script:prepared) -and ([DateTime]::UtcNow-$script:lastAdvance).TotalSeconds -gt 8){$app.Shutdown()}
    } catch {$app.Shutdown()}
})
$player.Add_MediaFailed({$app.Shutdown()})
$player.Add_MediaEnded({$app.Shutdown()})
$player.Add_MediaOpened({
    try {
        $position=[Math]::Max(0,(Clock)-[long]$env:MEGA_START)
        if((Clock) -ge [long]$env:MEGA_END -or $player.NaturalVideoWidth -le 0){$app.Shutdown();return}
        $drawing=New-Object System.Windows.Media.VideoDrawing
        $drawing.Player=$player
        $drawing.Rect=New-Object System.Windows.Rect(0,0,$player.NaturalVideoWidth,$player.NaturalVideoHeight)
        $brush=New-Object System.Windows.Media.DrawingBrush($drawing)
        $brush.Stretch=[System.Windows.Media.Stretch]::Uniform
        foreach($s in $screens){
            $window=New-Object System.Windows.Window
            $window.WindowStyle=[System.Windows.WindowStyle]::None
            $window.ResizeMode=[System.Windows.ResizeMode]::NoResize
            $window.ShowInTaskbar=$false
            $window.ShowActivated=$false
            $window.Topmost=$true
            $window.Background=[System.Windows.Media.Brushes]::Black
            $window.WindowStartupLocation=[System.Windows.WindowStartupLocation]::Manual
            $window.Left=$s.x;$window.Top=$s.y;$window.Width=$s.w;$window.Height=$s.h
            $border=New-Object System.Windows.Controls.Border
            $border.Background=$brush
            $window.Content=$border
            $window.Add_KeyDown({if($_.Key -eq [System.Windows.Input.Key]::Escape){$app.Shutdown()}})
            $window.Tag=$s
            $script:windows+=,$window
        }
        $script:prepared=$true
        Start-Playback
    } catch {$app.Shutdown()}
})
try {
    $player.Open([Uri]$env:MEGA_VIDEO)
    $timer.Start()
    [void]$app.Run()
} finally {
    $timer.Stop()
    $player.Close()
}
";
    }
}

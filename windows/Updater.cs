using System;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Windows.Forms;

namespace MegaIP {
    public sealed class UpdateManifest {
        public int protocol {get;set;}
        public string sha256 {get;set;}
        public int size {get;set;}
    }
    public sealed class UpdateOutcome {
        public string result {get;set;} public string target {get;set;}
        public long at {get;set;} public string error {get;set;}
    }
    public sealed class UpdateReport {
        public string state {get;set;} public string reason {get;set;}
        public long? last_check {get;set;} public long? next_check {get;set;}
        public string target {get;set;} public string error {get;set;}
        public string last_result {get;set;} public string last_reason {get;set;} public string last_error {get;set;}
        public UpdateOutcome outcome {get;set;}
    }
    // Trust the locally configured intranet server; HTTPS uses normal certificate validation.
    // A hash detects corruption, not impersonation of an HTTP server.
    static class Updater {
        const int MaxBinary=4*1024*1024;
        static string Dir {get{return AppDomain.CurrentDomain.BaseDirectory;}}
        static string Local(string name){return Path.Combine(Dir,name);}
        static string Exe {get{return Local("MegaIP.Player.exe");}}
        static string Stage {get{return Local("MegaIP.Player.next.exe");}}
        static string Helper {get{return Local("MegaIP.Update.exe");}}
        static string Previous {get{return Local("MegaIP.Player.previous.exe");}}
        static string Failed {get{return Local("update.failed");}}
        static string ReadyFile {get{return Local("update.ready");}}
        public static bool Enabled {get{return String.Equals(Application.ExecutablePath,Exe,StringComparison.OrdinalIgnoreCase);}}
        static string OutcomeFile {get{return Local("update.result.json");}}
        static readonly object StatusGate=new object();
        static readonly UpdateReport status=new UpdateReport{state="waiting"};
        static string disabled;
        static DateTime outcomeStamp=DateTime.MinValue;
        static UpdateOutcome cachedOutcome;
        static long Epoch(DateTime t){return (long)(t.ToUniversalTime()-new DateTime(1970,1,1,0,0,0,DateTimeKind.Utc)).TotalSeconds;}
        static void State(string state,string reason=null,string error=null){lock(StatusGate){
            status.state=state;status.reason=reason;status.error=error;
            if(state=="current"||state=="blocked"||state=="error"||state=="staged"||state=="applying"){
                status.last_result=state;status.last_reason=reason;status.last_error=error;
            }
        }}
        // Called once for the normal player. No file/network access on the UI thread.
        internal static void ConfigureDiagnostics(string server,bool autoUpdate,bool customConfig){
            disabled=!autoUpdate?"config-disabled":customConfig?"custom-config":!Enabled?"wrong-executable":!AllowedServer(server)?"untrusted-server":null;
            lock(StatusGate){status.state=disabled==null?"waiting":"disabled";status.reason=disabled;status.next_check=disabled==null?(long?)Epoch(DateTime.UtcNow.AddSeconds(30)):null;}
        }
        internal static void Scheduled(DateTime next){lock(StatusGate){if(disabled==null)status.next_check=Epoch(next);}}
        // Only called when a check is due but cannot run; preserves last check and target.
        internal static void Deferred(string reason){if(disabled==null)State("deferred",reason);}
        internal static void WorkerFailed(Exception e){State("error","worker",ErrorDetail(e));}
        static string ErrorDetail(Exception e){
            var web=e as WebException;var http=web==null?null:web.Response as HttpWebResponse;
            return e.GetType().Name+" (0x"+e.HResult.ToString("X8",CultureInfo.InvariantCulture)+")"+(web==null?"":" "+web.Status)+(http==null?"":" HTTP "+(int)http.StatusCode);
        }
        // The short-lived updater helper persists its final result before exiting.
        // Read the tiny file only when changed, from the existing fleet worker.
        static UpdateOutcome ReadOutcome(){
            try{
                var info=new FileInfo(OutcomeFile);
                if(!info.Exists){cachedOutcome=null;outcomeStamp=DateTime.MinValue;return null;}
                if(info.LastWriteTimeUtc!=outcomeStamp){
                    cachedOutcome=info.Length>0&&info.Length<=2048?Protocol.Parse<UpdateOutcome>(File.ReadAllText(OutcomeFile)):null;
                    outcomeStamp=info.LastWriteTimeUtc;
                }
            }catch{cachedOutcome=null;}
            return cachedOutcome;
        }
        internal static UpdateReport Diagnostics(){
            var result=ReadOutcome();
            lock(StatusGate){return new UpdateReport{state=status.state,reason=status.reason,last_check=status.last_check,next_check=status.next_check,target=status.target,error=status.error,last_result=status.last_result,last_reason=status.last_reason,last_error=status.last_error,outcome=result};}
        }
        static void SaveOutcome(string result,string hash,string error=null){
            var temp=OutcomeFile+"."+Guid.NewGuid().ToString("N")+".tmp";
            try{
                File.WriteAllText(temp,Protocol.Json(new UpdateOutcome{result=result,target=hash,at=Epoch(DateTime.UtcNow),error=error}),Encoding.UTF8);
                if(File.Exists(OutcomeFile))File.Replace(temp,OutcomeFile,null);else File.Move(temp,OutcomeFile);
            }catch{}finally{try{Delete(temp);}catch{}}
        }

        static string Hex(byte[] bytes){return BitConverter.ToString(bytes).Replace("-","").ToLowerInvariant();}
        static bool IsHex(string value,int length){
            if(value==null||value.Length!=length)return false;
            foreach(char c in value)if(!(c>='0'&&c<='9')&&!(c>='a'&&c<='f'))return false;
            return true;
        }
        static bool Equal(string a,string b){
            if(a==null||b==null||a.Length!=b.Length)return false;
            int diff=0;for(int i=0;i<a.Length;i++)diff|=a[i]^b[i];return diff==0;
        }
        static string Hash(byte[] data){using(var sha=SHA256.Create())return Hex(sha.ComputeHash(data));}
        static string HashFile(string path){using(var sha=SHA256.Create())using(var file=File.OpenRead(path))return Hex(sha.ComputeHash(file));}
        // Identify this process, not a pending update or the server's binary.
        // Lazy evaluation runs once in the existing fleet background worker.
        static readonly Lazy<string> runningHash=new Lazy<string>(()=>{
            try{return HashFile(Application.ExecutablePath);}catch{return null;}
        });
        internal static string RunningHash {get{return runningHash.Value;}}
        static bool AllowedServer(string server){
            Uri uri;
            if(!Uri.TryCreate(server,UriKind.Absolute,out uri)||uri.UserInfo!=""||uri.AbsolutePath!="/"||uri.Query!=""||uri.Fragment!="")return false;
            if(uri.Scheme=="https")return true;
            if(uri.Scheme!="http")return false;
            IPAddress address;
            if(!IPAddress.TryParse(uri.DnsSafeHost,out address))return false;
            if(IPAddress.IsLoopback(address))return true;
            var bytes=address.GetAddressBytes();
            if(bytes.Length==4)return bytes[0]==10 || (bytes[0]==172&&bytes[1]>=16&&bytes[1]<=31) || (bytes[0]==192&&bytes[1]==168);
            // IPv6 unique-local addresses; public HTTP addresses are not supported.
            return bytes.Length==16&&(bytes[0]&254)==252;
        }
        static bool Valid(UpdateManifest m){
            return m!=null&&m.protocol==2&&IsHex(m.sha256,64)&&m.size>=2&&m.size<=MaxBinary;
        }
        static byte[] Download(string url,int limit){
            var req=(HttpWebRequest)WebRequest.Create(url);
            req.Timeout=8000;req.ReadWriteTimeout=8000;req.AllowAutoRedirect=false;req.Proxy=null;
            using(var deadline=new System.Threading.Timer(_=>{try{req.Abort();}catch{}},null,20000,Timeout.Infinite))
            using(var res=(HttpWebResponse)req.GetResponse())
            using(var stream=res.GetResponseStream())
            using(var buffer=new MemoryStream()){
                if(res.StatusCode!=HttpStatusCode.OK||res.ContentLength>limit)throw new IOException("Resposta de atualização inválida.");
                var bytes=new byte[8192];int count;
                while((count=stream.Read(bytes,0,bytes.Length))>0){
                    if(buffer.Length+count>limit)throw new InvalidDataException("Atualização muito grande.");
                    buffer.Write(bytes,0,count);
                }
                return buffer.ToArray();
            }
        }
        static Process Launch(string path,string args){
            return Process.Start(new ProcessStartInfo(path,args){UseShellExecute=false,CreateNoWindow=true,WorkingDirectory=Dir});
        }
        static void Delete(string path){if(File.Exists(path))File.Delete(path);}
        static void MarkFailed(string hash){try{File.WriteAllText(Failed,hash,Encoding.ASCII);}catch{}}
        public static string Check(string server){
            if(!Enabled){State("disabled","wrong-executable");return null;}
            if(!AllowedServer(server)){State("disabled","untrusted-server");return null;}
            string phase="manifest",candidate=null;int? probeExit=null;
            lock(StatusGate){status.last_check=Epoch(DateTime.UtcNow);status.target=null;}
            State("checking","manifest");
            try{
                var m=Protocol.Parse<UpdateManifest>(Encoding.UTF8.GetString(Download(server+"/api/player/update",8192)));
                if(!Valid(m))throw new InvalidDataException("Manifesto de atualização inválido.");
                candidate=m.sha256;lock(StatusGate){status.target=m.sha256;}
                phase="local-hash";
                if(Equal(HashFile(Exe),m.sha256)){State("current");return null;}
                phase="failed-marker";
                if(File.Exists(Failed)&&Equal(File.ReadAllText(Failed).Trim(),m.sha256)){State("blocked","previous-failure");return null;}
                phase="download";State("downloading","download");
                var data=Download(server+"/api/player/binary/"+m.sha256,m.size);
                phase="integrity";State("verifying","integrity");
                if(data.Length!=m.size||data.Length<2||data[0]!=77||data[1]!=90||!Equal(Hash(data),m.sha256))throw new InvalidDataException("Hash da atualização inválido.");
                phase="write-stage";State("verifying","write-stage");
                File.WriteAllBytes(Stage,data);
                phase="preflight";State("preflight","preflight");
                using(var probe=Launch(Stage,"--update-probe")){
                    if(!probe.WaitForExit(30000)){try{probe.Kill();probe.WaitForExit();}catch{}phase="preflight-timeout";throw new IOException("Pré-teste excedeu o tempo.");}
                    if(probe.ExitCode!=0){probeExit=probe.ExitCode;MarkFailed(m.sha256);phase="preflight-rejected";throw new IOException("Pré-teste recusou a atualização.");}
                }
                State("staged");return m.sha256;
            }catch(Exception e){
                string detail=ErrorDetail(e)+(probeExit.HasValue?" Exit "+probeExit.Value.ToString(CultureInfo.InvariantCulture):"");
                State("error",phase,detail);
                if(phase=="preflight-rejected"&&candidate!=null)SaveOutcome("not-applied",candidate,"preflight-rejected "+detail);
                Log.Write("Atualização ignorada: "+phase+"; "+detail,"warn","updater");return null;
            }
        }
        // Run the current, trusted binary as a short-lived helper. It waits for the
        // current player to exit before atomically exchanging the executable.
        public static bool Begin(string hash){
            try{
                if(!IsHex(hash,64)||!Equal(HashFile(Stage),hash)){State("error","integrity");return false;}
                File.Copy(Exe,Helper,true);
                using(var process=Launch(Helper,"--apply-update "+Process.GetCurrentProcess().Id.ToString(CultureInfo.InvariantCulture)+" "+hash)){}
                State("applying");return true;
            }catch(Exception e){State("error","launch-helper",ErrorDetail(e));Log.Write("Não foi possível iniciar atualização: "+ErrorDetail(e),"error","updater");return false;}
        }
        public static int Apply(int parent,string hash){
            if(!IsHex(hash,64)||!String.Equals(Application.ExecutablePath,Helper,StringComparison.OrdinalIgnoreCase))return 1;
            bool swapped=false;string phase="wait-parent";
            Process child=null;
            try{
                try{using(var old=Process.GetProcessById(parent)){if(!old.WaitForExit(20000))throw new IOException("Player anterior ainda ativo.");}}catch(ArgumentException){}
                phase="verify-stage";if(!Equal(HashFile(Stage),hash))throw new InvalidDataException("Arquivo preparado foi alterado.");
                phase="replace";Delete(ReadyFile);Delete(Previous);
                File.Replace(Stage,Exe,Previous);swapped=true;
                phase="launch";child=Launch(Exe,"--update-ready "+hash);
                phase="confirm-startup";var deadline=DateTime.UtcNow.AddSeconds(30);
                while(DateTime.UtcNow<deadline){
                    if(File.Exists(ReadyFile)&&Equal(File.ReadAllText(ReadyFile).Trim(),hash)){
                        Delete(ReadyFile);Delete(Failed);SaveOutcome("applied",hash);Log.Write("Player atualizado: "+hash.Substring(0,12),"info","updater");return 0;
                    }
                    if(child.HasExited)break;
                    Thread.Sleep(250);
                }
                throw new IOException("Novo player não confirmou inicialização.");
            }catch(Exception e){
                Log.Write("Atualização não concluída: "+e.GetType().Name,"error","updater");
                MarkFailed(hash);
                try{
                    if(child!=null&&!child.HasExited){child.Kill();if(!child.WaitForExit(10000))throw new IOException("Novo processo não encerrou.");}
                    if(swapped)File.Replace(Previous,Exe,null);
                    // Do not launch a second instance if the old player did not exit.
                    bool running=false;
                    try{using(var old=Process.GetProcessById(parent))running=!old.HasExited;}catch(ArgumentException){}
                    if(!running)using(var old=Launch(Exe,"")){}
                    SaveOutcome(swapped?"rolled-back":"not-applied",hash,phase+" "+ErrorDetail(e));
                    Log.Write("Versão anterior preservada.");
                }catch(Exception rollback){SaveOutcome("rollback-error",hash,ErrorDetail(rollback));Log.Write("Falha de recuperação: "+ErrorDetail(rollback),"error","updater");}
                return 1;
            }finally{if(child!=null)child.Dispose();try{Delete(ReadyFile);}catch{}}
        }
        public static void Ready(string hash){
            if(IsHex(hash,64)&&Equal(HashFile(Exe),hash))File.WriteAllText(ReadyFile,hash,Encoding.ASCII);
        }
        public static void SelfTest(){
            var m=new UpdateManifest{protocol=2,sha256=new string('b',64),size=123};
            if(!Valid(m)||Valid(null))throw new Exception("Update manifest");
            m.size=MaxBinary+1;if(Valid(m))throw new Exception("Update size");
            m.size=123;m.sha256="bad";if(Valid(m))throw new Exception("Update hash");
            foreach(string server in new[]{"http://192.168.99.150:8080","http://10.0.0.1","http://172.31.1.1","http://127.0.0.1","http://[fd00::1]","https://intranet.example"})
                if(!AllowedServer(server))throw new Exception("Intranet update server "+server);
            foreach(string server in new[]{"http://8.8.8.8","http://172.32.1.1","http://intranet.example","http://192.168.1.1/path","ftp://192.168.1.1"})
                if(AllowedServer(server))throw new Exception("Untrusted update server "+server);
        }
    }
}

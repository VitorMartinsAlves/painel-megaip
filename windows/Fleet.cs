using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Windows.Forms;

namespace MegaIP {
    public sealed class FleetOutput {
        public string id {get;set;} public string name {get;set;}
        public int width {get;set;} public int height {get;set;}
        public static FleetOutput Make(string name,Rectangle bounds){
            using(var sha=SHA256.Create()){
                var id=BitConverter.ToString(sha.ComputeHash(Encoding.UTF8.GetBytes(name))).Replace("-","").ToLowerInvariant().Substring(0,32);
                return new FleetOutput{id=id,name=name,width=bounds.Width,height=bounds.Height};
            }
        }
    }
    public sealed class FleetIdentity {public string id {get;set;} public string secret {get;set;}}
    public sealed class FleetReport {public string state {get;set;} public string media {get;set;} public VideoPerformance performance {get;set;}}
    public sealed class FleetReply {public long server_time {get;set;} public bool approved {get;set;} public Dictionary<string,CommercialManifest> manifests {get;set;}}
    sealed class FleetLink {
        readonly string server,kind;readonly FleetIdentity identity;
        readonly BackgroundWorker worker=new BackgroundWorker();
        DateTime next=DateTime.MinValue,last=DateTime.MinValue;
        FleetReply reply;
        long offset;bool clockSet;
        sealed class Checkin {public FleetOutput[] outputs;public Dictionary<string,FleetReport> reports;}
        public FleetLink(string server,string kind):this(server,kind,null){}
        FleetLink(string server,string kind,FleetIdentity probeIdentity){
            this.server=server;this.kind=kind;
            if(probeIdentity!=null){identity=probeIdentity;return;}
            string folder=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"MegaIP");
            Directory.CreateDirectory(folder);
            string path=Path.Combine(folder,"identity-"+kind+".json");
            try{identity=Protocol.Parse<FleetIdentity>(File.ReadAllText(path));if(identity==null||identity.id==null||identity.secret==null||identity.id.Length!=32||identity.secret.Length!=64)throw new IOException();}
            catch{
                byte[] bytes=new byte[32];using(var rng=RandomNumberGenerator.Create())rng.GetBytes(bytes);
                identity=new FleetIdentity{id=Guid.NewGuid().ToString("N"),secret=BitConverter.ToString(bytes).Replace("-","").ToLowerInvariant()};
                File.WriteAllText(path,Protocol.Json(identity));
            }
            worker.DoWork+=(s,e)=>e.Result=Check((Checkin)e.Argument);
            worker.RunWorkerCompleted+=(s,e)=>{if(e.Error==null&&e.Result!=null){reply=(FleetReply)e.Result;last=DateTime.UtcNow;}else if(e.Error!=null)Log.Write("Fleet check-in: "+e.Error.GetType().Name,"warn","network");};
        }
        FleetReply Check(Checkin check){
            var req=(HttpWebRequest)WebRequest.Create(server+"/api/fleet/checkin");
            req.Method="POST";req.ContentType="application/json";req.Proxy=null;req.AllowAutoRedirect=false;req.Timeout=5000;req.ReadWriteTimeout=5000;
            byte[] payload=Encoding.UTF8.GetBytes(Protocol.Json(new{id=identity.id,secret=identity.secret,hostname=Environment.MachineName,kind=kind,outputs=check.outputs,player_version=4,player_sha256=Updater.RunningHash,updater=Updater.Diagnostics(),reports=check.reports}));
            req.ContentLength=payload.Length;
            using(var deadline=new System.Threading.Timer(_=>{try{req.Abort();}catch{}},null,8000,System.Threading.Timeout.Infinite)){
                using(var stream=req.GetRequestStream())stream.Write(payload,0,payload.Length);
                using(var response=(HttpWebResponse)req.GetResponse())using(var stream=response.GetResponseStream())using(var buffer=new MemoryStream()){
                    byte[] chunk=new byte[4096];int n;
                    while((n=stream.Read(chunk,0,chunk.Length))>0){if(buffer.Length+n>65536)throw new IOException("Fleet response");buffer.Write(chunk,0,n);}
                    var result=Protocol.Parse<FleetReply>(Encoding.UTF8.GetString(buffer.ToArray()));
                    if(result!=null&&result.server_time>0){
                        long measured=(long)Math.Floor(Commercial.Now())-result.server_time;
                        if(!clockSet||Math.Abs(measured-offset)>2){offset=measured;clockSet=true;}
                        if(result.manifests!=null)foreach(var m in result.manifests.Values){
                            if(m==null)continue;
                            foreach(var clip in new[]{m.active,m.next}.Concat(m.queue??new Commercial[0]))if(clip!=null){clip.started_at+=offset;clip.ends_at+=offset;}
                        }
                    }
                    return result;
                }
            }
        }
        // Integration probe: exercise the real check-in using a throwaway identity.
        internal static void Probe(string server,string kind,bool checkUpdater=false){
            if(kind!="wall"&&kind!="standalone")throw new ArgumentException("kind");
            byte[] bytes=new byte[32];using(var rng=RandomNumberGenerator.Create())rng.GetBytes(bytes);
            var identity=new FleetIdentity{id=Guid.NewGuid().ToString("N"),secret=BitConverter.ToString(bytes).Replace("-","").ToLowerInvariant()};
            var link=new FleetLink(server,kind,identity);
            if(checkUpdater){
                Updater.ConfigureDiagnostics(server,true,false);
                Updater.Scheduled(DateTime.UtcNow.AddMinutes(5));
                // Test check-in against a server that distributes this very EXE.
                if(Updater.Check(server)!=null)throw new IOException("Unexpected update in integration probe");
            }
            if(link.Check(new Checkin{outputs=new FleetOutput[0],reports=new Dictionary<string,FleetReport>()})==null)throw new IOException("Fleet probe");
        }
        public bool ReadyToPoll {get{return !worker.IsBusy&&DateTime.UtcNow>=next;}}
        public void Poll(FleetOutput[] outputs,Dictionary<string,FleetReport> reports=null){
            if(worker.IsBusy||DateTime.UtcNow<next)return;
            next=DateTime.UtcNow.AddSeconds(5);worker.RunWorkerAsync(new Checkin{outputs=outputs,reports=reports??new Dictionary<string,FleetReport>()});
        }
        public bool TryManifest(string output,out CommercialManifest value){
            value=null;
            return reply!=null&&reply.approved&&reply.manifests!=null&&(DateTime.UtcNow-last).TotalSeconds<45&&reply.manifests.TryGetValue(output,out value);
        }
    }
    sealed class StandaloneWall:ApplicationContext {
        sealed class Output:IDisposable {
            public FleetOutput Info;public Form Form;public CommercialPlayer Player;public Rectangle Bounds;
            public void Dispose(){Player.Dispose();Form.Dispose();}
        }
        readonly Config config;readonly FleetLink link;readonly Timer timer=new Timer{Interval=500};
        readonly Dictionary<string,Output> outputs=new Dictionary<string,Output>();
        readonly BackgroundWorker updater=new BackgroundWorker();readonly bool allowUpdates;
        DateTime nextScan=DateTime.MinValue,nextUpdate=DateTime.UtcNow.AddSeconds(30);
        bool closing;Action ready;string pendingUpdate;
        public StandaloneWall(Config config,bool updates,Action ready){
            this.config=config;allowUpdates=updates;this.ready=ready;link=new FleetLink(config.server,"standalone");
            updater.DoWork+=(s,e)=>e.Result=Updater.Check(config.server);
            updater.RunWorkerCompleted+=(s,e)=>{if(!closing){if(e.Error==null)pendingUpdate=e.Result as string;else Updater.WorkerFailed(e.Error);}};
            timer.Tick+=(s,e)=>{try{Tick();}catch(Exception ex){Log.Write("Falha no ciclo independente: "+ex.GetType().Name,"error","player");}};timer.Start();
        }
        void Scan(){
            var live=Screen.AllScreens.Take(16).ToDictionary(x=>x.DeviceName);
            foreach(var key in outputs.Keys.ToArray())if(!live.ContainsKey(key)||outputs[key].Form.IsDisposed||outputs[key].Bounds!=live[key].Bounds){outputs[key].Dispose();outputs.Remove(key);}
            foreach(var s in live.Values){
                if(outputs.ContainsKey(s.DeviceName))continue;
                var info=FleetOutput.Make(s.DeviceName,s.Bounds);
                var form=new Form{FormBorderStyle=FormBorderStyle.None,StartPosition=FormStartPosition.Manual,Bounds=s.Bounds,AutoScaleMode=AutoScaleMode.None,TopMost=true,ShowInTaskbar=false,BackColor=Color.Black,KeyPreview=true};
                form.Paint+=(sender,e)=>Art.DrawCommercialLogo(e.Graphics,form.ClientSize);
                form.FormClosing+=(sender,e)=>{if(!closing&&e.CloseReason==CloseReason.UserClosing){e.Cancel=true;Log.Write("Fechamento acidental da tela independente ignorado.");}};
                form.KeyDown+=(sender,e)=>{if(e.KeyCode==Keys.Escape)Quit("ESC");};
                var output=new Output{Info=info,Form=form,Bounds=s.Bounds,Player=new CommercialPlayer(config.server,info.id)};
                outputs.Add(s.DeviceName,output);form.Show();form.Bounds=s.Bounds;
            }
        }
        void Tick(){
            if(closing)return;
            Log.Flush(config.server);
            if(DateTime.UtcNow>=nextScan){nextScan=DateTime.UtcNow.AddSeconds(3);Scan();}
            if(link.ReadyToPoll)link.Poll(outputs.Values.Select(o=>o.Info).ToArray(),outputs.Values.ToDictionary(o=>o.Info.id,o=>o.Player.Report()));
            foreach(var o in outputs.Values){
                CommercialManifest m;link.TryManifest(o.Info.id,out m);
                try{o.Player.Tick(m,false,new[]{new CommercialScreen(0,o.Bounds)});}catch(Exception ex){Log.Write("Falha na saída "+o.Info.name+": "+ex.GetType().Name,"error","renderer");o.Player.Stop();}
            }
            if(ready!=null){var signal=ready;ready=null;signal();}
            if(pendingUpdate!=null){var h=pendingUpdate;pendingUpdate=null;if(Updater.Begin(h)){Quit("atualização automática");return;}}
            if(allowUpdates&&!updater.IsBusy&&DateTime.UtcNow>=nextUpdate){nextUpdate=DateTime.UtcNow.AddMinutes(5);Updater.Scheduled(nextUpdate);updater.RunWorkerAsync();}
        }
        void Quit(string reason){if(closing)return;Log.Write("Player independente encerrando: "+reason);closing=true;timer.Stop();timer.Dispose();foreach(var o in outputs.Values)o.Dispose();outputs.Clear();ExitThread();}
    }
}

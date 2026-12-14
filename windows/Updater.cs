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
        public string nonce {get;set;}
        public string sha256 {get;set;}
        public int size {get;set;}
        public string signature {get;set;}
    }
    // A pinned local key authenticates a fresh challenge and the executable hash.
    // The key is never sent over HTTP. No URL or executable path is accepted from the server.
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
        public static bool Enabled {get{return File.Exists(Local("update.key")) &&
            String.Equals(Application.ExecutablePath,Exe,StringComparison.OrdinalIgnoreCase);}}
        static string Hex(byte[] bytes){return BitConverter.ToString(bytes).Replace("-","").ToLowerInvariant();}
        static bool IsHex(string value,int length){
            if(value==null||value.Length!=length)return false;
            foreach(char c in value)if(!(c>='0'&&c<='9')&&!(c>='a'&&c<='f'))return false;
            return true;
        }
        static byte[] Unhex(string text){
            if(!IsHex(text,64))throw new InvalidDataException("Chave de atualização inválida.");
            var bytes=new byte[32];
            for(int i=0;i<bytes.Length;i++)bytes[i]=Byte.Parse(text.Substring(i*2,2),NumberStyles.HexNumber,CultureInfo.InvariantCulture);
            return bytes;
        }
        static bool Equal(string a,string b){
            if(a==null||b==null||a.Length!=b.Length)return false;
            int diff=0;for(int i=0;i<a.Length;i++)diff|=a[i]^b[i];return diff==0;
        }
        static string Hash(byte[] data){using(var sha=SHA256.Create())return Hex(sha.ComputeHash(data));}
        static string HashFile(string path){using(var sha=SHA256.Create())using(var file=File.OpenRead(path))return Hex(sha.ComputeHash(file));}
        static string Sign(byte[] key,UpdateManifest m){
            string message="megaip-player-v1\n"+m.nonce+"\n"+m.sha256+"\n"+m.size.ToString(CultureInfo.InvariantCulture);
            using(var h=new HMACSHA256(key))return Hex(h.ComputeHash(Encoding.ASCII.GetBytes(message)));
        }
        static bool Verified(UpdateManifest m,string nonce,byte[] key){
            return m!=null && IsHex(nonce,32) && m.nonce==nonce && IsHex(m.sha256,64) &&
                m.size>0 && m.size<=MaxBinary && IsHex(m.signature,64) && Equal(Sign(key,m),m.signature);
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
            if(!Enabled)return null;
            try{
                byte[] key=Unhex(File.ReadAllText(Local("update.key"),Encoding.ASCII).Trim());
                byte[] random=new byte[16];using(var rng=RandomNumberGenerator.Create())rng.GetBytes(random);
                string nonce=Hex(random);
                var m=Protocol.Parse<UpdateManifest>(Encoding.UTF8.GetString(Download(server+"/api/player/update?nonce="+nonce,8192)));
                if(!Verified(m,nonce,key))throw new InvalidDataException("Assinatura do servidor inválida.");
                if(Equal(HashFile(Exe),m.sha256))return null;
                if(File.Exists(Failed)&&Equal(File.ReadAllText(Failed).Trim(),m.sha256))return null;
                var data=Download(server+"/api/player/binary/"+m.sha256,m.size);
                if(data.Length!=m.size||!Equal(Hash(data),m.sha256))throw new InvalidDataException("Hash da atualização inválido.");
                File.WriteAllBytes(Stage,data);
                // Test the new executable without opening any wall windows.
                using(var probe=Launch(Stage,"--update-probe")){
                    if(!probe.WaitForExit(30000)){try{probe.Kill();probe.WaitForExit();}catch{}throw new IOException("Pré-teste excedeu o tempo.");}
                    if(probe.ExitCode!=0){MarkFailed(m.sha256);throw new IOException("Pré-teste recusou a atualização.");}
                }
                return m.sha256;
            }catch(Exception e){Log.Write("Atualização ignorada: "+e.GetType().Name+" "+e.Message);return null;}
        }
        // Run the current, trusted binary as a short-lived helper. It waits for the
        // current player to exit before atomically exchanging the executable.
        public static bool Begin(string hash){
            try{
                if(!IsHex(hash,64)||!Equal(HashFile(Stage),hash))return false;
                File.Copy(Exe,Helper,true);
                using(var process=Launch(Helper,"--apply-update "+Process.GetCurrentProcess().Id.ToString(CultureInfo.InvariantCulture)+" "+hash)){}
                return true;
            }catch(Exception e){Log.Write("Não foi possível iniciar atualização: "+e.GetType().Name);return false;}
        }
        public static int Apply(int parent,string hash){
            if(!IsHex(hash,64)||!String.Equals(Application.ExecutablePath,Helper,StringComparison.OrdinalIgnoreCase))return 1;
            bool swapped=false;
            Process child=null;
            try{
                try{using(var old=Process.GetProcessById(parent)){if(!old.WaitForExit(20000))throw new IOException("Player anterior ainda ativo.");}}catch(ArgumentException){}
                if(!Equal(HashFile(Stage),hash))throw new InvalidDataException("Arquivo preparado foi alterado.");
                Delete(ReadyFile);Delete(Previous);
                File.Replace(Stage,Exe,Previous);swapped=true;
                child=Launch(Exe,"--update-ready "+hash);
                var deadline=DateTime.UtcNow.AddSeconds(30);
                while(DateTime.UtcNow<deadline){
                    if(File.Exists(ReadyFile)&&Equal(File.ReadAllText(ReadyFile).Trim(),hash)){
                        Delete(ReadyFile);Delete(Failed);Log.Write("Player atualizado: "+hash.Substring(0,12));return 0;
                    }
                    if(child.HasExited)break;
                    Thread.Sleep(250);
                }
                throw new IOException("Novo player não confirmou inicialização.");
            }catch(Exception e){
                Log.Write("Atualização não concluída: "+e.GetType().Name+" "+e.Message);
                MarkFailed(hash);
                try{
                    if(child!=null&&!child.HasExited){child.Kill();if(!child.WaitForExit(10000))throw new IOException("Novo processo não encerrou.");}
                    if(swapped)File.Replace(Previous,Exe,null);
                    // Do not launch a second instance if the old player did not exit.
                    bool running=false;
                    try{using(var old=Process.GetProcessById(parent))running=!old.HasExited;}catch(ArgumentException){}
                    if(!running)using(var old=Launch(Exe,"")){}
                    Log.Write("Versão anterior preservada.");
                }catch(Exception rollback){Log.Write("Falha de recuperação: "+rollback.GetType().Name);}
                return 1;
            }finally{if(child!=null)child.Dispose();try{Delete(ReadyFile);}catch{}}
        }
        public static void Ready(string hash){
            if(IsHex(hash,64)&&Equal(HashFile(Exe),hash))File.WriteAllText(ReadyFile,hash,Encoding.ASCII);
        }
        public static void SelfTest(){
            var key=new byte[32];
            var m=new UpdateManifest{nonce=new string('a',32),sha256=new string('b',64),size=123};
            m.signature=Sign(key,m);
            if(!Verified(m,m.nonce,key)||Verified(m,new string('c',32),key))throw new Exception("Update challenge");
            m.size++;
            if(Verified(m,m.nonce,key))throw new Exception("Update authentication");
        }
    }
}

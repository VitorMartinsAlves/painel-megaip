using System;
using System.Diagnostics;
using System.Collections.Generic;
using System.Linq;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Net;
using System.Runtime.InteropServices;
using System.Text;

namespace MegaIP {
    // One native-resolution allocation, shared with the fallback Bitmap.
    // The DIB is immutable after decoding. BitBlt is attempted on the UI thread;
    // drivers/adapters that reject the copy use the original GDI+ path.
    sealed class NativeTile : IDisposable {
        [StructLayout(LayoutKind.Sequential)]
        struct Header {
            public uint size;public int width,height;public ushort planes,bits;
            public uint compression,imageSize;public int xppm,yppm;public uint used,important;
        }
        [DllImport("gdi32.dll")]static extern IntPtr CreateDIBSection(IntPtr dc,ref Header header,uint usage,out IntPtr bits,IntPtr section,uint offset);
        [DllImport("gdi32.dll")]static extern IntPtr CreateCompatibleDC(IntPtr dc);
        [DllImport("gdi32.dll")]static extern IntPtr SelectObject(IntPtr dc,IntPtr obj);
        [DllImport("gdi32.dll")]static extern bool DeleteDC(IntPtr dc);
        [DllImport("gdi32.dll")]static extern bool DeleteObject(IntPtr obj);
        [DllImport("gdi32.dll")]static extern bool BitBlt(IntPtr dc,int x,int y,int w,int h,IntPtr src,int sx,int sy,uint op);
        [DllImport("gdi32.dll")]static extern bool GdiFlush();
        readonly Bitmap bitmap;
        IntPtr dib;
        bool fast=true,disposed;
        public static long Blits,Fallbacks;
        public int Width {get{return bitmap.Width;}}
        public int Height {get{return bitmap.Height;}}
        public Size Size {get{return bitmap.Size;}}
        public NativeTile(Image source,int w,int h){
            Bitmap candidate=null;
            try{
                var header=new Header{size=40,width=w,height=-h,planes=1,bits=24};
                IntPtr bits;dib=CreateDIBSection(IntPtr.Zero,ref header,0,out bits,IntPtr.Zero,0);
                if(dib==IntPtr.Zero||bits==IntPtr.Zero)throw new InvalidOperationException("DIB unavailable");
                candidate=new Bitmap(w,h,((w*3+3)/4)*4,PixelFormat.Format24bppRgb,bits);
                using(var g=Graphics.FromImage(candidate)){
                    g.DrawImage(source,new Rectangle(0,0,w,h),0,0,w,h,GraphicsUnit.Pixel);g.Flush(System.Drawing.Drawing2D.FlushIntention.Sync);
                }
                GdiFlush();
            }catch{
                if(candidate!=null)candidate.Dispose();candidate=null;
                if(dib!=IntPtr.Zero){DeleteObject(dib);dib=IntPtr.Zero;}
                fast=false;
                candidate=new Bitmap(w,h,PixelFormat.Format24bppRgb);
                try{using(var g=Graphics.FromImage(candidate))g.DrawImage(source,new Rectangle(0,0,w,h),0,0,w,h,GraphicsUnit.Pixel);}
                catch{candidate.Dispose();throw;}
            }
            bitmap=candidate;
        }
        bool Copy(Graphics g,Rectangle r){
            IntPtr dest=IntPtr.Zero,src=IntPtr.Zero,old=IntPtr.Zero;
            try{
                dest=g.GetHdc();src=CreateCompatibleDC(dest);
                if(src==IntPtr.Zero)return false;
                old=SelectObject(src,dib);
                if(old==IntPtr.Zero||old==new IntPtr(-1))return false;
                bool copied=BitBlt(dest,r.X,r.Y,r.Width,r.Height,src,r.X,r.Y,0x00CC0020);GdiFlush();return copied;
            }catch{return false;}
            finally{
                if(src!=IntPtr.Zero){if(old!=IntPtr.Zero&&old!=new IntPtr(-1))SelectObject(src,old);DeleteDC(src);}
                if(dest!=IntPtr.Zero)g.ReleaseHdc(dest);
            }
        }
        public void Paint(Graphics g,Size destination,Rectangle clip){
            if(disposed||clip.Width<=0||clip.Height<=0)return;
            if(destination==Size){
                if(fast&&dib!=IntPtr.Zero){
                    if(Copy(g,clip)){Blits++;return;}fast=false;
                }
                Fallbacks++;g.DrawImage(bitmap,clip,clip,GraphicsUnit.Pixel);
            }else{Fallbacks++;g.DrawImage(bitmap,new Rectangle(Point.Empty,destination));}
        }
        public void Dispose(){if(disposed)return;disposed=true;bitmap.Dispose();if(dib!=IntPtr.Zero){DeleteObject(dib);dib=IntPtr.Zero;}}
    }

    sealed class LoadGovernor {
        // Shared policy for the entire wall. Degrade quickly, recover slowly.
        public int Level {get;private set;}
        public int Fps {get{return Level==0?20:Level==1?10:Level==2?5:0;}}
        public bool Wipe {get{return Level<=1;}}
        int slow,good;
        public void Observe(double ms){
            if(Level==3)return;
            double budget=1000.0/Fps;
            if(ms>budget*.8){good=0;if(++slow>=3){Level++;slow=0;}}
            else {slow=0;if(ms<budget*.35){if(++good>=120){if(Level>0)Level--;good=0;}}else good=0;}
        }
        public void Pressure(double cpu,long availableMb){
            if(availableMb>=0&&availableMb<256){Level=3;slow=good=0;}
            else if(cpu>85){Level=Math.Max(Level,2);slow=good=0;}
            else if(cpu>65){Level=Math.Max(Level,1);slow=good=0;}
        }
        public void NewCampaign(double cpu,long availableMb){
            if(cpu<45&&(availableMb<0||availableMb>=384)){Level=Math.Max(0,Level-1);slow=good=0;}
            Pressure(cpu,availableMb);
        }
        public static void SelfTest(){
            var policy=new LoadGovernor();
            for(int i=0;i<3;i++)policy.Observe(60);
            if(policy.Fps!=10)throw new Exception("adaptive reduction");
            for(int i=0;i<3;i++)policy.Observe(100);
            if(policy.Fps!=5||policy.Wipe)throw new Exception("adaptive cut");
            policy.Pressure(0,200);if(policy.Fps!=0)throw new Exception("memory pressure");
            policy.NewCampaign(0,600);if(policy.Fps!=5)throw new Exception("adaptive recovery");
            for(int i=0;i<120;i++)policy.Observe(1);
            if(policy.Fps!=10)throw new Exception("adaptive hysteresis");
        }
    }
    public sealed class VideoPerformance {
        public string profile {get;set;}
        public int? width {get;set;} public int? height {get;set;}
        public int? expected_fps {get;set;} public double fps {get;set;}
        public int frames {get;set;} public int skipped {get;set;}
        public double? submit_mean_ms {get;set;} public double? submit_max_ms {get;set;}
    }
    public sealed class GpuPerformance {
        public double? renderer_engine_percent {get;set;} public double? decode_engine_percent {get;set;}
        public double? dedicated_mb {get;set;} public double? shared_mb {get;set;}
        public double? renderer_cpu_percent {get;set;}
        public string decode {get;set;}
    }
    // All optional WDDM counters are queried on the existing diagnostics worker,
    // never in the native render path or the window/timer thread. Older drivers
    // or localized/unavailable counters simply report null, not false zeroes.
    static class GpuSampler {
        static DateTime nextProbe=DateTime.MinValue;
        static bool engineUnavailable,memoryUnavailable;
        static string[] Instances(string category,int pid,int cap){
            string prefix="pid_"+pid.ToString()+"_";
            return new PerformanceCounterCategory(category).GetInstanceNames().Where(n=>n.StartsWith(prefix,StringComparison.OrdinalIgnoreCase)).Take(cap).ToArray();
        }
        static double? Memory(string[] names,string kind){
            if(names.Length==0)return null;
            double sum=0;int read=0;
            foreach(var name in names)try{
                using(var c=new PerformanceCounter("GPU Process Memory",kind,name,true)){var value=c.NextValue();if(value>=0&&!Single.IsNaN(value)&&!Single.IsInfinity(value)){sum+=value;read++;}}
            }catch{}
            return read==0?(double?)null:Math.Round(sum/1048576,1);
        }
        internal static GpuPerformance Sample(int pid){
            if(pid<=0)return null;
            var result=new GpuPerformance{decode="unknown"};
            bool retry=DateTime.UtcNow>=nextProbe;
            if(retry){nextProbe=DateTime.UtcNow.AddMinutes(2);engineUnavailable=false;memoryUnavailable=false;}
            var counters=new List<PerformanceCounter>();
            var decode=new List<bool>();
            Process proc=null;double cpuStart=0;var watch=Stopwatch.StartNew();
            try{
                try{proc=Process.GetProcessById(pid);cpuStart=proc.TotalProcessorTime.TotalSeconds;}catch{if(proc!=null)proc.Dispose();proc=null;}
                if(!engineUnavailable)try{
                    foreach(var name in Instances("GPU Engine",pid,24)){
                        PerformanceCounter c=null;
                        try{c=new PerformanceCounter("GPU Engine","Utilization Percentage",name,true);c.NextValue();counters.Add(c);decode.Add(name.IndexOf("engtype_VideoDecode",StringComparison.OrdinalIgnoreCase)>=0);c=null;}
                        catch{}finally{if(c!=null)c.Dispose();}
                    }
                }catch{engineUnavailable=true;}
                // One short observation on the background worker, shared for
                // CPU and GPU engine counters. No per-frame queries.
                if(proc!=null||counters.Count>0)System.Threading.Thread.Sleep(500);
                if(proc!=null)try{proc.Refresh();result.renderer_cpu_percent=Math.Round(Math.Max(0,Math.Min(100,(proc.TotalProcessorTime.TotalSeconds-cpuStart)*100/(Math.Max(.1,watch.Elapsed.TotalSeconds)*Math.Max(1,Environment.ProcessorCount)))),1);}catch{}
                for(int i=0;i<counters.Count;i++)try{
                    double v=counters[i].NextValue();
                    if(Double.IsNaN(v)||Double.IsInfinity(v)||v<0)continue;
                    v=Math.Round(Math.Min(100,v),1);
                    result.renderer_engine_percent=Math.Max(result.renderer_engine_percent??0,v);
                    if(decode[i])result.decode_engine_percent=Math.Max(result.decode_engine_percent??0,v);
                }catch{}
                if(result.decode_engine_percent>0)result.decode="hardware-observed";
                if(!memoryUnavailable)try{
                    var names=Instances("GPU Process Memory",pid,8);
                    result.dedicated_mb=Memory(names,"Dedicated Usage");result.shared_mb=Memory(names,"Shared Usage");
                }catch{memoryUnavailable=true;}
            }catch{}finally{foreach(var c in counters)c.Dispose();if(proc!=null)proc.Dispose();}
            return result;
        }
    }
    public sealed class WallReport {
        public int protocol {get;set;}
        public int configured {get;set;}
        public int connected {get;set;}
        public int[] panels {get;set;}
        public long pixels {get;set;}
        public string mode {get;set;}
        public string renderer {get;set;}
        public int target_fps {get;set;}
        public double batch_fps {get;set;}
        public double mean_ms {get;set;}
        public double max_ms {get;set;}
        public double cpu_percent {get;set;}
        public long ram_mb {get;set;}
        public long available_mb {get;set;}
        public double decode_ms {get;set;}
        public int phase {get;set;}
        public bool low_memory {get;set;}
        public string d3d11 {get;set;}
        public int video_frames {get;set;}
        public int video_skipped {get;set;}
        public string video_status {get;set;}
        public VideoPerformance video {get;set;}
        public GpuPerformance gpu {get;set;}
    }
    sealed class WallMeter {
        [StructLayout(LayoutKind.Sequential)]
        struct MemoryStatus {
            public uint length,load;public ulong total,available,pageTotal,pageAvailable,virtualTotal,virtualAvailable,extended;
        }
        [DllImport("kernel32.dll")]static extern bool GlobalMemoryStatusEx(ref MemoryStatus status);
        readonly Stopwatch clock=Stopwatch.StartNew();
        double lastSample,lastCpu,firstBatch=-1,lastBatch,sum,max;
        int batches;
        public double Cpu {get;private set;}
        public long Available {get;private set;}
        public long Ram {get;private set;}
        public double DecodeMs;
        public WallMeter(){Available=-1;Sample();}
        public void Record(double ms){
            double now=clock.Elapsed.TotalSeconds;
            if(firstBatch<0)firstBatch=now;
            lastBatch=now;batches++;sum+=ms;max=Math.Max(max,ms);
        }
        public void Sample(){
            double now=clock.Elapsed.TotalSeconds;
            using(var p=Process.GetCurrentProcess()){
                double cpu=p.TotalProcessorTime.TotalSeconds;
                if(now-lastSample>=.5)Cpu=Math.Max(0,Math.Min(100,100*(cpu-lastCpu)/((now-lastSample)*Math.Max(1,Environment.ProcessorCount))));
                lastCpu=cpu;lastSample=now;Ram=p.WorkingSet64/1048576;
            }
            try{var status=new MemoryStatus{length=(uint)Marshal.SizeOf(typeof(MemoryStatus))};if(GlobalMemoryStatusEx(ref status))Available=(long)(status.available/1048576);}catch{}
        }
        public WallReport Report(){
            var r=new WallReport{protocol=1,cpu_percent=Math.Round(Cpu,1),ram_mb=Ram,available_mb=Available,decode_ms=Math.Round(DecodeMs,1),
                batch_fps=batches>1&&lastBatch>firstBatch?Math.Round(Math.Min(1000,(batches-1)/(lastBatch-firstBatch)),1):0,
                mean_ms=batches>0?Math.Round(sum/batches,2):0,max_ms=Math.Round(max,2),
                renderer=NativeTile.Blits>0?(NativeTile.Fallbacks>0?"mixed":"gdi-bitblt"):(NativeTile.Fallbacks>0?"gdi-plus":"idle")};
            firstBatch=-1;batches=0;sum=max=0;NativeTile.Blits=NativeTile.Fallbacks=0;return r;
        }
        [DllImport("d3d11.dll",CallingConvention=CallingConvention.StdCall)]
        static extern int D3D11CreateDevice(IntPtr adapter,int driver,IntPtr software,uint flags,IntPtr levels,uint levelCount,uint sdk,out IntPtr device,out uint level,out IntPtr context);
        static string d3d11;
        static string ProbeD3D(){
            if(d3d11!=null)return d3d11;
            IntPtr device=IntPtr.Zero,context=IntPtr.Zero;
            try{
                uint feature;
                int result=D3D11CreateDevice(IntPtr.Zero,1,IntPtr.Zero,0,IntPtr.Zero,0,7,out device,out feature,out context);
                d3d11=result>=0&&device!=IntPtr.Zero?"available":"unavailable";
            }catch{d3d11="unknown";}
            finally{if(context!=IntPtr.Zero)Marshal.Release(context);if(device!=IntPtr.Zero)Marshal.Release(device);}
            return d3d11;
        }
        public static void Send(string server,WallReport report,int rendererPid=0){
            report.d3d11=ProbeD3D();
            report.gpu=GpuSampler.Sample(rendererPid);
            var req=(HttpWebRequest)WebRequest.Create(server+"/api/player/diagnostics");
            req.Method="POST";req.ContentType="application/json";req.Timeout=3000;req.ReadWriteTimeout=3000;req.Proxy=null;req.AllowAutoRedirect=false;
            var bytes=Encoding.UTF8.GetBytes(Protocol.Json(report));req.ContentLength=bytes.Length;
            using(var watchdog=new System.Threading.Timer(_=>{try{req.Abort();}catch{}},null,5000,System.Threading.Timeout.Infinite)){
                using(var stream=req.GetRequestStream())stream.Write(bytes,0,bytes.Length);
                using(var response=req.GetResponse()){}
            }
        }
    }
}

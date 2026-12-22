// One Media Engine, one 1080p swap chain, one composition device, N visuals.
// All resources live in a disposable child process; no frame crosses managed memory.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _WIN32_WINNT 0x0602
#include <windows.h>
#include <d3d11.h>
#include <d3d10.h>
#include <dxgi1_3.h>
#include <dcomp.h>
#include <mfapi.h>
#include <mfidl.h>
#include <mfmediaengine.h>
#include <oleauto.h>
#include <shlwapi.h>
#include <wrl/client.h>
#include <atomic>
#include <algorithm>
#include <cmath>
#include <chrono>
#include <cstdio>
#include <string>
#include <vector>
#include <sstream>
#include "WallLayout.h"
using Microsoft::WRL::ComPtr;

static void check(HRESULT hr){if(FAILED(hr))throw hr;}
static std::wstring env(const wchar_t* key){
    DWORD n=GetEnvironmentVariableW(key,nullptr,0);
    if(!n||n>32768)throw E_INVALIDARG;
    std::wstring s(n,L'\0');
    if(GetEnvironmentVariableW(key,&s[0],n)!=n-1)throw E_INVALIDARG;
    s.resize(n-1);return s;
}
static double utc(){
    FILETIME t;GetSystemTimeAsFileTime(&t);
    ULARGE_INTEGER v;v.LowPart=t.dwLowDateTime;v.HighPart=t.dwHighDateTime;
    return (v.QuadPart-116444736000000000ULL)/10000000.0;
}
static bool quit=false;
static LRESULT CALLBACK windowProc(HWND hwnd,UINT msg,WPARAM wp,LPARAM lp){
    if(msg==WM_CLOSE||(msg==WM_KEYDOWN&&wp==VK_ESCAPE)){quit=true;return 0;}
    if(msg==WM_ERASEBKGND)return 1;
    if(msg==WM_PAINT){PAINTSTRUCT p;BeginPaint(hwnd,&p);EndPaint(hwnd,&p);return 0;}
    return DefWindowProcW(hwnd,msg,wp,lp);
}
static void pump(){
    MSG m;
    while(PeekMessageW(&m,nullptr,0,0,PM_REMOVE)){
        if(m.message==WM_QUIT)quit=true;
        TranslateMessage(&m);DispatchMessageW(&m);
    }
}
struct Notify final:IMFMediaEngineNotify{
    std::atomic<ULONG> refs{1};
    std::atomic<bool> ready{false},failed{false},ended{false},seeked{false};
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID iid,void** out) override{
        if(!out)return E_POINTER;
        *out=nullptr;
        if(iid==__uuidof(IUnknown)||iid==__uuidof(IMFMediaEngineNotify)){
            *out=static_cast<IMFMediaEngineNotify*>(this);AddRef();return S_OK;
        }return E_NOINTERFACE;
    }
    ULONG STDMETHODCALLTYPE AddRef() override{return ++refs;}
    ULONG STDMETHODCALLTYPE Release() override{ULONG n=--refs;if(!n)delete this;return n;}
    HRESULT STDMETHODCALLTYPE EventNotify(DWORD event,DWORD_PTR p1,DWORD) override{
        if(event==MF_MEDIA_ENGINE_EVENT_CANPLAY)ready=true;
        if(event==MF_MEDIA_ENGINE_EVENT_ERROR)failed=true;
        if(event==MF_MEDIA_ENGINE_EVENT_ENDED)ended=true;
        if(event==MF_MEDIA_ENGINE_EVENT_SEEKED)seeked=true;
        if(event==MF_MEDIA_ENGINE_EVENT_NOTIFYSTABLESTATE)SetEvent(reinterpret_cast<HANDLE>(p1));
        return S_OK;
    }
};
struct Window{
    RECT bounds{};
    int panel=0;
    HWND hwnd=nullptr;
    ComPtr<IDCompositionTarget> target;
    ComPtr<IDCompositionVisual> visual;
    Window()=default;
    Window(const Window&)=delete;
    Window& operator=(const Window&)=delete;
    Window(Window&& other) noexcept:bounds(other.bounds),panel(other.panel),hwnd(other.hwnd),target(std::move(other.target)),visual(std::move(other.visual)){other.hwnd=nullptr;}
    ~Window(){target.Reset();visual.Reset();if(hwnd)DestroyWindow(hwnd);}
};
static std::vector<Window> readScreens(){
    std::vector<Window> list;
    std::wistringstream stream(env(L"MEGA_SCREENS"));
    std::wstring token;
    while(std::getline(stream,token,L';')){
        if(token.empty())continue;
        int id,x,y,w,h;wchar_t extra;
        WallLayout::Rect physical{};
        if(swscanf(token.c_str(),L"%d,%d,%d,%d,%d%c",&id,&x,&y,&w,&h,&extra)!=5||
           (id!=0&&!WallLayout::panel(id,physical))||std::any_of(list.begin(),list.end(),[id](const Window& p){return p.panel==id;})||
           w<100||h<100||w>7680||h>4320||std::abs((long long)x)>100000||std::abs((long long)y)>100000||list.size()>=13)throw E_INVALIDARG;
        // The installed wall uses 16:9 outputs. Reject unsupported geometry
        // rather than cover an indicator with a stretched or transparent clip.
        if(id!=0&&std::abs(double(w)/h-16.0/9.0)>.04)throw E_INVALIDARG;
        Window win;win.panel=id;win.bounds={x,y,x+w,y+h};list.push_back(std::move(win));
    }
    if(list.empty()||(std::any_of(list.begin(),list.end(),[](const Window& w){return w.panel==0;})&&list.size()!=1))throw E_INVALIDARG;
    return list;
}
static void heartbeat(const std::wstring& path,unsigned frames,unsigned skipped,double fps,DWORD width,DWORD height,double meanMs,double maxMs){
    // Parent reads the file only periodically. Atomic replace avoids partial metrics.
    auto tmp=path+L".tmp";
    FILE* f=_wfopen(tmp.c_str(),L"wb");
    if(!f)return;
    fprintf(f,"%u %u %.2f %lu %lu %.3f %.3f\n",frames,skipped,fps,(unsigned long)width,(unsigned long)height,meanMs,maxMs);
    fclose(f);
    MoveFileExW(tmp.c_str(),path.c_str(),MOVEFILE_REPLACE_EXISTING);
}
struct Parent{
    HANDLE handle=nullptr;
    ~Parent(){if(handle)CloseHandle(handle);}
    bool alive()const{return handle&&WaitForSingleObject(handle,0)==WAIT_TIMEOUT;}
};
struct Runtime{
    bool com=false,mf=false;
    ~Runtime(){if(mf)MFShutdown();if(com)CoUninitialize();}
};
struct Media{
    ComPtr<IMFMediaEngine> engine;
    ~Media(){if(engine)engine->Shutdown();}
};
static const char* stage="configuration";
static int run(){
    auto clip=env(L"MEGA_VIDEO"),beat=env(L"MEGA_HEARTBEAT");
    // Older callers (and the ordinary wall playback smoke test) may omit
    // MEGA_LOOP. Opt in explicitly; absence must mean one-shot playback.
    wchar_t loopFlag[2]={};
    const bool requestedLoop=GetEnvironmentVariableW(L"MEGA_LOOP",loopFlag,2)==1&&loopFlag[0]==L'1';
    const double start=std::stod(env(L"MEGA_START")),end=std::stod(env(L"MEGA_END"));
    if(!std::isfinite(start)||!std::isfinite(end)||end<=start||end-start>1800)return 2;
    Parent parent;parent.handle=OpenProcess(SYNCHRONIZE,FALSE,(DWORD)std::stoul(env(L"MEGA_PARENT")));
    if(!parent.alive())return 2;
    auto screens=readScreens();
    // Restore PR #40's wall path: a scheduled one-shot, never native MF loop.
    // The managed scheduler repeats the slot; the corridor still loops natively.
    const bool loop=screens[0].panel==0&&requestedLoop;
    if(!loop&&utc()>=end)return 2;
    // Keep exact physical screen coordinates, including negative desktop offsets.
    HMODULE user=GetModuleHandleW(L"user32.dll");
    typedef BOOL(WINAPI *Dpi)(HANDLE);
    auto dpi=reinterpret_cast<Dpi>(GetProcAddress(user,"SetProcessDpiAwarenessContext"));
    if(!dpi||!dpi(reinterpret_cast<HANDLE>(-4)))SetProcessDPIAware();
    stage="media-foundation";
    Runtime runtime;
    check(CoInitializeEx(nullptr,COINIT_MULTITHREADED));runtime.com=true;
    check(MFStartup(MF_VERSION));runtime.mf=true;
    ComPtr<ID3D11Device> device;ComPtr<ID3D11DeviceContext> context;
    D3D_FEATURE_LEVEL level;
    // Never use WARP/software D3D: it is unsuitable for this wall.
    stage="hardware-d3d11";
    check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,
        D3D11_CREATE_DEVICE_BGRA_SUPPORT|D3D11_CREATE_DEVICE_VIDEO_SUPPORT,
        nullptr,0,D3D11_SDK_VERSION,device.GetAddressOf(),&level,context.GetAddressOf()));
    ComPtr<ID3D10Multithread> mt;check(device.As(&mt));mt->SetMultithreadProtected(TRUE);
    ComPtr<IDXGIDevice> dxgi;check(device.As(&dxgi));
    ComPtr<IDXGIDevice1> dxgi1;if(SUCCEEDED(dxgi.As(&dxgi1)))dxgi1->SetMaximumFrameLatency(1);
    ComPtr<IDXGIAdapter> adapter;check(dxgi->GetAdapter(adapter.GetAddressOf()));
    ComPtr<IDXGIFactory2> factory;check(adapter->GetParent(IID_PPV_ARGS(factory.GetAddressOf())));
    stage="direct-composition";
    ComPtr<IDCompositionDevice> composition;check(DCompositionCreateDevice(dxgi.Get(),IID_PPV_ARGS(composition.GetAddressOf())));
    const bool single=screens[0].panel==0;
    const bool portrait=single&&(screens[0].bounds.bottom-screens[0].bounds.top>screens[0].bounds.right-screens[0].bounds.left);
    const UINT width=portrait?1080:1920,height=portrait?1920:1080;
    DXGI_SWAP_CHAIN_DESC1 desc{};
    desc.Width=width;desc.Height=height;desc.Format=DXGI_FORMAT_B8G8R8A8_UNORM;
    desc.SampleDesc.Count=1;desc.BufferUsage=DXGI_USAGE_RENDER_TARGET_OUTPUT;
    desc.BufferCount=2;desc.Scaling=DXGI_SCALING_STRETCH;
    desc.SwapEffect=DXGI_SWAP_EFFECT_FLIP_SEQUENTIAL;desc.AlphaMode=DXGI_ALPHA_MODE_IGNORE;
    ComPtr<IDXGISwapChain1> chain;
    check(factory->CreateSwapChainForComposition(device.Get(),&desc,nullptr,chain.GetAddressOf()));
    stage="screen-windows";
    WNDCLASSW cls{};cls.lpfnWndProc=windowProc;cls.hInstance=GetModuleHandleW(nullptr);
    cls.lpszClassName=L"MegaIPSharedVideo";
    if(!RegisterClassW(&cls))throw HRESULT_FROM_WIN32(GetLastError());
    for(auto& w:screens){
        int ww=w.bounds.right-w.bounds.left,hh=w.bounds.bottom-w.bounds.top;
        w.hwnd=CreateWindowExW(WS_EX_TOPMOST|WS_EX_TOOLWINDOW|WS_EX_NOACTIVATE|WS_EX_NOREDIRECTIONBITMAP,
            cls.lpszClassName,L"Mega IP - Video",WS_POPUP,w.bounds.left,w.bounds.top,ww,hh,nullptr,nullptr,cls.hInstance,nullptr);
        if(!w.hwnd)throw HRESULT_FROM_WIN32(GetLastError());
        check(composition->CreateTargetForHwnd(w.hwnd,TRUE,w.target.GetAddressOf()));
        check(composition->CreateVisual(w.visual.GetAddressOf()));
        check(w.visual->SetContent(chain.Get()));
        check(w.visual->SetBitmapInterpolationMode(DCOMPOSITION_BITMAP_INTERPOLATION_MODE_LINEAR));
        check(w.target->SetRoot(w.visual.Get()));
    }
    check(composition->Commit());
    stage="media-engine";
    UINT token=0;ComPtr<IMFDXGIDeviceManager> manager;
    check(MFCreateDXGIDeviceManager(&token,manager.GetAddressOf()));check(manager->ResetDevice(device.Get(),token));
    ComPtr<Notify> notify;notify.Attach(new Notify());
    ComPtr<IMFAttributes> attrs;check(MFCreateAttributes(attrs.GetAddressOf(),4));
    check(attrs->SetUnknown(MF_MEDIA_ENGINE_CALLBACK,notify.Get()));
    check(attrs->SetUnknown(MF_MEDIA_ENGINE_DXGI_MANAGER,manager.Get()));
    check(attrs->SetUINT32(MF_MEDIA_ENGINE_VIDEO_OUTPUT_FORMAT,DXGI_FORMAT_B8G8R8A8_UNORM));
    ComPtr<IMFMediaEngineClassFactory> mediaFactory;
    check(CoCreateInstance(CLSID_MFMediaEngineClassFactory,nullptr,CLSCTX_INPROC_SERVER,IID_PPV_ARGS(mediaFactory.GetAddressOf())));
    Media media;check(mediaFactory->CreateInstance(0,attrs.Get(),media.engine.GetAddressOf()));
    check(media.engine->SetMuted(TRUE));
    if(loop)check(media.engine->SetLoop(TRUE));
    check(media.engine->SetPreload(MF_MEDIA_ENGINE_PRELOAD_AUTOMATIC));
    wchar_t url[32768];DWORD length=32768;
    check(UrlCreateFromPathW(clip.c_str(),url,&length,0));
    BSTR source=SysAllocString(url);if(!source)throw E_OUTOFMEMORY;
    HRESULT set=media.engine->SetSource(source);SysFreeString(source);check(set);
    stage="media-source-ready";
    const double init=utc();
    while(!notify->ready&&!notify->failed&&parent.alive()&&!quit&&(loop||utc()<end)&&utc()-init<8){
        pump();MsgWaitForMultipleObjectsEx(1,&parent.handle,15,QS_ALLINPUT,MWMO_INPUTAVAILABLE);
    }
    if(!notify->ready||notify->failed||!parent.alive()||quit)return 3;
    DWORD vw=0,vh=0;check(media.engine->GetNativeVideoSize(&vw,&vh));
    if(!vw||!vh||vw>1920||vh>1920)return 3;
    stage="screen-transform";
    const double scale=std::min(double(width)/vw,double(height)/vh);
    const LONG dw=LONG(vw*scale+.5),dh=LONG(vh*scale+.5);
    RECT dest={LONG(width-dw)/2,LONG(height-dh)/2,LONG(width+dw)/2,LONG(height+dh)/2};
    // One picture, clipped by the window boundaries. The matrix converts
    // source coordinates to the screen's physical tile, not desktop position.
    // No full-wall texture or per-screen decoded/cropped frame is allocated.
    for(auto& w:screens){
        WallLayout::Rect physical{};
        if(!single&&!WallLayout::panel(w.panel,physical))throw E_INVALIDARG;
        auto m=single?WallLayout::Matrix{double(w.bounds.right-w.bounds.left)/width,double(w.bounds.bottom-w.bounds.top)/height,0,0}:WallLayout::transform(physical,{double(dest.left),double(dest.top),double(dest.right-dest.left),double(dest.bottom-dest.top)},
            w.bounds.right-w.bounds.left,w.bounds.bottom-w.bounds.top);
        ComPtr<IDCompositionMatrixTransform> transform;
        check(composition->CreateMatrixTransform(transform.GetAddressOf()));
        D2D_MATRIX_3X2_F matrix{};
        matrix._11=float(m.sx);matrix._22=float(m.sy);matrix._31=float(m.dx);matrix._32=float(m.dy);
        check(transform->SetMatrix(matrix));check(w.visual->SetTransform(transform.Get()));
    }
    check(composition->Commit());
    MFVideoNormalizedRect sourceRect={0,0,1,1};MFARGB black={0,0,0,255};
    // Prewarm before the slot, but never obscure indicators until a frame has
    // actually been decoded and submitted successfully.
    stage="waiting-for-slot";
    while(parent.alive()&&!quit&&utc()<start){
        pump();MsgWaitForMultipleObjectsEx(1,&parent.handle,15,QS_ALLINPUT,MWMO_INPUTAVAILABLE);
    }
    if(!parent.alive()||quit||(!loop&&utc()>=end))return 3;
    double offset=std::max(0.0,utc()-start);
    // A continuous clip is still valid when its original slot has elapsed
    // during download/decoder startup. Seek within the actual media length.
    if(loop){
        double duration=media.engine->GetDuration();
        if(!std::isfinite(duration)||duration<=0)duration=end-start;
        offset=std::fmod(offset,duration);
    }
    stage="seek-and-play";
    if(offset>.20){check(media.engine->SetCurrentTime(offset));}
    check(media.engine->Play());
    stage="playback";
    unsigned frames=0,skipped=0,windowFrames=0,timingCount=0;bool shown=false;
    double timingSum=0,timingMax=0;
    double lastFrame=utc(),lastReport=lastFrame,first=lastFrame;
    LONGLONG lastPts=-1;
    while(parent.alive()&&!quit&&!notify->failed&&(loop||!notify->ended)&&(loop||utc()<end)){
        pump();
        const double now=utc();
        // Global physical-memory guard; do not fight paging during a commercial.
        MEMORYSTATUSEX mem{};mem.dwLength=sizeof(mem);
        if(GlobalMemoryStatusEx(&mem)&&mem.ullAvailPhys<128ULL*1024*1024){stage="low-physical-memory";return 4;}
        LONGLONG pts=0;
        HRESULT tick=media.engine->OnVideoStreamTick(&pts);
        if(FAILED(tick))throw tick;
        if(tick==S_OK&&pts!=lastPts){
            lastPts=pts;
            // Observational only: CPU-side transfer/submission time, not GPU completion time.
            auto timingStart=std::chrono::steady_clock::now();
            ComPtr<ID3D11Texture2D> back;check(chain->GetBuffer(0,IID_PPV_ARGS(back.GetAddressOf())));
            // TransferVideoFrame is GPU-assisted when the codec/driver support it.
            // Clear only for non-16:9 sources, to preserve black letterboxes.
            if(dw!=LONG(width)||dh!=LONG(height)){
                ComPtr<ID3D11RenderTargetView> rtv;check(device->CreateRenderTargetView(back.Get(),nullptr,rtv.GetAddressOf()));
                const FLOAT color[]={0,0,0,1};context->ClearRenderTargetView(rtv.Get(),color);
            }
            check(media.engine->TransferVideoFrame(back.Get(),&sourceRect,&dest,&black));
            back.Reset();
            HRESULT present=chain->Present(0,DXGI_PRESENT_DO_NOT_WAIT);
            double ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-timingStart).count();
            timingSum+=ms;timingMax=std::max(timingMax,ms);++timingCount;
            if(present==DXGI_ERROR_WAS_STILL_DRAWING){++skipped;}
            else{
                check(present);++frames;++windowFrames;lastFrame=now;
                if(!shown){
                    for(auto& w:screens)SetWindowPos(w.hwnd,HWND_TOPMOST,w.bounds.left,w.bounds.top,
                        w.bounds.right-w.bounds.left,w.bounds.bottom-w.bounds.top,SWP_NOACTIVATE|SWP_SHOWWINDOW);
                    shown=true;first=now;lastReport=now;
                    heartbeat(beat,frames,skipped,0,vw,vh,timingCount?timingSum/timingCount:0,timingMax);
                }
            }
        }
        if(now-lastFrame>5){stage="no-frames-for-5s";return 5;}
        if(shown&&now-lastReport>=1.0){
            double fps=windowFrames/(now-lastReport);
            heartbeat(beat,frames,skipped,fps,vw,vh,timingCount?timingSum/timingCount:0,timingMax);
            // Keep the original frame submission path. Slow but advancing
            // video is not a dead renderer and must not trigger restart loops.
            lastReport=now;windowFrames=0;timingCount=0;timingSum=0;timingMax=0;
        }
        MsgWaitForMultipleObjectsEx(1,&parent.handle,8,QS_ALLINPUT,MWMO_INPUTAVAILABLE);
    }
    if(shown&&frames){
        const double elapsed=utc()-lastReport;
        if(elapsed>.25)heartbeat(beat,frames,skipped,windowFrames/elapsed,vw,vh,timingCount?timingSum/timingCount:0,timingMax);
        else heartbeat(beat,frames,skipped,frames/std::max(0.1,utc()-first),vw,vh,timingCount?timingSum/timingCount:0,timingMax);
    }
    if(notify->failed)stage="media-engine-error";
    else if(!shown)stage="no-first-frame";
    return shown&&!notify->failed?0:6;
}
static int probeHardware(){
    Runtime runtime;
    if(FAILED(CoInitializeEx(nullptr,COINIT_MULTITHREADED)))return 77;
    runtime.com=true;
    if(FAILED(MFStartup(MF_VERSION)))return 77;
    runtime.mf=true;
    ComPtr<ID3D11Device> d;ComPtr<ID3D11DeviceContext> ctx;D3D_FEATURE_LEVEL level;
    if(FAILED(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,
        D3D11_CREATE_DEVICE_BGRA_SUPPORT|D3D11_CREATE_DEVICE_VIDEO_SUPPORT,
        nullptr,0,D3D11_SDK_VERSION,d.GetAddressOf(),&level,ctx.GetAddressOf())))return 77;
    ComPtr<IMFMediaEngineClassFactory> f;
    if(FAILED(CoCreateInstance(CLSID_MFMediaEngineClassFactory,nullptr,CLSCTX_INPROC_SERVER,IID_PPV_ARGS(f.GetAddressOf()))))return 77;
    return 0;
}
int WINAPI wWinMain(HINSTANCE,HINSTANCE,PWSTR args,int){
    // The packaging probe deliberately has no GPU or screen dependency.
    if(args&&wcscmp(args,L"--self-test")==0)return WallLayout::test()?0:1;
    if(args&&wcscmp(args,L"--probe-hardware")==0)return probeHardware();
    int result=1;
    try{result=run();}catch(HRESULT hr){result=int(hr);}catch(...){}
    if(result!=0)try{
        auto path=env(L"MEGA_HEARTBEAT")+L".error";
        FILE* file=_wfopen(path.c_str(),L"wb");
        if(file){
            fprintf(file,"stage=%s; code=0x%08X",stage,(unsigned)result);
            fclose(file);
        }
    }catch(...){}
    return result;
}

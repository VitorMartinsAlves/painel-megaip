#pragma once
#include <algorithm>
#include <cmath>

// Physical geometry, not Windows desktop coordinates. Units are the
// calibrated 1920x1266 layout used by the original wall design.
namespace WallLayout {
    constexpr double Width=1920, Height=1266;
    struct Rect {double x,y,w,h;};
    struct Matrix {double sx,sy,dx,dy;};
    inline bool panel(int id,Rect& r){
        if(id==1){r={576,0,768,432};return true;}
        const int order[]={4,8,9,6,5,10,7,12,3,2,11,13};
        for(int i=0;i<12;++i)if(order[i]==id){
            r={double(i%4*480),double(456+i/4*270),480,270};
            return true;
        }
        return false;
    }
    // Aspect-preserving center cover over the entire physical bounding box.
    // All screens use the same scale/offset in physical coordinates.
    // content is the exact decoded picture inside the shared swap chain.
    inline Matrix transform(Rect panel,Rect content,int outputWidth,int outputHeight){
        const double cover=std::max(Width/content.w,Height/content.h);
        const double left=(Width-content.w*cover)/2;
        const double top=(Height-content.h*cover)/2;
        const double kx=outputWidth/panel.w,ky=outputHeight/panel.h;
        return {cover*kx,cover*ky,(left-panel.x-content.x*cover)*kx,(top-panel.y-content.y*cover)*ky};
    }
    inline bool close(double a,double b){return std::abs(a-b)<0.000001;}
    inline bool test(){
        Rect a{},b{},c{},t{};
        if(!panel(4,a)||!panel(8,b)||!panel(13,c)||!panel(1,t)||panel(0,a)||panel(14,a))return false;
        if(a.x!=0||a.y!=456||b.x!=480||c.x+c.w!=Width||c.y+c.h!=Height||t.x!=576||t.w!=768)return false;
        for(int i=1;i<=13;++i){Rect p{};if(!panel(i,p)||p.x<0||p.y<0||p.x+p.w>Width||p.y+p.h>Height||!close(p.w/p.h,16.0/9))return false;}
        // Shared boundary must sample the exact same video coordinate, even
        // with unrelated desktop positions and different output resolutions.
        for(Rect src: {Rect{0,0,1920,1080},Rect{420,0,1080,1080},Rect{0,270,1920,540}}){
            auto ma=transform(a,src,1920,1080),mb=transform(b,src,1920,1080),mt=transform(t,src,3840,2160);
            if(!close((1920-ma.dx)/ma.sx,-mb.dx/mb.sx)||!close(-ma.dy/ma.sy,-mb.dy/mb.sy))return false;
            if(!close(ma.sx,ma.sy)||!close(mt.sx,mt.sy))return false;
            for(int i=1;i<=13;++i){
                Rect p{};panel(i,p);auto m=transform(p,src,1920,1080);
                if((-m.dx)/m.sx<src.x-1e-6||(1920-m.dx)/m.sx>src.x+src.w+1e-6||
                   (-m.dy)/m.sy<src.y-1e-6||(1080-m.dy)/m.sy>src.y+src.h+1e-6)return false;
            }
        }
        return true;
    }
}

// Quiet native controls, using the original game's blue/white menu vocabulary.
#include "menu.h"
#include "recomp/platform/font8x8.h"
static void text(SDL_Renderer *r,float x,float y,float size,const char *s,SDL_Color color){
    SDL_SetRenderDrawColor(r,color.r,color.g,color.b,255);
    for(;*s;s++,x+=size*8)for(int yy=0;yy<8;yy++)for(int xx=0;xx<8;xx++)
        if(font8x8_cp437[(unsigned char)*s][yy]&(128>>xx)){
            SDL_FRect p={x+xx*size,y+yy*size,size,size};SDL_RenderFillRectF(r,&p);
        }
}
static float scale(int w,int h){float x=w/640.f,y=h/400.f;return x<y?x:y;}
void menu_draw(SDL_Renderer *r,int w,int h,const char **items,int count,int selected){
    float k=scale(w,h),x=(w-520*k)/2,y=(h-344*k)/2;
    SDL_SetRenderDrawBlendMode(r,SDL_BLENDMODE_BLEND);SDL_SetRenderDrawColor(r,0,0,0,175);SDL_RenderFillRect(r,NULL);
    SDL_FRect panel={x,y,520*k,344*k};SDL_SetRenderDrawColor(r,26,28,146,255);SDL_RenderFillRectF(r,&panel);
    SDL_SetRenderDrawColor(r,160,170,255,255);SDL_RenderDrawRectF(r,&panel);
    SDL_Color white={255,255,255,255},yellow={255,240,130,255},soft={190,200,255,255};
    text(r,x+28*k,y+24*k,2.5f*k,"Mickey's ABC's",white);
    text(r,x+28*k,y+55*k,1.5f*k,"A DAY AT THE FAIR",soft);
    for(int i=0;i<count;i++){
        float row=y+(88+i*30)*k;
        if(i==selected){SDL_FRect focus={x+18*k,row-5*k,484*k,28*k};SDL_SetRenderDrawColor(r,60,65,190,255);SDL_RenderFillRectF(r,&focus);text(r,x+26*k,row,2*k,">",yellow);}
        text(r,x+50*k,row,2*k,items[i],i==selected?yellow:white);
    }
    text(r,x+28*k,y+282*k,1.5f*k,"ARROWS / ENTER     ESC: RESUME",soft);
    text(r,x+28*k,y+308*k,1.5f*k,"F11: FULLSCREEN  F12: SCREENSHOT",soft);
    SDL_SetRenderDrawBlendMode(r,SDL_BLENDMODE_NONE);
}
int menu_hit(int w,int h,int mx,int my,int count){
    float k=scale(w,h),x=(w-520*k)/2,y=(h-344*k)/2;
    if(mx<x+18*k||mx>x+502*k)return -1;
    for(int i=0;i<count;i++)if(my>=y+(83+i*30)*k&&my<y+(111+i*30)*k)return i;
    return -1;
}

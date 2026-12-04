#ifndef MICKEY_MENU_H
#define MICKEY_MENU_H
#include <SDL.h>
void menu_draw(SDL_Renderer *renderer,int width,int height,const char **items,int count,int selected,char last_letter);
int menu_hit(int width,int height,int x,int y,int count);
#endif

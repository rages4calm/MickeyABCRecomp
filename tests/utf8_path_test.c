/* SDL_GetBasePath gives UTF-8. With the game's manifest, fopen must find files
 * in a folder whose name has letters like é, ź or 日 by that same name. */
#include <stdio.h>
#include <windows.h>

int main(void){
    static const wchar_t *const names[]={L"utf8-J\u00fcrgen",L"utf8-\u0141\u00f3d\u017a",L"utf8-\u65e5\u672c"};
    int failures=0;
    for(unsigned i=0;i<sizeof names/sizeof *names;i++){
        wchar_t wide[64];char path[256];
        CreateDirectoryW(names[i],NULL);
        swprintf(wide,64,L"%ls/image.bin",names[i]);
        FILE *f=_wfopen(wide,L"wb");
        if(f)fclose(f);
        WideCharToMultiByte(CP_UTF8,0,wide,-1,path,sizeof path,NULL,NULL);
        f=fopen(path,"rb");
        if(f)fclose(f);
        else{fprintf(stderr,"folder %u: fopen cannot find the file by its UTF-8 name\n",i);failures++;}
        _wremove(wide);RemoveDirectoryW(names[i]);
    }
    if(!failures)puts("PASS: UTF-8 paths open");
    return failures!=0;
}

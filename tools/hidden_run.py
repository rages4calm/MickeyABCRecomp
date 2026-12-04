"""Isolated Windows UI harness, adapted from the owner's Illusion of Gaia setup.

Creates a separate desktop and never switches the user's input desktop. All
child windows stay there. This is for automated app tests, not desktop control.
"""
import argparse
import ctypes
from ctypes import wintypes as W
import json
import msvcrt
import os
from pathlib import Path
import subprocess
import time

K=ctypes.WinDLL('kernel32',use_last_error=True)
U=ctypes.WinDLL('user32',use_last_error=True)
class Startup(ctypes.Structure):
    _fields_=[('cb',W.DWORD),('reserved',W.LPWSTR),('desktop',W.LPWSTR),('title',W.LPWSTR),
              ('x',W.DWORD),('y',W.DWORD),('cx',W.DWORD),('cy',W.DWORD),('charsx',W.DWORD),('charsy',W.DWORD),
              ('fill',W.DWORD),('flags',W.DWORD),('show',W.WORD),('reserved2size',W.WORD),('reserved2',ctypes.c_void_p),
              ('stdin',W.HANDLE),('stdout',W.HANDLE),('stderr',W.HANDLE)]
class Process(ctypes.Structure):
    _fields_=[('process',W.HANDLE),('thread',W.HANDLE),('pid',W.DWORD),('tid',W.DWORD)]
U.CreateDesktopW.argtypes=[W.LPCWSTR,W.LPCWSTR,ctypes.c_void_p,W.DWORD,W.DWORD,ctypes.c_void_p];U.CreateDesktopW.restype=W.HANDLE
U.CloseDesktop.argtypes=[W.HANDLE]
K.CreateProcessW.argtypes=[W.LPCWSTR,W.LPWSTR,ctypes.c_void_p,ctypes.c_void_p,W.BOOL,W.DWORD,ctypes.c_void_p,W.LPCWSTR,ctypes.POINTER(Startup),ctypes.POINTER(Process)]
K.WaitForSingleObject.argtypes=[W.HANDLE,W.DWORD]
K.GetExitCodeProcess.argtypes=[W.HANDLE,ctypes.POINTER(W.DWORD)]
K.TerminateProcess.argtypes=[W.HANDLE,W.UINT]
K.SetHandleInformation.argtypes=[W.HANDLE,W.DWORD,W.DWORD]
K.CloseHandle.argtypes=[W.HANDLE]

def run(args,cwd,output,timeout=60,extra_env=None):
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=False)
    name='MickeyABC.Tests.'+str(os.getpid())
    desk=U.CreateDesktopW(name,None,None,0,0x10000000,None)
    if not desk:raise ctypes.WinError(ctypes.get_last_error())
    env=dict(os.environ,SDL_VIDEODRIVER='dummy',SDL_AUDIODRIVER='dummy',MICKEY_COMPANION_DATA=str(output/'preferences'))
    env['PATH']=str(Path(__file__).resolve().parents[1]/'Game')+os.pathsep+env.get('PATH','')
    if extra_env:env.update(extra_env)
    started=time.monotonic();code=W.DWORD(1)
    pi=Process()
    try:
        with (output/'process.log').open('wb') as log:
            handle=msvcrt.get_osfhandle(log.fileno());K.SetHandleInformation(handle,1,1)
            si=Startup();si.cb=ctypes.sizeof(si);si.desktop=name;si.flags=0x100;si.stdout=si.stderr=handle
            block=ctypes.create_unicode_buffer(''.join(k+'='+v+'\0' for k,v in sorted(env.items()))+'\0')
            command=ctypes.create_unicode_buffer(subprocess.list2cmdline([str(x) for x in args]))
            if not K.CreateProcessW(None,command,None,None,True,0x08004400,block,str(cwd),ctypes.byref(si),ctypes.byref(pi)):
                raise ctypes.WinError(ctypes.get_last_error())
            if K.WaitForSingleObject(pi.process,int(timeout*1000))!=0:
                K.TerminateProcess(pi.process,124);raise subprocess.TimeoutExpired(args,timeout)
            K.GetExitCodeProcess(pi.process,ctypes.byref(code))
    finally:
        if pi.thread:K.CloseHandle(pi.thread)
        if pi.process:K.CloseHandle(pi.process)
        U.CloseDesktop(desk)
        (output/'isolation.json').write_text(json.dumps(dict(exit_code=code.value,elapsed_seconds=round(time.monotonic()-started,3),desktop=name,separate_desktop=True,switched_input_desktop=False,video_driver=env['SDL_VIDEODRIVER'],audio_driver=env['SDL_AUDIODRIVER']),indent=2))
    return code.value
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',required=True);ap.add_argument('--timeout',type=int,default=60);ap.add_argument('command',nargs=argparse.REMAINDER);a=ap.parse_args()
    cmd=a.command[1:] if a.command[:1]==['--'] else a.command
    return run(cmd,Path(__file__).resolve().parents[1],a.output,a.timeout)
if __name__=='__main__':raise SystemExit(main())

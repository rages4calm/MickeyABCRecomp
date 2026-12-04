using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using Companion.Launcher.Core;
using Microsoft.Win32.SafeHandles;

// The store tracks the CLI process. Closing it must also stop its native game
// or setup tools, including while an update is preparing a new build.
internal static class DirectRun
{
    public static int Run(LaunchPlan plan)
    {
        using var job=CreateJobObject(IntPtr.Zero,null);
        if(job.IsInvalid)throw new Win32Exception();
        var limits=new JobLimits();
        limits.Basic.LimitFlags=0x2000; // JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if(!SetInformationJobObject(job,9,ref limits,(uint)Marshal.SizeOf<JobLimits>()))throw new Win32Exception();

        var info=new ProcessStartInfo(plan.Executable){
            WorkingDirectory=plan.WorkingDirectory,UseShellExecute=false,CreateNoWindow=true,
            RedirectStandardOutput=true,RedirectStandardError=true
        };
        foreach(var arg in plan.Arguments)info.ArgumentList.Add(arg);
        if(plan.Environment is not null)foreach(var (key,value) in plan.Environment)info.Environment[key]=value;
        using var child=Process.Start(info)??throw new IOException("Could not start "+Path.GetFileName(plan.Executable));
        if(!AssignProcessToJobObject(job,child.SafeHandle)&&!child.HasExited){
            var error=new Win32Exception();
            child.Kill(true);
            throw error;
        }
        var stdout=child.StandardOutput.BaseStream.CopyToAsync(Console.OpenStandardOutput());
        var stderr=child.StandardError.BaseStream.CopyToAsync(Console.OpenStandardError());
        child.WaitForExit();
        Task.WhenAll(stdout,stderr).GetAwaiter().GetResult();
        return child.ExitCode;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct BasicLimits {
        public long ProcessTime,JobTime;
        public uint LimitFlags;
        public nuint MinWorkingSet,MaxWorkingSet;
        public uint ActiveProcesses;
        public nuint Affinity;
        public uint Priority,SchedulingClass;
    }
    [StructLayout(LayoutKind.Sequential)]
    private struct JobLimits {
        public BasicLimits Basic;
        public ulong ReadOps,WriteOps,OtherOps,ReadBytes,WriteBytes,OtherBytes;
        public nuint ProcessMemory,JobMemory,PeakProcessMemory,PeakJobMemory;
    }
    [DllImport("kernel32",CharSet=CharSet.Unicode,SetLastError=true)]
    private static extern SafeFileHandle CreateJobObject(IntPtr attributes,string? name);
    [DllImport("kernel32",SetLastError=true)]
    private static extern bool SetInformationJobObject(SafeFileHandle job,int infoClass,ref JobLimits limits,uint length);
    [DllImport("kernel32",SetLastError=true)]
    private static extern bool AssignProcessToJobObject(SafeFileHandle job,SafeProcessHandle process);
}

using Companion.Launcher.Windows;
using Companion.Launcher.Core;

internal static class Program
{
    [STAThread]
    private static int Main(string[] args)
    {
        try {
            var adapter=new GameAdapter();
            if(args.Length==0||args[0]=="--smoke-test"){
                Application.Idle += SetWindowIcon;
                return CompanionApplication.Run(adapter,args);
            }
            if(args[0]=="--help"){
                Console.WriteLine("Open with no arguments for Companion.\n"+
                    "--prepare [--source FOLDER_OR_ZIP]   Verify originals and build locally.\n"+
                    "--no-launcher [native options]       Start the game with saved settings.\n"+
                    "Game/MickeyABC.exe --help            List native options.");
                return 0;
            }
            if(args[0]=="--prepare"){
                string? source=args switch {
                    ["--prepare"]=>null,
                    ["--prepare","--source",var path] when path.Length>0=>path,
                    ["--prepare",var value] when value.StartsWith("--source=",StringComparison.Ordinal) && value.Length>9=>value[9..],
                    _=>throw new ArgumentException("Usage: --prepare [--source FOLDER_OR_ZIP]")
                };
                Console.WriteLine("progress 0.02 Checking original files and local build");
                var code=DirectRun.Run(GameAdapter.Preparation(source));
                if(code==0)Console.WriteLine("progress 1 Ready to play");
                return code;
            }
            if(args[0]=="--no-launcher"){
                var profile=adapter.Profiles.Single();
                var values=adapter.ReadSettings(profile).Values;
                var ready=adapter.CheckReady(profile,values);
                if(!ready.Ready)throw new IOException(ready.Summary+" For direct setup, use --prepare --source FOLDER_OR_ZIP.");
                var plan=adapter.BuildLaunchPlan(profile,values,false);
                return DirectRun.Run(plan with { Arguments=plan.Arguments.Concat(args.Skip(1)).ToArray() });
            }
            throw new ArgumentException("Unknown option. Use --help.");
        } catch(Exception ex) {
            Console.Error.WriteLine(ex.Message);
            return 1;
        }
    }

    private static void SetWindowIcon(object? sender, EventArgs args)
    {
        var icon=System.Drawing.Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        foreach(Form form in Application.OpenForms)
            form.Icon=icon;
        Application.Idle -= SetWindowIcon;
    }
}

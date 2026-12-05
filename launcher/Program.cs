using Companion.Launcher.Windows;
using Companion.Launcher.Core;

internal static class Program
{
    [STAThread]
    private static int Main(string[] args)
    {
        try {
            var adapter=new GameAdapter();
            if(args.Length==0||args[0]=="--import"){
                Application.SetHighDpiMode(HighDpiMode.PerMonitorV2);
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                var profile=adapter.Profiles.Single();
                if(args.Length>0||!adapter.CheckReady(profile,adapter.ReadSettings(profile).Values).Ready){
                    using var setup=new SetupForm(adapter);
                    if(setup.ShowDialog()!=DialogResult.OK)return 0;
                    return DirectRun.Run(adapter.BuildLaunchPlan(profile,adapter.ReadSettings(profile).Values,false));
                }
                Application.Idle += SetWindowIcon;
                using var companion=new LauncherForm(new LauncherController(adapter));
                Application.Run(companion);
                return 0;
            }
            if(args[0]=="--smoke-test"){
                var result=CompanionApplication.Run(adapter,args);
                if(result==0&&args.Length>1)SetupForm.RenderSmokeTest(adapter,args[1]);
                return result;
            }
            if(args[0]=="--help"){
                Console.WriteLine("Open with no arguments for Companion.\n"+
                    "--import                            Choose a download or folder and set up.\n"+
                    "--prepare [--source FILE_OR_FOLDER]  Unpack originals and build locally.\n"+
                    "--no-launcher [native options]       Start the game with saved settings.\n"+
                    "Game/MickeyABC.exe --help            List native options.");
                return 0;
            }
            if(args[0]=="--prepare"){
                string? source=args switch {
                    ["--prepare"]=>null,
                    ["--prepare","--source",var path] when path.Length>0=>path,
                    ["--prepare",var value] when value.StartsWith("--source=",StringComparison.Ordinal) && value.Length>9=>value[9..],
                    _=>throw new ArgumentException("Usage: --prepare [--source FILE_OR_FOLDER]")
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
                if(!ready.Ready)throw new IOException(ready.Summary+" For direct setup, use --prepare --source FILE_OR_FOLDER.");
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

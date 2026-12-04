using System.Text.Json;
using System.Security.Cryptography;
using Companion.Launcher.Core;

public sealed class GameAdapter : JsonGameAdapterBase
{
    private static string FindInstallRoot()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir is not null; dir = dir.Parent)
            if (File.Exists(Path.Combine(dir.FullName, "recomp.json"))) return dir.FullName;
        return AppContext.BaseDirectory;
    }
    public static string InstallRoot { get; } = FindInstallRoot();
    public static string? ManagedData {
        get {
            var configured=Environment.GetEnvironmentVariable("RECOMPLAUNCHER_DATA");
            if(!string.IsNullOrWhiteSpace(configured))return Path.GetFullPath(configured);
            var adjacent=Path.Combine(InstallRoot,"recompdata");
            return Directory.Exists(adjacent)?adjacent:null;
        }
    }
    private static readonly GameDefinition Game = new(
        "mickey-abc", "Mickey's ABC's: A Day at the Fair",
        "Explore Mickey's house and the fair, one letter at a time. Shaded original artwork, native sound, and no code puzzle.",
        new OptionDefinition[] {
            new("setup.source", "Game files", "Original game folder or ZIP", OptionKind.Text,
                OptionValue.From(Path.Combine(InstallRoot,"game_data","vga")),
                "Use the shaded edition containing MICKPVGA.EXE. Apply this path, then run Setup to verify your files and build the game."),
            new("display.window", "Display", "Window size", OptionKind.Choice, OptionValue.From("1280x720"),
                "Expanded view uses 16:9 during play. Titles retain their original proportions.", Choices: new[]{new ChoiceItem("960x720","960 x 720"),new ChoiceItem("1280x720","1280 x 720"),new ChoiceItem("1920x1080","1920 x 1080")}),
            new("display.fullscreen", "Display", "Start fullscreen", OptionKind.Boolean, OptionValue.From(false), "F11 switches fullscreen during play."),
            new("display.widescreen", "Display", "Expanded widescreen", OptionKind.Boolean, OptionValue.From(true), "Shows more original scenery without stretching Mickey. Indoor views show only the current floor. Turn off for original 4:3."),
            new("display.integer", "Display", "Integer scaling with square pixels", OptionKind.Boolean, OptionValue.From(false), "Off preserves the original pixel proportions. On uses whole pixel multiples."),
            new("game.fast_transitions", "Game", "Faster scrolling transitions", OptionKind.Boolean, OptionValue.From(true), "Shortens frame waits while the camera moves, without changing music or voice rates. Ctrl+T toggles this during play."),
            new("game.speed", "Game", "Game speed", OptionKind.Choice, OptionValue.From("1"), "Speeds animation and music timing; voices retain their sample rate. Tab switches between 1x and 2x.",
                Choices: new[]{new ChoiceItem("1","1x"),new ChoiceItem("1.5","1.5x"),new ChoiceItem("2","2x")}),
            new("audio.music_volume", "Audio", "Music volume", OptionKind.Choice, OptionValue.From("100"),
                "Lower the FM music to hear Mickey more clearly. The original digitized voices and sounds keep their volume.",
                Choices: new[]{new ChoiceItem("100","100% (original)"),new ChoiceItem("75","75%"),new ChoiceItem("50","50%"),new ChoiceItem("25","25%"),new ChoiceItem("0","Off")}),
            new("audio.mute", "Audio", "Mute sound", OptionKind.Boolean, OptionValue.From(false), "Original FM music and digitized sound. Ctrl+M toggles mute during play.")
        }, HasSetup:true, Branding:new LauncherTheme("#11152B","#1E2444","#F2CF59","#F5F4EF","#BFC7DE"));

    public GameAdapter(string? dataRoot=null) : base(Game,
        new[]{new ProfileDescriptor("original","Original shaded edition","vga-1992-en")},
        dataRoot ?? Environment.GetEnvironmentVariable("MICKEY_COMPANION_DATA") ??
        (ManagedData is string managed ? Path.Combine(managed,"companion") : CompanionDataPaths.DesktopRoot())) { }

    private static string Engine => File.Exists(Path.Combine(InstallRoot,"Game","MickeyABC.exe"))
        ? Path.Combine(InstallRoot,"Game","MickeyABC.exe") : Path.Combine(InstallRoot,"build","MickeyABC.exe");
    private static string Value(IReadOnlyDictionary<string,JsonElement> values,string key) =>
        (values.TryGetValue(key,out var value)?value:Game.Options.Single(o=>o.Id==key).DefaultValue).ToString();

    public override Readiness CheckReady(ProfileDescriptor profile,IReadOnlyDictionary<string,JsonElement> values)
    {
        if(!File.Exists(Engine)||!File.Exists(Path.Combine(InstallRoot,"generated","image.bin"))
            ||!File.Exists(Path.Combine(InstallRoot,"generated","indoor-rooms.bin"))
            ||!File.Exists(Path.Combine(InstallRoot,".local","native-build.id")))
            return new(false,"Choose your original game folder or ZIP, Apply, then run Setup.");
        try {
            using var manifest=JsonDocument.Parse(File.ReadAllText(Path.Combine(InstallRoot,"asset-manifest.json")));
            foreach(var entry in manifest.RootElement.GetProperty("files").EnumerateObject()) {
                var file=Path.Combine(InstallRoot,"game_data","vga",entry.Name);
                if(!File.Exists(file)||new FileInfo(file).Length!=entry.Value.GetProperty("size").GetInt64())
                    return new(false,$"Original file {entry.Name} is missing or damaged. Run Setup.");
                using var stream=File.OpenRead(file);
                if(!Convert.ToHexString(SHA256.HashData(stream)).Equals(entry.Value.GetProperty("sha256").GetString(),StringComparison.OrdinalIgnoreCase))
                    return new(false,$"Original file {entry.Name} does not match this edition. Run Setup.");
            }
        } catch(IOException) { return new(false,"Game files could not be verified. Run Setup."); }
          catch(JsonException) { return new(false,"Asset manifest is damaged. Download the project source again."); }
        return new(true,"Ready to explore. Press a letter to play, F2 to repeat it, or F10 for settings.");
    }
    public override LaunchPlan BuildLaunchPlan(ProfileDescriptor profile,IReadOnlyDictionary<string,JsonElement> values,bool resume)
    {
        var args=new List<string>{"--data",Path.Combine(InstallRoot,"game_data","vga"),"--window",Value(values,"display.window"),"--speed",Value(values,"game.speed")};
        if(bool.Parse(Value(values,"display.fullscreen"))||Environment.GetEnvironmentVariable("RECOMPLAUNCHER_MODE")=="bigpicture")args.Add("--fullscreen");
        if(bool.Parse(Value(values,"display.integer")))args.Add("--integer");
        if(bool.Parse(Value(values,"display.widescreen")))args.Add("--widescreen");
        if(!bool.Parse(Value(values,"game.fast_transitions")))args.Add("--slow-transitions");
        if(bool.Parse(Value(values,"audio.mute")))args.Add("--mute");
        args.Add("--music-volume");args.Add(Value(values,"audio.music_volume"));
        return new(Engine,InstallRoot,args);
    }
    public static LaunchPlan Preparation(string? source)
    {
        var powershell=Path.Combine(Environment.SystemDirectory,"WindowsPowerShell","v1.0","powershell.exe");
        var args=new List<string>{"-NoProfile","-ExecutionPolicy","Bypass","-File",Path.Combine(InstallRoot,"tools","setup.ps1"),"-SkipLauncher","-OnlyIfNeeded"};
        if(source is not null) {
            args.Add("-Game");
            args.Add(Path.GetFullPath(source));
        }
        Dictionary<string,string>? env=ManagedData is string managed ? new() {["RECOMPLAUNCHER_DATA"]=managed} : null;
        return new(powershell,InstallRoot,args,env);
    }
    public override async Task SetupAsync(ProfileDescriptor profile,IProgress<OperationProgress>? progress,CancellationToken token)
    {
        var source=Value(ReadSettings(profile).Values,"setup.source").Trim().Trim('"');
        if(!Directory.Exists(source)&&!File.Exists(source)){
            if(source==Path.Combine(InstallRoot,"game_data","vga")&&ManagedData is string managed
               &&Directory.Exists(Path.Combine(managed,"original-vga")))source=Path.Combine(managed,"original-vga");
            else throw new IOException("Choose an existing original game folder or ZIP, then Apply.");
        }
        progress?.Report(new("Verifying your game files and preparing the native build. First setup downloads verified development tools.",null));
        var result=await SetupProcessRunner.RunAsync(Preparation(source),token);
        if(result.ExitCode!=0)throw new IOException("Setup could not finish. "+result.StandardError+"\n"+result.StandardOutput);
        progress?.Report(new("Game files verified. Ready to play.",1));
    }
}

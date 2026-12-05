using System.Text.Json;
using Companion.Launcher.Core;

internal static class Program
{
    [STAThread]
    private static int Main(string[] args)
    {
        // This test is only launched through tools/hidden_run.py.
        var output=Path.GetFullPath(args[0]);Directory.CreateDirectory(output);
        Application.SetHighDpiMode(HighDpiMode.PerMonitorV2);
        Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
        var adapter=new GameAdapter(Path.Combine(output,"preferences"));
        var profile=adapter.Profiles.Single();var snapshot=adapter.ReadSettings(profile);
        var values=adapter.Definition.Options.ToDictionary(o=>o.Id,o=>o.DefaultValue);
        values["audio.music_volume"]=OptionValue.From("50");adapter.ApplySettings(profile,values,snapshot.Revision);
        using var form=new SetupForm(adapter);
        var failed=false;
        form.Shown+=async(_,_)=>{
            try{
                form.SelectSource(args[1]);await form.PrepareAsync();Application.DoEvents();
                using var image=new Bitmap(form.Width,form.Height);
                form.DrawToBitmap(image,new Rectangle(Point.Empty,form.Size));image.Save(Path.Combine(output,"result.png"));
                var controls=All(form).ToArray();
                var expected=args[2]=="success";
                var play=controls.OfType<Button>().Any(b=>b.Text=="&Play"&&b.Enabled);
                var ready=adapter.CheckReady(profile,adapter.ReadSettings(profile).Values).Ready;
                var settingPreserved=adapter.ReadSettings(profile).Values["audio.music_volume"].ToString()=="50";
                if(play!=expected||!settingPreserved)throw new Exception("Unexpected setup controls or changed preferences.");
                if(expected&&!ready)throw new Exception("Setup said Play before the game was ready.");
                if(!expected&&!controls.OfType<LinkLabel>().Any(l=>l.Text=="View setup log"&&l.Visible))throw new Exception("Failed setup did not offer its log.");
                var receipt=JsonSerializer.Serialize(new{passed=true,play,ready,settingPreserved,source=args[1],expected},new JsonSerializerOptions{WriteIndented=true});
                File.WriteAllText(Path.Combine(output,"receipt.json"),receipt);Console.WriteLine(receipt);
            }catch(Exception ex){Console.Error.WriteLine(ex);failed=true;}
            finally{form.Close();}
        };
        Application.Run(form);return failed?1:0;
    }
    private static IEnumerable<Control> All(Control parent){foreach(Control child in parent.Controls){yield return child;foreach(var item in All(child))yield return item;}}
}

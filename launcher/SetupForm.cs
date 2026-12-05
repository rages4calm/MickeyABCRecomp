using System.Diagnostics;
using Companion.Launcher.Core;

// Game-owned first-run screen. It uses the same adapter and importer as Easy Setup.
internal sealed class SetupForm : Form
{
    private readonly GameAdapter adapter;
    private readonly TextBox source=new(){Dock=DockStyle.Fill,AllowDrop=true,AccessibleName="Original game download or folder"};
    private readonly Button choose=new(){Text="Choose &download…",AutoSize=true,Padding=new(12,6,12,6)};
    private readonly Button folder=new(){Text="Use a game &folder…",AutoSize=true,Padding=new(12,6,12,6)};
    private readonly Button setup=new(){Text="&Set up game",AutoSize=true,Padding=new(22,8,22,8),Enabled=false};
    private readonly Button close=new(){Text="Close",AutoSize=true,Padding=new(12,8,12,8)};
    private readonly Label status=new(){Text="Select your download to get started.",AutoSize=true,MaximumSize=new(590,0)};
    private readonly ProgressBar progress=new(){Dock=DockStyle.Fill,Height=10,Visible=false};
    private readonly LinkLabel log=new(){Text="View setup log",AutoSize=true,Visible=false};
    private CancellationTokenSource? cancellation;
    private bool preparing,completed,closeAfterCancel;
    private readonly Color background=ColorTranslator.FromHtml("#11152B");
    private readonly Color surface=ColorTranslator.FromHtml("#1E2444");
    private readonly Color foreground=ColorTranslator.FromHtml("#F5F4EF");
    private readonly Color muted=ColorTranslator.FromHtml("#BFC7DE");
    private readonly Color accent=ColorTranslator.FromHtml("#F2CF59");

    public SetupForm(GameAdapter adapter)
    {
        this.adapter=adapter;
        Text="Set up Mickey’s ABC’s";Font=new Font("Segoe UI",10);
        AutoScaleMode=AutoScaleMode.Dpi;ClientSize=new(660,450);MinimumSize=Size;
        StartPosition=FormStartPosition.CenterScreen;BackColor=background;ForeColor=foreground;
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        AllowDrop=true;
        var layout=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=1,Padding=new(30,26,30,22),RowCount=10};
        layout.ColumnStyles.Add(new(SizeType.Percent,100));
        for(var i=0;i<9;i++)layout.RowStyles.Add(new(SizeType.AutoSize));
        layout.RowStyles.Add(new(SizeType.Percent,100));
        Controls.Add(layout);
        layout.Controls.Add(new Label{Text="Mickey’s ABC’s",Font=new Font(Font.FontFamily,23,FontStyle.Bold),AutoSize=true,Margin=new(0,0,0,8)},0,0);
        layout.Controls.Add(new Label{Text="Choose the original download. We’ll unpack it and prepare the native game for you.",AutoSize=true,MaximumSize=new(590,0),Margin=new(0,0,0,16)},0,1);
        var buttons=new FlowLayoutPanel{AutoSize=true,Dock=DockStyle.Fill,Margin=new(0,0,0,8),WrapContents=true};
        buttons.Controls.Add(choose);buttons.Controls.Add(folder);layout.Controls.Add(buttons,0,2);
        source.BackColor=surface;source.ForeColor=foreground;source.BorderStyle=BorderStyle.FixedSingle;source.Margin=new(0,0,0,7);
        layout.Controls.Add(source,0,3);
        layout.Controls.Add(new Label{Text="Or drop your .7z or .zip here. No manual extraction needed.",ForeColor=muted,AutoSize=true,Margin=new(0,0,0,14)},0,4);
        var archive=new LinkLabel{Text="Download the original game archive (Internet Archive)",AutoSize=true,LinkColor=accent,ActiveLinkColor=foreground,VisitedLinkColor=accent,Margin=new(0,0,0,18)};
        archive.LinkClicked+=(_,_)=>Open("https://archive.org/download/000668-MickeysAbcADayAtTheFair/000668_mickeys_abc.7z");layout.Controls.Add(archive,0,5);
        status.Margin=new(0,0,0,8);layout.Controls.Add(status,0,6);progress.Margin=new(0,0,0,8);layout.Controls.Add(progress,0,7);
        log.LinkColor=accent;log.ActiveLinkColor=foreground;log.VisitedLinkColor=accent;
        log.LinkClicked+=(_,_)=>Open(GameAdapter.SetupLog);layout.Controls.Add(log,0,8);
        var actions=new FlowLayoutPanel{Dock=DockStyle.Bottom,AutoSize=true,FlowDirection=FlowDirection.RightToLeft,Margin=new(0,18,0,0),WrapContents=false};
        actions.Controls.Add(close);actions.Controls.Add(setup);layout.Controls.Add(actions,0,9);
        foreach(var button in new[]{choose,folder,close})Style(button,surface,foreground);
        Style(setup,accent,background);AcceptButton=setup;CancelButton=close;
        choose.Click+=(_,_)=>{
            using var picker=new OpenFileDialog{Title="Choose your original Mickey’s ABC’s download",CheckFileExists=true,Multiselect=false,
                Filter="Game downloads (*.7z;*.zip)|*.7z;*.zip|Floppy images (*.img)|*.img|All files (*.*)|*.*"};
            if(picker.ShowDialog(this)==DialogResult.OK)SelectSource(picker.FileName);
        };
        folder.Click+=(_,_)=>{
            using var picker=new FolderBrowserDialog{Description="Choose the complete original game folder",UseDescriptionForTitle=true};
            if(picker.ShowDialog(this)==DialogResult.OK)SelectSource(picker.SelectedPath);
        };
        source.TextChanged+=(_,_)=>{if(!preparing&&!completed){setup.Enabled=Exists(source.Text);status.Text=setup.Enabled?"Ready to set up. First setup downloads the build tools.":"Select your download to get started.";}};
        void Drag(object? sender,DragEventArgs e){e.Effect=!preparing&&!completed&&e.Data?.GetData(DataFormats.FileDrop) is string[]{Length:1}?DragDropEffects.Copy:DragDropEffects.None;}
        void Drop(object? sender,DragEventArgs e){if(!preparing&&!completed&&e.Data?.GetData(DataFormats.FileDrop) is string[]{Length:1} paths)SelectSource(paths[0]);}
        DragEnter+=Drag;DragDrop+=Drop;source.DragEnter+=Drag;source.DragDrop+=Drop;
        setup.Click+=async(_,_)=>{if(completed){DialogResult=DialogResult.OK;Close();}else await PrepareAsync();};
        close.Click+=(_,_)=>{if(preparing){cancellation?.Cancel();close.Enabled=false;status.Text="Stopping setup…";}else Close();};
        FormClosing+=(_,e)=>{if(preparing){e.Cancel=true;closeAfterCancel=true;cancellation?.Cancel();status.Text="Stopping setup…";}};
        var profile=adapter.Profiles.Single();
        var saved=adapter.ReadSettings(profile).Values;
        if(saved.TryGetValue("setup.source",out var previous)&&Exists(previous.ToString()))SelectSource(previous.ToString());
    }

    private static bool Exists(string value)=>File.Exists(value.Trim().Trim('"'))||Directory.Exists(value.Trim().Trim('"'));
    private static void Style(Button button,Color back,Color text){
        button.FlatStyle=FlatStyle.Flat;button.FlatAppearance.BorderColor=ColorTranslator.FromHtml("#7E8BB6");button.BackColor=back;button.ForeColor=text;
    }
    private void Open(string path){try{Process.Start(new ProcessStartInfo(path){UseShellExecute=true});}catch(Exception ex){status.Text="Could not open this link: "+ex.Message;}}
    internal void SelectSource(string path){source.Text=path;}

    internal async Task PrepareAsync()
    {
        if(preparing||completed||!Exists(source.Text))return;
        preparing=true;source.Enabled=choose.Enabled=folder.Enabled=setup.Enabled=false;
        close.Text="Cancel";log.Visible=false;status.ForeColor=foreground;
        progress.Visible=true;progress.Style=ProgressBarStyle.Marquee;
        cancellation=new CancellationTokenSource();
        try{
            var profile=adapter.Profiles.Single();var current=adapter.ReadSettings(profile);
            var values=adapter.Definition.Options.ToDictionary(o=>o.Id,o=>o.DefaultValue);
            foreach(var (key,value) in current.Values)values[key]=value;
            values["setup.source"]=OptionValue.From(Path.GetFullPath(source.Text.Trim().Trim('"')));
            adapter.ApplySettings(profile,values,current.Revision);
            var reporter=new Progress<OperationProgress>(update=>{
                if(!preparing||IsDisposed)return;
                status.Text=update.Detail;
                if(update.Fraction is double fraction){progress.Style=ProgressBarStyle.Continuous;progress.Value=Math.Clamp((int)(fraction*100),0,100);}
            });
            await adapter.SetupAsync(profile,reporter,cancellation.Token);
            completed=true;status.Text="Ready to explore. Press Play to start Mickey’s ABC’s.";
            progress.Visible=false;setup.Text="&Play";setup.Enabled=true;
        }catch(OperationCanceledException){status.Text="Setup stopped. You can try again whenever you’re ready.";progress.Visible=false;}
        catch(Exception ex){status.Text=ex.Message;status.ForeColor=ColorTranslator.FromHtml("#FFB9AE");progress.Visible=false;}
        finally{
            preparing=false;cancellation.Dispose();cancellation=null;close.Text="Close";close.Enabled=true;
            log.Visible=File.Exists(GameAdapter.SetupLog);
            if(!completed){source.Enabled=choose.Enabled=folder.Enabled=true;setup.Enabled=Exists(source.Text);}
            if(closeAfterCancel)Close();
        }
    }

    internal static void RenderSmokeTest(GameAdapter adapter,string destination)
    {
        using var form=new SetupForm(adapter);form.Show();Application.DoEvents();
        using var bitmap=new Bitmap(form.Width,form.Height);form.DrawToBitmap(bitmap,new Rectangle(Point.Empty,form.Size));
        bitmap.Save(Path.Combine(destination,"first-setup.png"));form.Close();
    }
}

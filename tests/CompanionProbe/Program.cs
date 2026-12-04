using System.Diagnostics;
using System.Security.Cryptography;
using System.Text.Json;
using Companion.Launcher.Core;

var output=Path.GetFullPath(args[0]);
if(Directory.Exists(output))throw new IOException("Use a fresh probe output directory.");
Directory.CreateDirectory(output);
var adapter=new GameAdapter(Path.Combine(output,"preferences"));var profile=adapter.Profiles.Single();
var values=adapter.Definition.Options.ToDictionary(o=>o.Id,o=>o.DefaultValue);
values["game.speed"]=OptionValue.From("1.5");values["audio.mute"]=OptionValue.From(true);
if(args.Length==3&&args[1]=="--setup")values["setup.source"]=OptionValue.From(Path.GetFullPath(args[2]));
var initial=adapter.ReadSettings(profile);adapter.ApplySettings(profile,values,initial.Revision);
var applied=adapter.ReadSettings(profile);
if(applied.Values["game.speed"].ToString()!="1.5")throw new Exception("Settings did not round trip.");
if(args.Length==3&&args[1]=="--setup"){
 using var setupTimeout=new CancellationTokenSource(TimeSpan.FromMinutes(5));
 await adapter.SetupAsync(profile,null,setupTimeout.Token);
}
var readiness=adapter.CheckReady(profile,applied.Values);if(!readiness.Ready)throw new IOException(readiness.Summary);
var plan=adapter.BuildLaunchPlan(profile,applied.Values,false);
var info=new ProcessStartInfo(plan.Executable){WorkingDirectory=plan.WorkingDirectory,UseShellExecute=false,RedirectStandardOutput=true,RedirectStandardError=true,CreateNoWindow=true};
foreach(var value in plan.Arguments)info.ArgumentList.Add(value);
foreach(var value in new[]{"--headless","--seconds","3","--screenshot",Path.Combine(output,"title.bmp")})info.ArgumentList.Add(value);
info.Environment["SDL_VIDEODRIVER"]="dummy";info.Environment["SDL_AUDIODRIVER"]="dummy";
var original=Path.Combine(GameAdapter.InstallRoot,"game_data","vga","MICKPVGA.EXE");
string Hash(string file)=>Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(file)));
var before=Hash(original);
using var process=Process.Start(info)??throw new IOException("Process did not start.");
var stdout=process.StandardOutput.ReadToEndAsync();var stderr=process.StandardError.ReadToEndAsync();
using var timeout=new CancellationTokenSource(TimeSpan.FromSeconds(15));
try{await process.WaitForExitAsync(timeout.Token);}catch{process.Kill(true);throw;}
var log=await stdout+"\n"+await stderr;File.WriteAllText(Path.Combine(output,"engine.log"),log);
var bmp=File.ReadAllBytes(Path.Combine(output,"title.bmp"));
var offset=BitConverter.ToInt32(bmp,10);
if(BitConverter.ToInt32(bmp,18)!=320 || BitConverter.ToInt32(bmp,22)!=200 ||
   BitConverter.ToUInt16(bmp,28)!=32 || offset<54 || bmp.Length-offset!=320*200*4)
    throw new InvalidDataException("Unexpected dimensions or format in native title capture.");
// The reviewed shaded title's SDL bitmap, excluding the variable BMP header.
var titlePixelHash=Convert.ToHexString(SHA256.HashData(bmp.AsSpan(offset))).ToLowerInvariant();
var titleMatches=titlePixelHash=="e507f0029c6f2c679b012cd7c0a2381b70989b1eeddb26918478fcf247d2ca93";
var passed=process.ExitCode==0&&titleMatches&&before==Hash(original)&&log.Contains("status=0")&&plan.Arguments.Contains("--mute");
var receipt=JsonSerializer.Serialize(new{passed,process.ExitCode,originalFilesUnchanged=before==Hash(original),titleMatches,titlePixelHash,plan.Arguments,plan.WorkingDirectory,dummyVideo=true,dummyAudio=true,scope="Actual Companion settings and launch plan; bounded boot compared with the shaded title"},new JsonSerializerOptions{WriteIndented=true});
File.WriteAllText(Path.Combine(output,"receipt.json"),receipt);Console.WriteLine(receipt);
return passed?0:1;

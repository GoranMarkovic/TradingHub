using System.Text.Json;
using TradingHub.Web;
using Microsoft.EntityFrameworkCore;
namespace TradingHub;
public class Engine(IConfiguration config,Promotion policy):ITradingEngine
{
    string PathFor(Run run,string file)=>Path.Combine(config["CONTROL"]??"/control", $"{run.Slot}-{file}.json");
    public void Apply(Run run)
    {
        var path=PathFor(run,"command");
        var proof=policy.Production?policy.Proof(JsonSerializer.Deserialize<Bot>(run.Config)!):null;
        if(policy.Production && proof==null)
        {
            File.Delete(path);
            run.Status="Approval required";
            return;
        }
        File.WriteAllText(path+".tmp",JsonSerializer.Serialize(new {run.Id,run.Config,run.Desired,run.End,Proof=proof,Until=DateTime.UtcNow.AddSeconds(60)}));
        File.Move(path+".tmp",path,true);
    }
    public Report? Read(Run run)
    {
        var path=PathFor(run,"report");
        if(!File.Exists(path)) return null;
        var report=JsonSerializer.Deserialize<Report>(File.ReadAllText(path));
        return report?.Id==run.Id ? report:null;
    }
}
public class Sync(IDbContextFactory<HubDb> factory,ITradingEngine engine,ILogger<Sync> log):BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken token)
    {
        while(!token.IsCancellationRequested)
        {
            try
            {
                await using var db=await factory.CreateDbContextAsync(token);
                foreach(var r in await db.Runs.Where(x=>x.Slot!=null).ToListAsync(token))
                {
                    var now=DateTime.UtcNow;
                    var report=engine.Read(r);
                    if(report==null || now-report.At>TimeSpan.FromSeconds(45))
                        r.Status=now-r.Started>TimeSpan.FromMinutes(2)?"Offline":"Starting";
                    else
                    {
                        r.Status=report.Status;
                        r.Seen=report.At.ToUniversalTime();
                        if(report.Status is "Running" or "Paused")
                        {
                            r.Data=JsonSerializer.Serialize(report.Trades);
                            var equity=JsonSerializer.Deserialize<Bot>(r.Config)!.Balance+report.Trades.Sum(t=>t.Profit);
                            var last=await db.Points.Where(p=>p.RunId==r.Id).MaxAsync(p=>(DateTime?)p.At,token);
                            if(last==null || (now-last.Value).TotalSeconds>=60)
                                db.Points.Add(new Point{RunId=r.Id,At=now,Equity=equity});
                        }
                    }
                    if(r.End<=now && r.Desired=="Running") r.Desired="Paused";
                    engine.Apply(r);
                }
                await db.SaveChangesAsync(token);
            }
            catch(Exception e){ log.LogError(e,"Engine sync failed"); }
            await Task.Delay(15000,token);
        }
    }
}


using System.Text.Json;
namespace TradingHub.Web;

public static class Jobs
{
    public static readonly int[] Periods=[30,90,180,365];
    public static Bot Pulse(int profile=1,bool open=false)
    {
        var b=Rebound(shared:true);
        b.Name="Pulse "+(open?"Open":Strategies.Profiles[profile]);
        b.Strategy="Pulse";
        Strategies.Apply(b,Strategies.Get(b),profile);
        if(open)b.Parameters["DipRsi"]=50;
        return b;
    }
    public static Bot Rally(int profile=1,bool reduced=false,bool standardBase=false,bool strong=false)
    {
        var b=Rebound(shared:true);
        b.Name="Rally "+(strong?(profile==2?"Strong Pair":"Strong"):reduced?"Reduced":standardBase?"Standard base":Strategies.Profiles[profile]);
        b.Strategy="Rally";
        Strategies.Apply(b,Strategies.Get(b),profile);
        if(reduced)b.Parameters["RallyRisk"]=.2m;
        if(strong)b.Parameters["RallyMin"]=6;
        if(standardBase)b.Parameters["ShareRisk"]=0;
        return b;
    }
    public static Bot Rebound(int profile=1,bool single=false,bool shared=false)
    {
        var b=RecoveryThree();
        b.Name="Rebound "+(shared?"Shared":single?"One":Strategies.Profiles[profile]);
        b.Strategy="Rebound";
        b.StopLoss=b.Target=8;
        b.Positions=single?1:3;
        Strategies.Apply(b,Strategies.Get(b),profile);
        if(shared)b.Parameters["ShareRisk"]=1;
        return b;
    }
    public static Bot Recovery(int profile=1,bool single=false)
    {
        var b=new Bot {Name="Recovery "+(single?"One":Strategies.Profiles[profile]),Strategy="Recovery",
            Positions=single?1:3,
            Pairs="BTC/USDT,ETH/USDT,SOL/USDT,XRP/USDT,BNB/USDT,ADA/USDT",
            CooldownCandles=48,LossCooldownCandles=96,SignalReset=true};
        Strategies.Apply(b,Strategies.Get(b),profile);
        return b;
    }
    public static Bot RecoveryThree(bool core=false)
    {
        var bot=core?Recovery(2,single:true):Recovery();
        bot.Name=core?"Recovery Core":"Recovery Three";
        bot.Pairs="BTC/USDT,ETH/USDT,SOL/USDT";
        return bot;
    }
    public static Bot Rotation(int buy=7,int sell=5,int top=2,decimal fee=0)
    {
        var b=new Bot {Name="Rotation optimizer",Strategy="Rotation",MultiTimeframe=true,
            BtcFilter=true,HourlyRsiFloor=45,AdaptiveAtr=true,AtrStopMultiple=4,
            TrailStartPercent=1,CooldownCandles=1,LossCooldownCandles=8,SignalReset=true};
        Strategies.Apply(b,Strategies.Get(b),1);
        b.Threshold=buy;
        b.Parameters["SellScore"]=sell;
        b.Parameters["TopPairs"]=top;
        b.Parameters["FeeMultiple"]=fee;
        return b;
    }
    public static void Queue(string root,Bot b,int days,bool walkForward=false,bool optimize=false,int version=1)
    {
        if(!Trading.Valid(b)) throw new ArgumentException("Invalid backtest settings");
        var path=Path.Combine(root,Guid.NewGuid()+".job");
        if(!Periods.Contains(days) && !(days==1358 && optimize && version is 5 or 6 or 7))throw new ArgumentOutOfRangeException(nameof(days));
        var job=JsonSerializer.SerializeToNode(b)!.AsObject();
        job["BacktestDays"]=days;
        if(optimize)
        {
            var strategy=version switch {7=>"Pulse",6=>"Rally",5=>"Rebound",4=>"Recovery",_=>"Rotation"};
            if(days==30 || walkForward || b.Strategy!=strategy)throw new ArgumentException("Invalid optimization");
            job["Optimize"]=true;
            if(version is <1 or >7)throw new ArgumentOutOfRangeException(nameof(version));
            if(version>=2)
            {
                job["OptimizerVersion"]=version;
                job["Pairs"]=version>=5?"BTC/USDT,ETH/USDT,SOL/USDT":"BTC/USDT,ETH/USDT,SOL/USDT,XRP/USDT,BNB/USDT,ADA/USDT";
                job["Name"]=version switch {
                    7=>"Pulse v7 · Short horizons",6=>"Rally v6 · BTC upside",5=>"Rebound v5 · BTC regimes",
                    4=>"Recovery v4 · Robustness study",3=>"Optimizer v3 · Risk portfolio",_=>"Optimizer v2 · Bayesian search"};
            }
        }
        if(walkForward)
        {
            if(!b.MultiTimeframe || b.AtrStopMultiple<=0)throw new ArgumentException("Enable the MTF ATR stop.");
            job["WalkForward"]=true;
        }
        job["EndUtc"]=DateTime.UtcNow.ToString("yyyy-MM-dd");
        File.WriteAllText(path+".pending",job.ToJsonString());
        File.Move(path+".pending",path);
    }
}

namespace TradingHub;
public class Bot
{
    public int Id { get; set; }
    public string Name { get; set; } = "Momentum Bot";
    public string Strategy { get; set; } = "Momentum";
    public string Pairs { get; set; } = "BTC/USDT,ETH/USDT,SOL/USDT";
    public string Frame { get; set; } = "15m";
    public decimal Balance { get; set; } = 1000;
    public decimal Stake { get; set; } = 250;
    public int Positions { get; set; } = 3;
    public decimal Fee { get; set; } = 0.1m;
    public decimal StopLoss { get; set; } = 5;
    public decimal Target { get; set; } = 4;
    public decimal DailyLimit { get; set; } = 5;
    public int Threshold { get; set; } = 40;
    public bool Trailing { get; set; }
    public bool MultiTimeframe { get; set; }
    public bool BtcFilter { get; set; }
    public decimal AtrStopMultiple { get; set; }
    public int CooldownCandles { get; set; }
    public int LossCooldownCandles { get; set; }
    public decimal TrailStartPercent { get; set; }
    public bool AdaptiveAtr { get; set; }
    public bool SignalReset { get; set; }
    public int HourlyRsiFloor { get; set; } = 50;
    public decimal VolatilityThreshold { get; set; } = 1;
    public int ReducedStakePercent { get; set; } = 50;
    public bool Archived { get; set; }
    public Dictionary<string,decimal> Parameters { get; set; } = new();
    public Bot Copy()
    {
        var b=(Bot)MemberwiseClone();
        b.Id=0;
        b.Parameters=new(Parameters);
        return b;
    }
}
public class Run
{
    public Guid Id {get;set;} = Guid.NewGuid();
    public int BotId {get;set;}
    public string Config {get;set;} = "";
    public int? Slot {get;set;}
    public string Desired {get;set;} = "Running";
    public DateTime Started {get;set;} = DateTime.UtcNow;
    public DateTime? Seen {get;set;}
    public string Status {get;set;} = "Starting";
    public string Data {get;set;} = "{}";
    public Guid Experiment {get;set;}
    public DateTime? End {get;set;}
}
public class Point
{
    public long Id {get;set;}
    public Guid RunId {get;set;}
    public DateTime At {get;set;}
    public decimal Equity {get;set;}
}
public class Audit
{
    public long Id {get;set;}
    public DateTime At {get;set;} = DateTime.UtcNow;
    public string Message {get;set;} = "";
}
public record Trade(int Id,string Pair,decimal Profit,decimal Fees,string Reason,bool Open,DateTime? Closed);
public record Report(Guid Id, DateTime At,string Status,Trade[] Trades);

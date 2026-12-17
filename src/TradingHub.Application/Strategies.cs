namespace TradingHub;

public record Knob(string Key,string Label,int Fast,int Standard,int Slow,int Min=2,int Max=100,int Scale=1)
{
    public decimal Preset(int profile) => (decimal)(profile switch {0=>Fast,1=>Standard,_=>Slow})/Scale;
    public decimal Read(Bot b) => Key=="Threshold" ? b.Threshold : b.Parameters.GetValueOrDefault(Key,Preset(1));
    public void Write(Bot b,decimal value)
    {
        if(Key=="Threshold") b.Threshold=(int)value;
        else b.Parameters[Key]=value;
    }
}
public record Template(string Name,string Title,string Entry,string Exit,params Knob[] Fields);

public static class Strategies
{
    static readonly Knob Rsi=new("Rsi","RSI period",7,14,21,2,40);
    static readonly Knob Fast=new("Fast","Fast EMA",9,20,30);
    static readonly Knob Slow=new("Slow","Slow EMA",26,50,90);
    static readonly Knob Volume=new("Volume","Minimum relative volume ×",10,15,20,0,50,10);
    public static readonly string[] Profiles=["Fast","Standard","Slow"];
    public static bool IsRecovery(Bot b)=>b.Strategy is "Recovery" or "Rebound" or "Rally" or "Pulse";
    static readonly Knob[] ReboundEntries=[
            new("Threshold","Prior RSI ceiling",20,20,20,5,50),
            new("Drop","24h decline %",6,6,6,1,40),
            new("Window","RSI lookback bars",4,4,4,1,32),
            new("Reclaim","Prior highs to clear",2,2,2,1,12),
            new("Band","Weekly BTC band ±%",3,3,3,1,15),
            new("Drawdown","Low below prior 24h high %",5,5,5,1,40),
            new("Bounce","Close above candle low %",20,20,20,5,80,10),
            new("Volume","Volume vs prior day median ×",6,6,6,2,30),
    ];
    static readonly Knob[] RallyBase=[..ReboundEntries,
            new("ShareRisk","Share volume risk across slots (0 off, 1 on)",1,1,1,0,1),
            new("Hours","Rebound time limit (hours)",24,24,24,1,72),
            new("RiskPct","Rebound risk per entry %",5,5,5,1,10,10),
    ];
    public static readonly Template[] All=[
        new("Pulse","Pulse · confirmed pullbacks",
            "In a BTC rally, look for a dip in the prior hour before RSI returns to 50. For a high-volume rebound, wait for the next close above the signal high. Include BTC/USDT.",
            "Fast, Standard and Slow limit rally positions to 72, 120 and 168 hours. Other positions use the rebound time limit and wallet target.",
            [..RallyBase,
            new("DipRsi","Prior hour RSI ceiling (50 disables)",45,45,45,10,50),
            new("ConfirmVolume","Confirm next close (0 off, 1 on)",1,1,1,0,1),
            new("RallyMode","RSI source (2 BTC, 3 traded pair)",3,3,3,2,3),
            new("RallyMin","Minimum weekly BTC gain %",3,3,3,1,25),
            new("RallyHours","Rally time limit (hours)",72,120,168,1,336),
            new("RallyTarget","Rally take profit %",12,12,12,1,40),
            new("RallyRisk","Rally risk per entry %",5,5,5,1,10,10)]),
        new("Rally","Rally · BTC upside",
            "Keep Rebound entries in flat and falling markets. Above the positive weekly BTC band require relative strength and a breakout or RSI confirmation. Include BTC/USDT.",
            "Rally trades have a separate target and time limit. Other trades use the wallet target and rebound time limit. Both use the same stop.",
            [..RallyBase,
            new("RallyMode","Rally signal (1 breakout, 2 BTC RSI, 3 pair RSI)",1,2,3,1,3),
            new("RallyMin","Minimum weekly BTC gain %",3,3,3,1,25),
            new("RallyHours","Rally time limit (hours)",48,168,168,1,336),
            new("RallyTarget","Rally take profit %",8,12,12,1,40),
            new("RallyRisk","Rally risk per entry %",5,5,5,1,10,10)]),
        new("Rebound","Rebound · BTC regimes",
            "Below the negative weekly BTC band, allow oversold recoveries or high-volume rebounds. Inside the band require a high-volume rebound. Above it, wait. Include BTC/USDT in the pair list.",
            "Exit at the time limit, profit target or stop. The study uses an 8% target and 8% stop. Entry size accounts for both fees.",
            [..ReboundEntries,
            new("ShareRisk","Share volume risk across slots (0 off, 1 on)",0,0,0,0,1),
            new("Hours","Time limit (hours)",12,24,48,1,72),
            new("RiskPct","Risk per entry %",5,5,5,1,10,10)]),
        new("Recovery","Recovery · oversold rebound",
            "After a 24h decline and a recent low RSI, require a green 15m candle closing above prior highs. Require 96 active intervals and 5M USDT in estimated turnover.",
            "Exit at the time limit, profit target or stop. Entry size accounts for the stop and both fees.",
            new("Threshold","Prior RSI ceiling",20,20,20,5,50),
            new("Drop","24h decline %",6,6,8,1,40),
            new("Window","RSI lookback bars",4,4,4,1,32),
            new("Reclaim","Prior highs to clear",1,2,2,1,12),
            new("Hours","Time limit (hours)",12,12,12,1,72),
            new("RiskPct","Risk per entry %",5,5,5,1,10,10)),
        new("Rotation","Rotation · weighted signals",
            "Buy a trend pullback above EMA 20 or a range recovery above the lower Bollinger band. Require the buy score and pair rank. Bearish trends block entries.",
            "Exit on the sell score or a bearish trend. A partial sale can precede the adaptive target. Take profit sets the maximum target.",
            new("Threshold","Minimum buy score",5,7,8,1,40),
            new("SellScore","Minimum sell score",4,5,6,1,40),
            new("AdxLimit","Trend ADX threshold",20,25,30,1,99),
            new("Setup","Price setup weight",4,4,4,0,10),
            new("Momentum","RSI weight",2,2,2,0,10),
            new("Macd","MACD weight",2,2,2,0,10),
            new("Liquidity","Volume weight",2,2,2,0,10),
            new("TopPairs","Top ranked pairs",3,2,1,0,10),
            new("FeeMultiple","Round-trip fee multiple",0,0,0,0,100,10),
            new("TargetAtr","Profit target × ATR",3,4,5,0,20),
            new("PartialAt","Partial exit at net profit %",6,10,15,1,200,10),
            new("PartialPct","Position to sell %",50,50,50,0,95)),
        new("Regime","Market Regime Detection",
            "ADX below the threshold uses Bollinger recovery after low RSI. Strong trends allow breakouts only when EMA 20 exceeds EMA 50 and relative volume confirms. Bearish trends block entries.",
            "Recovery targets the middle band. Breakouts exit below the prior low or on EMA reversal. High ATR reduces new stakes in either setup.",
            new("AdxLimit","ADX threshold",20,25,30,1,99),
            new("AtrLimit","High ATR %",8,10,15,1,100,10),
            new("SizePct","Volatile stake %",50,50,50,10,100),
            new("Threshold","Prior RSI ceiling",40,35,30,1,99),
            new("Width","Band deviations",15,20,25,5,40,10),
            new("Window","Breakout period",10,20,50),
            new("Exit","Exit period",5,10,20),Volume),
        new("Momentum","MACD momentum","MACD histogram crosses above zero with RSI above the threshold.","Histogram drops below zero.",
            new("Threshold","RSI threshold",35,40,50,1,99),Rsi,new("Fast","MACD fast",8,12,18),
            new("Slow","MACD slow",17,26,39),new("Signal","Signal period",5,9,12,2,30)),
        new("Trend","EMA trend","Fast EMA is above slow EMA and ADX exceeds the threshold.","Fast EMA drops below slow EMA.",
            new("Threshold","ADX threshold",18,25,30,1,99),new("Adx","ADX period",7,14,21,2,40),Fast,Slow),
        new("Reversion","Bollinger reversion","Close is below the lower band and RSI is below the threshold.","Price reaches the middle band.",
            new("Threshold","RSI threshold",35,30,25,1,99),Rsi,new("Band","Band period",12,20,30),
            new("Width","Standard deviations",15,20,25,5,40,10)),
        new("Breakout","Channel breakout","Close exceeds the highest high of the previous window on qualifying volume.","Close falls below the prior exit window low.",
            new("Window","Entry window",10,20,50),new("Exit","Exit window",5,10,20),Volume),
        new("Pullback","RSI pullback","RSI recovers above the threshold during an EMA uptrend.","RSI reaches the upper level or the trend reverses.",
            new("Threshold","RSI threshold",45,40,35,1,99),new("Upper","Upper RSI",60,65,70,2,99),Rsi,Fast,Slow),
        new("Volume","Volume impulse","A bullish candle closes above its EMA with sufficient price gain and relative volume.","Close falls below the EMA.",
            new("Average","EMA period",9,21,50),new("Gain","Minimum candle gain %",2,5,10,1,100,10),Volume)
    ];

    public static Template Get(Bot b)=>b.Strategy=="Advanced"?Advanced.Mode:All.Single(t=>t.Name==b.Strategy);

    public static void Apply(Bot b,Template template,int profile)
    {
        b.Strategy=template.Name;
        b.Parameters.Clear();
        foreach(var field in template.Fields) field.Write(b,field.Preset(profile));
    }

    public static string? Error(Bot b)
    {
        var recovery=IsRecovery(b);
        if(!b.MultiTimeframe && (b.BtcFilter || b.AtrStopMultiple!=0 || b.AdaptiveAtr || b.TrailStartPercent!=0 ||
            (!recovery && (b.CooldownCandles!=0 || b.LossCooldownCandles!=0 || b.SignalReset))))
            return "Enable multi-timeframe analysis to use BTC, ATR or cooldown controls.";
        if(recovery && b.Frame!="15m")return $"{b.Strategy} requires 15m candles.";
        if(b.Strategy is "Rebound" or "Rally" or "Pulse" && !b.Pairs.Split(',').Contains("BTC/USDT"))
            return $"{b.Strategy} requires BTC/USDT for the weekly regime.";
        if(b.MultiTimeframe || recovery)
        {
            if(b.CooldownCandles is <0 or >96)return "Cooldown must be 0–96 candles.";
            if(b.LossCooldownCandles!=0 && (b.LossCooldownCandles<=b.CooldownCandles || b.LossCooldownCandles>96))
                return "Loss cooldown must exceed the regular cooldown and be at most 96 candles.";
        }
        if(b.MultiTimeframe)
        {
            if(b.Frame!="15m")return "Multi-timeframe entries require 15m candles.";
            if(b.HourlyRsiFloor is <1 or >99)return "Hourly RSI must be between 1 and 99.";
            if(b.AtrStopMultiple!=0 && (b.AtrStopMultiple is <0.5m or >10m || b.Trailing))
                return "Use an ATR multiple from 0.5 to 10 without the fixed trailing stop.";
            if((b.AdaptiveAtr || b.TrailStartPercent!=0) && b.AtrStopMultiple==0)
                return "Enable the ATR stop to use adaptive or delayed trailing.";
            if(b.TrailStartPercent<0 || b.TrailStartPercent>=b.Target)
                return "Trailing activation must be non-negative and below take profit.";
            if(b.Strategy!="Regime" && (b.VolatilityThreshold is <0.1m or >10m || b.ReducedStakePercent is <10 or >100))
                return "Set ATR between 0.1% and 10% and stake between 10% and 100%.";
        }
        var advanced=b.Strategy=="Advanced";
        var template=advanced?Advanced.Mode:All.SingleOrDefault(t=>t.Name==b.Strategy);
        if(template==null || (advanced
            ? template.Fields.Any(f=>f.Key!="Threshold"&&!b.Parameters.ContainsKey(f.Key))
            : b.Parameters.Keys.Any(k=>!template.Fields.Any(f=>f.Key==k && k!="Threshold"))))
            return "Choose a supported template and its parameters.";
        foreach(var field in template.Fields)
        {
            var v=field.Read(b);
            if(v<(decimal)field.Min/field.Scale || v>(decimal)field.Max/field.Scale || v*field.Scale!=decimal.Truncate(v*field.Scale))
                return $"{field.Label} must be between {(decimal)field.Min/field.Scale} and {(decimal)field.Max/field.Scale} in steps of {1m/field.Scale}.";
        }
        if(advanced)return Advanced.Error(b);
        if(recovery && template.Fields.Any(f=>f.Key!="Threshold"&&!b.Parameters.ContainsKey(f.Key)))
            return $"Select a complete {b.Strategy} profile.";
        if(b.Strategy=="Rotation")
        {
            if(b.Frame!="15m")return "Rotation ranks pairs on 15m candles.";
            var p=b.Parameters;
            if(template.Fields.Any(f=>f.Key is not ("Threshold" or "FeeMultiple")&&!p.ContainsKey(f.Key)))
                return "Select a complete Rotation profile.";
            var total=p["Setup"]+p["Momentum"]+p["Macd"]+p["Liquidity"];
            if(b.Threshold>total || p["SellScore"]>total)
                return $"Buy and sell scores cannot exceed the total weight of {total}.";
            if(p["PartialPct"]>0 && p["PartialAt"]+0.25m>b.Target)
                return "Allow at least 0.25 percentage points between the partial exit and take profit.";
            if(p["TargetAtr"]>0 && b.Target<0.25m)
                return "Adaptive take profit needs a maximum of at least 0.25%.";
        }
        if(b.Strategy=="Regime" && template.Fields.Any(f=>f.Key!="Threshold"&&!b.Parameters.ContainsKey(f.Key)))
            return "Select a complete regime profile.";
        decimal Read(string k)=>template.Fields.Single(f=>f.Key==k).Read(b);
        if(template.Fields.Any(f=>f.Key=="Fast") && Read("Fast")>=Read("Slow"))
            return "Fast period must be shorter than slow period.";
        if(b.Strategy=="Pullback" && Read("Upper")<=b.Threshold) return "Upper RSI must exceed the entry threshold.";
        if(b.Strategy is "Breakout" or "Regime" && Read("Exit")>=Read("Window")) return "Exit window must be shorter than entry window.";
        return null;
    }

    public static string Frames(Bot b)=>b.MultiTimeframe
        ? "4h → 1h → 15m"+(b.BtcFilter?" · BTC filter":"")+
          (b.AtrStopMultiple>0?$" · {b.AtrStopMultiple}× ATR stop":"")+
          (b.AdaptiveAtr?" · +1× when volatile":"")+
          (b.TrailStartPercent>0?$" · after {b.TrailStartPercent}%":"")+
          (b.CooldownCandles>0?$" · {b.CooldownCandles} candles cooldown":"")+
          (b.LossCooldownCandles>0?$" · {b.LossCooldownCandles} after loss":"")+
          (b.SignalReset?" · fresh signal":"")
        : IsRecovery(b)?$"15m · cooldown {b.CooldownCandles} bars · loss {(b.LossCooldownCandles==0?b.CooldownCandles:b.LossCooldownCandles)} bars"+(b.SignalReset?" · fresh signal":""):b.Frame;

    public static string Summary(Bot b)=>(b.MultiTimeframe
        ? $"4h EMA 20/50 · 1h RSI ≥ {b.HourlyRsiFloor} · "+(b.Strategy=="Regime"?"":$"ATR ≥ {b.VolatilityThreshold}% → {b.ReducedStakePercent}% stake · ")
        : "")+(b.Strategy=="Advanced"?Advanced.Describe(b)+" · ":"")+
        string.Join(" · ",Get(b).Fields.Select(f=>$"{f.Label} {f.Read(b)}"));
}

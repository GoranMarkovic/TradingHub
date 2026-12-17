namespace TradingHub;

public static class Advanced
{
    public static readonly Template Mode=new("Advanced","Advanced · combine signals",
        "Any selected trigger must fire on the current candle. All selected filters must pass.",
        "Any selected exit closes the position. Stop loss and profit target still apply.",
        new("Threshold","RSI entry level",35,35,35,1,99),
        new("AdxLimit","ADX threshold",25,25,25,1,99),
        new("Volume","Relative volume ×",15,15,15,1,50,10),
        new("Window","Channel entry period",20,20,20),
        new("Exit","Channel exit period",10,10,10),
        new("Width","Band deviations",20,20,20,5,40,10),
        new("Upper","RSI exit level",70,70,70,1,99));
    public static readonly Dictionary<string,string> Triggers=new()
    {
        ["BandBuy"]="Close crosses back above lower band",
        ["ChannelBuy"]="Close breaks prior channel high",
        ["MacdBuy"]="MACD histogram crosses above zero",
        ["RsiBuy"]="RSI crosses above entry level"
    };
    public static readonly Dictionary<string,string> Filters=new()
    {
        ["Oversold"]="Previous RSI at or below entry level",
        ["Uptrend"]="EMA 20 above EMA 50",
        ["Range"]="ADX below threshold",
        ["Strength"]="ADX at or above threshold",
        ["Liquid"]="Volume meets relative minimum"
    };
    public static readonly Dictionary<string,string> Exits=new()
    {
        ["MeanSell"]="Close reaches middle band",
        ["ChannelSell"]="Close below prior channel low",
        ["MacdSell"]="MACD histogram crosses below zero",
        ["TrendSell"]="EMA 20 below EMA 50",
        ["RsiSell"]="RSI reaches exit level"
    };
    public static void Preset(Bot b,bool breakout)
    {
        b.Strategy=Mode.Name;
        b.Parameters.Clear();
        foreach(var field in Mode.Fields)field.Write(b,field.Preset(1));
        string[] rules=breakout
            ? ["ChannelBuy","Uptrend","Strength","Liquid","ChannelSell","TrendSell"]
            : ["BandBuy","Oversold","Range","MeanSell"];
        foreach(var key in rules)b.Parameters[key]=1;
    }
    public static string? Error(Bot b)
    {
        bool On(string k)=>b.Parameters.ContainsKey(k);
        if(!Triggers.Keys.Any(On) || !Exits.Keys.Any(On))return "Choose a buy trigger and a sell rule.";
        if(On("Range") && On("Strength"))return "Choose only one ADX filter.";
        if(On("ChannelBuy") && On("ChannelSell") && b.Parameters["Window"]<=b.Parameters["Exit"])
            return "Channel exit period must be shorter than the entry period.";
        if(On("RsiBuy") && On("RsiSell") && b.Threshold>=b.Parameters["Upper"])
            return "RSI exit level must exceed entry level.";
        foreach(var p in b.Parameters)
        {
            if(Mode.Fields.Any(f=>f.Key==p.Key && f.Key!="Threshold"))continue;
            if(p.Value!=1 || !(Triggers.ContainsKey(p.Key)||Filters.ContainsKey(p.Key)||Exits.ContainsKey(p.Key)))
                return "Unsupported rule.";
        }
        return null;
    }
    public static string Describe(Bot b)
    {
        string Join(Dictionary<string,string> options,string op)=>string.Join(op,
            options.Where(p=>b.Parameters.ContainsKey(p.Key)).Select(p=>p.Value));
        var filters=Join(Filters," AND ");
        return "Buy ("+Join(Triggers," OR ")+")"+(filters==""?"":" AND "+filters)+" · Sell "+Join(Exits," OR ");
    }
}


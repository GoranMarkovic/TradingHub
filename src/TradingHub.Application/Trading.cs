using System.Text.RegularExpressions;
namespace TradingHub;
public interface ITradingEngine
{
    void Apply(Run run);
    Report? Read(Run run);
}
public static class Trading
{
    public static bool Valid(Bot b) =>
        !string.IsNullOrWhiteSpace(b.Name) && b.Name.Length<=60 &&
        Strategies.Error(b) is null &&
        b.Frame is "5m" or "15m" or "1h" &&
        b.Pairs.Split(',') is {Length:>=1 and <=10} pairs &&
        pairs.Distinct().Count()==pairs.Length &&
        pairs.All(x=>Regex.IsMatch(x,@"\A[A-Z0-9]{2,12}/USDT\z")) &&
        b.Stake>=10 && b.Positions is >=1 and <=10 &&
        b.Fee is >=0 and <=2 && b.Balance is >=10 and <=10000000 &&
        b.Stake*b.Positions*(1+b.Fee/100)<=b.Balance &&
        b.Threshold is >0 and <100 && b.Target is >0 and <=100 &&
        b.StopLoss is >0 and <100 && b.DailyLimit is >0 and <100;

    public static decimal Drawdown(IEnumerable<decimal> values)
    {
        decimal peak=0, worst=0;
        foreach(var value in values)
        {
            peak=Math.Max(peak,value);
            if(peak>0) worst=Math.Max(worst,100*(peak-value)/peak);
        }
        return worst;
    }
}

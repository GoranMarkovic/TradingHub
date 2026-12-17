using Xunit;
namespace TradingHub;
public class StrategyTests
{
    [Theory]
    [InlineData(0,72)]
    [InlineData(1,120)]
    [InlineData(2,168)]
    public void PulsePresetsValidateConfirmations(int profile,int hours)
    {
        var b=new Bot {Strategy="Pulse",CooldownCandles=48,LossCooldownCandles=96,SignalReset=true};
        Strategies.Apply(b,Strategies.Get(b),profile);
        Assert.True(Trading.Valid(b.Copy()));
        Assert.Equal(hours,b.Parameters["RallyHours"]);
        Assert.Equal(3m,b.Parameters["RallyMode"]);
        Assert.Equal(45m,b.Parameters["DipRsi"]);
        Assert.Equal(1m,b.Parameters["ConfirmVolume"]);
        b.Parameters["DipRsi"]=50;
        Assert.True(Trading.Valid(b));
        b.Parameters["ConfirmVolume"]=2;
        Assert.False(Trading.Valid(b));
        b.Parameters["ConfirmVolume"]=1;
        b.Pairs="ETH/USDT";
        Assert.False(Trading.Valid(b));
        b.Pairs="BTC/USDT";
        b.Parameters.Remove("DipRsi");
        Assert.False(Trading.Valid(b));
    }
    [Theory]
    [InlineData(0,1,48,8)]
    [InlineData(1,2,168,12)]
    [InlineData(2,3,168,12)]
    public void RallyKeepsSeparateThresholdsAndRisk(int index,int mode,int hours,int target)
    {
        var b=new Bot {Strategy="Rally",CooldownCandles=48,LossCooldownCandles=96,SignalReset=true};
        Strategies.Apply(b,Strategies.Get(b),index);
        Assert.True(Trading.Valid(b.Copy()));
        Assert.Equal(mode,b.Parameters["RallyMode"]);
        Assert.Equal(hours,b.Parameters["RallyHours"]);
        Assert.Equal(target,b.Parameters["RallyTarget"]);
        Assert.Equal(24m,b.Parameters["Hours"]);
        b.Parameters["RallyRisk"]=0.2m;
        b.Parameters["RallyMin"]=6;
        Assert.True(Trading.Valid(b));
        b.Parameters["RallyRisk"]=1.1m;
        Assert.False(Trading.Valid(b));
        b.Parameters["RallyRisk"]=.5m;
        b.Pairs="ETH/USDT";
        Assert.False(Trading.Valid(b));
        b.Pairs="BTC/USDT";
        b.Parameters.Remove("RallyMode");
        Assert.False(Trading.Valid(b));
    }
    [Theory]
    [InlineData(0,12)]
    [InlineData(1,24)]
    [InlineData(2,48)]
    public void ReboundRequiresBtcAndBoundedSettings(int profile,int hours)
    {
        var b=new Bot {Strategy="Rebound",CooldownCandles=48,LossCooldownCandles=96,SignalReset=true};
        Strategies.Apply(b,Strategies.Get(b),profile);
        Assert.Equal(hours,b.Parameters["Hours"]);
        Assert.Equal(2m,b.Parameters["Bounce"]);
        Assert.True(Trading.Valid(b));
        b.Parameters["ShareRisk"]=1;
        Assert.True(Trading.Valid(b.Copy()));
        b.Parameters["ShareRisk"]=2;
        Assert.False(Trading.Valid(b));
        b.Parameters["ShareRisk"]=0;
        b.Pairs="ETH/USDT";
        Assert.False(Trading.Valid(b));
        b.Pairs="BTC/USDT";
        b.Parameters.Remove("Band");
        Assert.False(Trading.Valid(b));
    }
    [Theory]
    [InlineData(0,6,1)]
    [InlineData(1,6,2)]
    [InlineData(2,8,2)]
    public void RecoveryRequiresClosedQuarterHoursAndCompleteRiskSettings(int profile,int drop,int reclaim)
    {
        var b=new Bot {Strategy="Recovery",CooldownCandles=48,LossCooldownCandles=96,SignalReset=true};
        Strategies.Apply(b,Strategies.Get(b),profile);
        Assert.True(Trading.Valid(b.Copy()));
        Assert.Equal(drop,b.Parameters["Drop"]);
        Assert.Equal(reclaim,b.Parameters["Reclaim"]);
        Assert.Equal(.5m,b.Parameters["RiskPct"]);
        b.Frame="1h";
        Assert.False(Trading.Valid(b));
        b.Frame="15m";
        b.LossCooldownCandles=48;
        Assert.False(Trading.Valid(b));
        b.LossCooldownCandles=96;
        b.Parameters["RiskPct"]=1.1m;
        Assert.False(Trading.Valid(b));
        b.Parameters.Remove("RiskPct");
        Assert.False(Trading.Valid(b));
    }
    [Fact] public void RotationFeeGateAllowsOldProfilesAndRejectsInvalidMultiples()
    {
        var bot=new Bot {Strategy="Rotation"};
        Strategies.Apply(bot,Strategies.Get(bot),1);
        bot.Parameters.Remove("FeeMultiple");
        Assert.True(Trading.Valid(bot));
        bot.Parameters["FeeMultiple"]=3;
        Assert.True(Trading.Valid(bot.Copy()));
        bot.Parameters["FeeMultiple"]=-1;
        Assert.False(Trading.Valid(bot));
    }
    [Fact] public void RotationValidatesScoresAndPartialExit()
    {
        var b=new Bot {Strategy="Rotation"};
        Assert.False(Trading.Valid(b));
        Strategies.Apply(b,Strategies.Get(b),1);
        Assert.True(Trading.Valid(b));
        b.Parameters["SellScore"]=11;
        Assert.False(Trading.Valid(b));
        b.Parameters["SellScore"]=5;
        b.Threshold=11;
        Assert.False(Trading.Valid(b));
        b.Threshold=7;
        b.Parameters["PartialAt"]=4;
        Assert.False(Trading.Valid(b));
        b.Parameters["PartialPct"]=0;
        Assert.True(Trading.Valid(b));
        b.Frame="5m";
        Assert.False(Trading.Valid(b));
    }
    [Fact] public void AdaptiveSettingsRespectTargetAndCooldown()
    {
        var b=new Bot {MultiTimeframe=true,AdaptiveAtr=true,SignalReset=true,
            AtrStopMultiple=4,TrailStartPercent=1,CooldownCandles=1,LossCooldownCandles=8};
        Assert.True(Trading.Valid(b.Copy()));
        b.LossCooldownCandles=1;
        Assert.False(Trading.Valid(b));
        b.LossCooldownCandles=0;
        b.TrailStartPercent=b.Target;
        Assert.False(Trading.Valid(b));
        b.TrailStartPercent=0;
        b.AtrStopMultiple=0;
        Assert.False(Trading.Valid(b));
        b.AdaptiveAtr=false;
        b.CooldownCandles=0;
        b.MultiTimeframe=false;
        Assert.False(Trading.Valid(b));
    }
    [Fact] public void ProfilesRoundTripAndCloneIndependently()
    {
        foreach(var template in Strategies.All)
        foreach(var i in Enumerable.Range(0,3))
        {
            var b=new Bot();
            Strategies.Apply(b,template,i);
            Assert.True(Trading.Valid(b));
            var copy=b.Copy();
            copy.Parameters.Clear();
            var saved=System.Text.Json.JsonSerializer.Deserialize<Bot>(System.Text.Json.JsonSerializer.Serialize(b))!;
            foreach(var f in template.Fields) Assert.Equal(f.Preset(i),f.Read(saved));
        }
    }
    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void AdvancedRulesSurviveCloningAndRejectInconsistentSettings(bool breakout)
    {
        var b=new Bot();
        Advanced.Preset(b,breakout);
        Assert.True(Trading.Valid(b));
        var copy=System.Text.Json.JsonSerializer.Deserialize<Bot>(System.Text.Json.JsonSerializer.Serialize(b.Copy()))!;
        Assert.Equal(Strategies.Summary(b),Strategies.Summary(copy));
        copy.Parameters[breakout?"Range":"Strength"]=1;
        Assert.False(Trading.Valid(copy));
        b.Parameters.Remove(breakout?"ChannelBuy":"BandBuy");
        Assert.False(Trading.Valid(b));
        Advanced.Preset(b,false);
        b.Parameters.Remove("MeanSell");
        Assert.False(Trading.Valid(b));
    }
    [Fact] public void RegimeNeedsCompleteSettingsAndOrderedWindows()
    {
        var b=new Bot {Strategy="Regime"};
        Assert.False(Trading.Valid(b));
        Strategies.Apply(b,Strategies.Get(b),1);
        Assert.True(Trading.Valid(b));
        b.Parameters["Exit"]=b.Parameters["Window"];
        Assert.False(Trading.Valid(b));
    }

    [Fact] public void MultiTimeframeIsOptInAndSurvivesProfileChanges()
    {
        var b=System.Text.Json.JsonSerializer.Deserialize<Bot>("{}")!;
        Assert.False(b.MultiTimeframe);
        b.MultiTimeframe=true;
        b.HourlyRsiFloor=55;
        foreach(var t in Strategies.All)
        {
            Strategies.Apply(b,t,1);
            Assert.True(Trading.Valid(b));
            Assert.True(b.Copy().MultiTimeframe);
            Assert.Equal(55,b.Copy().HourlyRsiFloor);
        }
        Advanced.Preset(b,true);
        Assert.True(Trading.Valid(b));
        b.Frame="1h";
        Assert.False(Trading.Valid(b));
        b.Frame="15m";
        b.HourlyRsiFloor=101;
        Assert.False(Trading.Valid(b));
        b.HourlyRsiFloor=50;
        b.ReducedStakePercent=150;
        Assert.False(Trading.Valid(b));
    }

    [Fact] public void RiskControlsRequireMtfAndAvoidCompetingStops()
    {
        var b=new Bot{BtcFilter=true,AtrStopMultiple=2,CooldownCandles=4};
        Assert.False(Trading.Valid(b));
        b.MultiTimeframe=true;
        Assert.True(Trading.Valid(b.Copy()));
        b.Trailing=true;
        Assert.False(Trading.Valid(b));
        b.AtrStopMultiple=0;
        Assert.True(Trading.Valid(b));
        b.CooldownCandles=97;
        Assert.False(Trading.Valid(b));
    }

    [Fact] public void OldSettingsUseOriginalIndicatorPeriods()
    {
        var b=new Bot{Threshold=37};
        Assert.Equal(12,Strategies.Get(b).Fields.Single(f=>f.Key=="Fast").Read(b));
        Assert.Equal(37,Strategies.Get(b).Fields.Single(f=>f.Key=="Threshold").Read(b));
    }
    [Theory]
    [InlineData("Momentum","Fast",26)]
    [InlineData("Trend","Slow",10)]
    [InlineData("Pullback","Upper",30)]
    [InlineData("Volume","Gain",0.01)]
    [InlineData("Reversion","Width",7)]
    [InlineData("Breakout","Exit",21)]
    [InlineData("Momentum","Window",10)]
    public void RejectInvalidSettings(string name,string key,double value)
    {
        var b=new Bot{Strategy=name};
        b.Parameters[key]=(decimal)value;
        Assert.False(Trading.Valid(b));
    }
}

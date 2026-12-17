using TradingHub.Web;
using Xunit;

namespace TradingHub;

public sealed class PromotionTests : IDisposable
{
    readonly string folder=Directory.CreateTempSubdirectory().FullName;

    Promotion Policy(string? key=null,string release="v1.0.0")=>new(new ConfigurationBuilder()
        .AddInMemoryCollection(new Dictionary<string,string?> {
            ["HUB_MODE"]=key==null?"development":"production",
            ["SIGNING_DIR"]=folder,["CONTROL"]=folder,
            ["APPROVAL_PUBLIC_KEY"]=key,["HUB_RELEASE"]=release
        }).Build());

    static Evidence[] Rows(string profile)=>new[]{90,180,365,1358}
        .Select(n=>new Evidence(profile,n,"2024-01-01",1,2,15)).ToArray();

    [Theory]
    [InlineData("V7")]
    [InlineData("V7-Slow")]
    [InlineData("V7-Open")]
    [InlineData("V7-Fast")]
    public void OnlyExactApprovedSettingsCanRun(string profile)
    {
        var dev=Policy();
        var home=Policy(dev.PublicKey);
        var package=dev.Sign(dev.Release,profile,Rows(profile));
        Assert.Throws<InvalidOperationException>(()=>home.Sign(dev.Release,profile,Rows(profile)));
        Assert.Throws<InvalidDataException>(()=>Policy(dev.PublicKey,"v1.0.1").Import(package));
        Assert.Throws<InvalidDataException>(()=>home.Import(package with {Payload=package.Payload+" "}));
        var bot=home.Import(package);
        bot.Id=5;
        Assert.Equal(package,Policy(dev.PublicKey).Proof(bot));
        bot.Parameters["DipRsi"]=44;
        Assert.Null(home.Proof(bot));
    }

    [Fact]
    public void RejectIncompleteOrFailingEvidence()
    {
        var dev=Policy();
        var rows=Rows("V7");
        Assert.Throws<InvalidDataException>(()=>dev.Sign(null,"V7",rows));
        Assert.Throws<InvalidDataException>(()=>dev.Sign("v0.9.0","V7",rows));
        Assert.Throws<InvalidDataException>(()=>dev.Sign(dev.Release,"V7",rows[..3]));
        Assert.Throws<InvalidDataException>(()=>dev.Sign(dev.Release,"V7-Open",rows));
        var first=rows[0];
        foreach(var bad in new[]{first with {Trades=9},first with {Return_pct=0},
            first with {Drawdown_pct=11},first with {Days=180},first with {End="2023-01-01"}})
        {
            rows[0]=bad;
            Assert.Throws<InvalidDataException>(()=>dev.Sign(dev.Release,"V7",rows));
        }
    }

    public void Dispose()=>Directory.Delete(folder,true);
}


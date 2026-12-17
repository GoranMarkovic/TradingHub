using Xunit;
namespace TradingHub;
public class TradingTests
{
    [Fact] public void DefaultWalletFits()=>Assert.True(Trading.Valid(new Bot()));
    [Fact] public void ReserveFees()=>Assert.False(Trading.Valid(new Bot{Balance=750}));
    [Fact] public void DrawdownUsesPeak()=>Assert.Equal(25,Trading.Drawdown([100,120,90,110]));
    [Theory]
    [InlineData("BTC/USDT,BTC/USDT")]
    [InlineData("ETH/USDT:USDT")]
    [InlineData("../")]
    public void RejectUnsafePairs(string pairs)=>Assert.False(Trading.Valid(new Bot{Pairs=pairs}));
}

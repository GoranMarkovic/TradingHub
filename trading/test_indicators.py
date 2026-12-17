import unittest
import numpy as np
import pandas as pd
from strategies.Hub import Hub


class Signals(unittest.TestCase):
    def test_pulse_volume_confirmation_expires_after_one_bar(self):
        from pulse_study import pulse
        dates = pd.date_range("2025-01-01",periods=705,freq="15min",tz="UTC")
        btc = pd.DataFrame(dict(date=dates,close=100.,volume=2000.))
        d = btc.assign(high=101.,low=99.,open=100.)
        d.loc[700,["low","close","high","volume"]] = [94.,97.,100.,12000.]
        d.loc[701,"close"] = 100.5
        def signal(bars,profile="V7"):
            bot = pulse(profile)
            return Hub.rebound(Hub.recovery(bars.copy(),bot),btc,bot).rebound_buy
        self.assertEqual(signal(d).iloc[700:703].tolist(),[False,True,False])
        self.assertTrue(signal(d.iloc[:702]).iloc[-1])
        self.assertTrue(signal(d,"V7-Direct").iloc[700])
        self.assertEqual(signal(d,"V7-Lag").iloc[700:703].tolist(),[False,False,True])
        d.loc[701,"close"]=100.
        d.loc[702,"close"]=101.
        self.assertFalse(signal(d).any())
        self.assertFalse(signal(d.drop(701)).any())

    def test_pulse_dip_looks_only_at_four_prior_bars(self):
        from pulse_study import pulse
        from unittest.mock import patch
        dates = pd.date_range("2025-01-01",periods=700,freq="15min",tz="UTC")
        btc = pd.DataFrame(dict(date=dates,close=np.linspace(100.,110.,700),volume=2000.))
        week = Hub.btc_week(btc).set_axis(btc.index)
        rsi = np.full(700,49.)
        rsi[-1]=50
        def check(profile):
            with patch("strategies.Hub.ta.RSI",return_value=rsi):
                return Hub.rally_setup(btc,btc,week,pulse(profile)["Parameters"])[0].iloc[-1]
        rsi[-6]=42
        self.assertFalse(check("V7"))
        self.assertTrue(check("V7-Open"))
        rsi[-5]=45
        self.assertTrue(check("V7"))

    def test_pulse_period_boundaries_and_paper_only(self):
        from datetime import date,timedelta
        from pulse_windows import windows
        from pulse_study import pulse
        from rebound_study import closed_windows
        from configuration import config
        from validation import eligible
        end = date(2026,12,15)
        self.assertEqual(windows(end,2),[end-timedelta(days=90),end])
        ts = int(pd.Timestamp(end,tz="UTC").timestamp()*1000)
        trades = [dict(close_timestamp=ts-i*86400000,profit_abs=i+1) for i in (-1,0,89,90,180)]
        self.assertEqual(closed_windows(trades,end,185,90),[91.,91.])
        self.assertEqual(closed_windows(trades,end,89,90),[])
        self.assertFalse(eligible(dict(Version=7,Schedule=[]),pd.Timestamp(end,tz="UTC")))
        settings = config(pulse(),"test","",("",""))
        self.assertTrue(settings["dry_run"])
        self.assertEqual(settings["minimal_roi"]["0"],.12)
        self.assertEqual(pulse("V7-Cost"),dict(pulse(),Fee=.2))
        with self.assertRaises(ValueError):
            pulse("invalid")

    def test_strong_pair_profile_and_exclusive_return_bands(self):
        from rally_study import rally
        from rebound_study import rally_breakdown
        b = rally("V6-StrongPair")
        self.assertEqual(b["Parameters"]["RallyMode"],3)
        self.assertEqual(b["Parameters"]["RallyMin"],6)
        self.assertEqual(dict(b,Fee=.2),rally("V6-StrongPair-Cost"))
        self.assertEqual(dict(b,DelayEntry=True),rally("V6-StrongPair-Lag"))
        dates = pd.date_range("2024-01-01",periods=5,freq="15min",tz="UTC")
        week = pd.Series([3.,6.,10.,11.,-1],index=dates)
        trades = [dict(enter_tag="rally_pair",pair="ETH/USDT",profit_abs=i,
                       open_timestamp=int(at.timestamp()*1000)) for i,at in enumerate(dates[1:],1)]
        result = rally_breakdown(trades,week)
        self.assertEqual([x["Net_USDT"] for x in result["RallyBands"].values()],[1,2,3,4])
        self.assertEqual(result["RallyPairs"]["ETH/USDT"]["Net_USDT"],10)

    def test_rally_breakout_strength_missing_bars_and_future_independence(self):
        from rally_study import rally
        cfg = rally("V6-Fast")
        dates = pd.date_range("2024-01-01",periods=701,freq="15min",tz="UTC")
        btc = pd.DataFrame(dict(date=dates,close=100.,volume=2000.))
        pair = btc.assign(open=100.,high=101.,low=99.)
        btc.loc[699,"close"] = 105.
        pair.loc[699,["close","high"]] = [106.,107.]
        def flag(d,market):
            result = Hub.rebound(Hub.recovery(d.copy(),cfg),market,cfg)
            return result.rebound_buy.loc[699]
        self.assertTrue(flag(pair.iloc[:-1],btc.iloc[:-1]))
        btc.loc[700,"close"] = 50.
        self.assertTrue(flag(pair,btc))
        self.assertFalse(flag(pair,btc.drop(699)))
        self.assertFalse(flag(pair.drop(100),btc))
        self.assertFalse(flag(pair,btc.drop(110)))
        pair.loc[699,"close"] = 104.
        self.assertFalse(flag(pair,btc))
        pair.loc[699,"close"] = 106.
        pair.loc[500,"high"] = 107.
        self.assertFalse(flag(pair,btc))

    def test_rally_confirmation_selects_the_correct_rsi_series(self):
        from rally_study import rally
        dates = pd.date_range("2024-01-01",periods=700,freq="15min",tz="UTC")
        btc = pd.DataFrame(dict(date=dates,close=100.,volume=2000.))
        btc.loc[600:680,"close"] = 105.
        btc.loc[681:698,"close"] = np.linspace(105.,104.,18)
        btc.loc[699,"close"] = 105.8
        pair = btc.assign(close=np.linspace(100.,110.,700))
        week = Hub.btc_week(btc).set_axis(btc.index)
        def confirmed(profile):
            return Hub.rally_setup(pair,btc,week,rally(profile)["Parameters"])[0].iloc[-1]
        self.assertTrue(confirmed("V6"))
        self.assertFalse(confirmed("V6-Strong"))
        self.assertFalse(confirmed("V6-Slow"))
        pair.loc[681:698,"close"] = np.linspace(109.,108.,18)
        self.assertTrue(confirmed("V6-Slow"))

    def test_rally_trade_keeps_target_timeout_and_budget_from_its_entry(self):
        from types import SimpleNamespace
        from rally_study import rally
        from configuration import config
        from validation import eligible
        b = rally("V6-Reduced")
        settings = config(b,"test","",("",""))
        self.assertTrue(settings["dry_run"])
        self.assertEqual(settings["minimal_roi"]["0"],.12)
        hub = Hub(settings)
        hub.bot_start()
        self.assertTrue(hub.use_custom_roi)
        hub.wallets = SimpleNamespace(get_total_stake_amount=lambda:1000)
        now = pd.Timestamp("2025-01-01T00:00Z")
        for tag,roi,risk,hours in [("rally_btc",.12,.2,168),("oversold",.08,.5,24),
                                   ("volume_rebound",.08,.5/3,24)]:
            trade = SimpleNamespace(open_date_utc=now,enter_tag=tag)
            self.assertEqual(hub.custom_roi("BTC/USDT",trade,now),roi)
            self.assertAlmostEqual(hub.custom_stake_amount("BTC/USDT",now,100,250,10,250,1,tag,"long"),1000*risk/8.2)
            for delta,reason in [(-1,None),(0,"time_exit")]:
                self.assertEqual(hub.custom_exit("",trade,now+pd.Timedelta(hours=hours,minutes=delta),100,0),reason)
        self.assertFalse(eligible(dict(Version=6,Schedule=[]),now))

    def test_rebound_matches_only_completed_btc_week_and_prior_volume(self):
        from rebound_study import rebound
        dates = pd.date_range("2025-01-01",periods=701,freq="15min",tz="UTC")
        btc = pd.DataFrame(dict(date=dates, close=100., volume=2000.))
        d = btc.assign(high=101., low=99., open=100.)
        d.loc[699,["low","close","volume"]] = [94.,97.,12000.]
        def signal(market,profile="V5"):
            b = rebound(profile)
            return Hub.rebound(Hub.recovery(d.copy(),b),market,b).rebound_buy
        self.assertTrue(signal(btc.iloc[:-1]).iloc[-2])
        btc.loc[700,"close"] = 110.
        self.assertTrue(signal(btc).iloc[-2])
        self.assertTrue(signal(btc,"V5-Lag").iloc[-1])
        self.assertFalse(signal(btc.drop(699)).iloc[-2])
        self.assertFalse(signal(btc.drop(200)).iloc[-2])
        btc.loc[699,"close"] = 104.
        self.assertFalse(signal(btc).iloc[-2])
        self.assertTrue(signal(btc,"V5-NoGate").iloc[-2])
        btc.loc[699,"close"] = 96.
        self.assertTrue(signal(btc).iloc[-2])
        d.loc[699,"volume"] = 11999.
        self.assertFalse(signal(btc).iloc[-2])

    def test_oversold_path_only_when_btc_is_down(self):
        from rebound_study import rebound
        b = rebound()
        dates = pd.date_range("2025-01-01",periods=700,freq="15min",tz="UTC")
        btc = pd.DataFrame(dict(date=dates, close=100., volume=2000.))
        close = np.full(700,100.)
        close[-6:] = [97,95,92,91,90,93]
        bars = btc.assign(close=close,open=close-.1,high=close+.1,low=close-.2)
        d = Hub.recovery(bars,b)
        self.assertTrue(d.recovery_buy.iloc[-1])
        self.assertFalse(Hub.rebound(d.copy(),btc,b).rebound_buy.iloc[-1])
        btc.loc[699,"close"] = 95.
        self.assertEqual(Hub.rebound(d.copy(),btc,b).setup.iloc[-1],"oversold")

    def test_rebound_risk_and_regime_attribution(self):
        from rebound_study import rebound, attribution
        from types import SimpleNamespace
        from validation import eligible
        now = pd.Timestamp("2025-01-10T00:00Z")
        b = rebound("V5-Shared")
        hub = SimpleNamespace(config={"hub":b},wallets=SimpleNamespace(get_total_stake_amount=lambda:1000))
        def stake(tag,minimum=10):
            return Hub.custom_stake_amount(hub,"BTC/USDT",now,100,250,minimum,250,1,tag,"long")
        self.assertAlmostEqual(stake("volume_rebound")*3,stake("oversold"))
        self.assertAlmostEqual(stake("oversold"),500/8.2)
        self.assertEqual(stake("volume_rebound",22),0)
        self.assertFalse(eligible(dict(Version=5,Schedule=[]),now))
        week = pd.Series([-4.,5.],index=[now-pd.Timedelta(minutes=15),now])
        trades = [dict(open_timestamp=int(now.timestamp()*1000),profit_abs=-1)]
        result = attribution(trades,week)
        self.assertEqual(result["Down"],dict(Trades=1,Net_USDT=-1))
        self.assertEqual(result["Up"]["Trades"],0)

    def test_recovery_history_includes_warmup_and_end(self):
        from recovery_study import check_history
        dates = pd.Series(pd.date_range("2026-01-01","2026-01-05",freq="15min",tz="UTC"))
        start, end = dates.iloc[192].date(), dates.iloc[-1].date()
        check_history(dates,start,end,"BTC/USDT")
        for bad in (dates[1:],dates[:-1],dates.drop(200),pd.concat([dates,dates.tail(1)]),dates[::-1]):
            with self.assertRaises(ValueError):
                check_history(bad,start,end,"BTC/USDT")

    def test_core_is_single_position_slow_with_separate_controls(self):
        from recovery_study import recovery, PAIRS
        from configuration import config
        core = recovery("Core")
        self.assertEqual(core, dict(recovery("Recovery-Slow"),Positions=1,Pairs=PAIRS))
        self.assertEqual(recovery("Core-Cost"),dict(core,Fee=.2))
        self.assertEqual(recovery("Core-Lag"),dict(core,DelayEntry=True))
        self.assertTrue(config(core,"test","",("",""))["dry_run"])
        with self.assertRaises(ValueError):
            recovery("Core-Unknown")

    def test_recovery_uses_prior_highs_and_complete_liquid_day(self):
        from recovery_study import recovery
        close = np.full(121, 100.)
        close[-7:] = [97,95,92,91,90,93,99]
        d = pd.DataFrame(dict(date=pd.date_range("2025-01-01", periods=len(close), freq="15min", tz="UTC"),
                              open=close-.1, high=close+.1, low=close-.2, close=close, volume=2000.))
        def signal(frame, profile="Recovery"):
            return Hub.recovery(frame.copy(), recovery(profile)).recovery_buy
        self.assertTrue(signal(d.iloc[:-1]).iloc[-1])
        self.assertTrue(signal(d).iloc[-2])
        self.assertFalse(signal(d,"Recovery-Slow").iloc[-2])
        self.assertEqual(signal(d,"Recovery-Lag").iloc[-2:].tolist(),[False,True])
        self.assertFalse(signal(d.drop(66)).iloc[-2])
        self.assertFalse(signal(d.assign(volume=100.)).iloc[-2])
        d.loc[117,"high"]=94
        self.assertFalse(signal(d).iloc[-2])
        self.assertTrue(signal(d,"Recovery-Fast").iloc[-2])

    def test_recovery_budget_time_exit_and_no_promotion(self):
        from types import SimpleNamespace
        from recovery_study import recovery
        from validation import eligible
        now = pd.Timestamp("2026-01-01T00:00Z")
        hub = SimpleNamespace(config={"hub":recovery()},wallets=SimpleNamespace(get_total_stake_amount=lambda:800))
        def stake(minimum):
            return Hub.custom_stake_amount(hub,"BTC/USDT",now,100,250,minimum,250,1,None,"long")
        self.assertAlmostEqual(stake(10),400/5.2)
        self.assertEqual(stake(90),0)
        trade = SimpleNamespace(open_date_utc=now)
        for minutes, reason in [(719,None),(720,"time_exit")]:
            self.assertEqual(Hub.custom_exit(hub,"BTC/USDT",trade,now+pd.Timedelta(minutes=minutes),100,0),reason)
        self.assertFalse(eligible(dict(Version=4,Schedule=[]),now))

    def test_monthly_screen_and_strategy_allocation(self):
        from optimizer_v3 import validated, portfolio
        good = dict(Trades=2,Net_USDT=.1)
        sparse = dict(Trades=1,Net_USDT=1)
        self.assertTrue(validated([good,good,sparse]))
        self.assertFalse(validated([good,sparse,dict(good,Net_USDT=0)]))
        self.assertFalse(validated([good,good]))
        families = [dict(Family=name,Score=i,Drawdown=1,Trades=20,Enabled=True,Qualified=i>0)
                    for i,name in enumerate(["Trend","Rotation","Pullback"])]
        steps = [dict(Start="2026-01-01",Families=families)]
        members = portfolio(steps)["Portfolio"][0]["Members"]
        self.assertEqual([f["Family"] for f in members],["Pullback","Rotation"])
        self.assertEqual(len(portfolio(steps,"V3-Solo")["Portfolio"][0]["Members"]),1)
        self.assertEqual(len(portfolio(steps,"V3-NoScreen")["Portfolio"][0]["Members"]),3)

    def test_loss_pause_uses_only_sibling_closes_and_expires(self):
        from types import SimpleNamespace
        now=pd.Timestamp("2026-11-01T10:00Z")
        def closed(hours,tag="Trend"):
            return SimpleNamespace(close_date_utc=now-pd.Timedelta(hours=hours),
                                   close_profit_abs=-5,enter_tag=tag)
        self.assertTrue(Hub.suspended([closed(100),closed(1,"Trend_volatile")],"Trend",now,10))
        for other in [closed(-1),closed(1,"Rotation"),closed(180)]:
            self.assertFalse(Hub.suspended([closed(1),other],"Trend",now,10))
        self.assertFalse(Hub.suspended([closed(48),closed(55)],"Trend",now,10))

    def test_stop_protection_and_stake_caps(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from optimizer_v3 import portfolio
        self.assertEqual(Hub.protected_price(100,101,.001,.009),0)
        self.assertAlmostEqual(Hub.protected_price(100,102,.001,.017),(100.1/.999+102)/2)
        p = portfolio([])
        p["Portfolio"] = [dict(Start="2026-01-01",Members=[dict(Family="Trend"),dict(Family="Pullback")])]
        bot = Hub({"hub":p})
        bot.wallets = SimpleNamespace(get_total_stake_amount=lambda: 900)
        def stake(tag):
            return bot.custom_stake_amount("BTC",pd.Timestamp("2026-02-01"),100,250,5,250,1,tag,"long")
        with patch("strategies.Hub.Trade.get_trades_proxy",return_value=[]) as trades:
            self.assertAlmostEqual(stake("Trend"),450/5.2)
            self.assertAlmostEqual(stake("Trend_volatile"),225/5.2)
            self.assertEqual(stake("Rotation"),0)
            trades.return_value=[SimpleNamespace(enter_tag="Trend",stake_amount=440)]
            self.assertEqual(stake("Trend"),10)

    def test_portfolio_owns_exit_and_flat_window(self):
        from optimizer_v2 import template
        member=dict(Family="Trend",Buy=25,Sell=70,Top=2,FeeMultiple=2,MinAdx=10)
        bot=template()
        bot["Portfolio"]=[dict(Start="2026-01-01",Members=[member]),
                          dict(Start="2026-01-02",Members=[])]
        d=pd.DataFrame(dict(date=pd.date_range("2026-01-01",periods=2,tz="UTC"),
                            fast=2,slow=1,close=3,adx=30,rsi=50,pair_rank=1,move_budget=.01))
        out=Hub({"hub":bot}).portfolio_signals(d,bot)
        self.assertEqual(out.owner.tolist(),["Trend",""])
        self.assertEqual(out.exit_Trend.tolist(),[False,True])
        self.assertTrue(out.exit_Pullback.all())

    def test_v2_gate_and_cash(self):
        from optimizer_v2 import select, accepted, template
        good = dict(Family="Trend",Buy=25,Sell=75,Top=2,FeeMultiple=2,MinAdx=12,
                    Score=1,Trades=10,Return=.2,PF=1.15,Drawdown=5)
        for key,value in dict(Trades=9,Return=0,PF=1.14,Drawdown=5.1).items():
            self.assertFalse(accepted(dict(good, **{key:value})))
        sparse = dict(good, Trades=2,Score=10)
        self.assertEqual(select([good,sparse])["Trades"],10)
        rejected = select([sparse])
        self.assertFalse(rejected["Enabled"])
        d = pd.DataFrame(dict(fast=[2.,2.],slow=1.,adx=30.,close=3.,rsi=[40.,50.],
                              move_budget=.01,pair_rank=[1,3]))
        self.assertEqual(Hub.candidate(d.copy(),template(),good).rotation_buy.tolist(),[True,False])
        self.assertTrue(Hub.candidate(d.copy(),template(),rejected).rotation_sell.all())
        self.assertFalse(Hub.candidate(d.copy(),template(),rejected).rotation_buy.any())
        pull = dict(good,Family="Pullback",Buy=45,Top=3)
        self.assertEqual(Hub.candidate(d.copy(),template(),pull).rotation_buy.tolist(),[False,True])

    def test_dynamic_pair_eligibility(self):
        from types import SimpleNamespace
        bars = pd.DataFrame(dict(date=pd.date_range("2025-01-01",periods=130,freq="15min",tz="UTC"),
                                 close=100.,volume=1000.))
        bot = Hub({"hub":{"Pairs":"A,B","DynamicUniverse":True}})
        bot.dp = SimpleNamespace(get_pair_dataframe=lambda **kw: pd.DataFrame())
        selected = bot.pair_selection(bars,"A",1)
        self.assertFalse(selected.iloc[95])
        self.assertTrue(selected.iloc[96])
        bars.loc[105,"volume"] = 0
        changed = bot.pair_selection(bars,"A",1)
        self.assertTrue(changed.iloc[104])
        self.assertFalse(changed.iloc[-1])
        bars["volume"]=1.
        self.assertFalse(bot.pair_selection(bars,"A",1).any())

    def test_validation_is_prospective_pauseable_and_not_repeated(self):
        import json, tempfile
        from pathlib import Path
        from datetime import datetime, timezone, timedelta
        from validation import eligible, next_command, record
        now = datetime(2026,12,15,tzinfo=timezone.utc)
        step = dict(Enabled=True,Trades=11,Return=2,PF=1.4,Drawdown=2)
        board = dict(Version=2,Results=[dict(End="2026-12-15")],Schedule=[step])
        self.assertFalse(eligible(board,now+timedelta(days=3)))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            control=root/"4-command.json"
            (root/"test.board").write_text(json.dumps(board))
            cmd=next_command(control,now)
            self.assertEqual(cmd["Desired"],"Running")
            (root/"validation.pause").touch()
            self.assertEqual(next_command(control,now)["Desired"],"Paused")
            (root/"validation.pause").unlink()
            self.assertEqual(next_command(control,now)["Id"],cmd["Id"])
            past=now+timedelta(days=30)
            self.assertEqual(next_command(control,past)["Desired"],"Paused")
            report=dict(At=past.isoformat(),Status="Paused",Trades=[dict(Open=True,Profit=1)])
            self.assertFalse(record(control,cmd,report))
            report["Trades"]=[]
            self.assertTrue(record(control,cmd,report))
            self.assertEqual(json.loads((root/"test.paper").read_text())["Status"],"Not qualified")
            self.assertIsNone(next_command(control,now))

    def test_optimizer_periods_and_score(self):
        from optimizer import windows, metrics
        from datetime import date, timedelta
        end = date(2026,12,15)
        starts = windows(end,365)
        self.assertEqual([end-d for d in starts], [timedelta(days=n) for n in (365,270,180,90)])
        self.assertEqual(starts[-2:], windows(end,180))
        self.assertEqual(starts[-1:], windows(end,90))
        score = metrics([2,-1]*5,1000)
        self.assertEqual(score["PF"],2)
        self.assertEqual(score["Return"],0.5)
        self.assertGreater(score["Score"],metrics([5],1000)["Score"])
        self.assertIsNone(metrics([],1000)["PF"])

    def test_fee_filter_and_scheduled_limits(self):
        d = pd.DataFrame(dict(regime="trend", sell_score=1, pair_rank=1, setup_ready=True,
                              buy_score=7, move_budget=[.001,.005,.008]))
        bot = {"Fee":.1}
        self.assertEqual(Hub.apply_limits(d,bot,7,5,1,0).rotation_buy.tolist(),[True]*3)
        self.assertEqual(Hub.apply_limits(d,bot,7,5,1,3).rotation_buy.tolist(),[False,False,True])
        limits = pd.Series([0.,1.,3.])
        self.assertEqual(Hub.apply_limits(d,bot,7,5,1,limits).rotation_buy.tolist(),[True]*3)

    def test_rotation_pair_rank_is_causal_and_requires_peers(self):
        from types import SimpleNamespace
        dates = pd.date_range("2026-01-01", periods=130, freq="15min", tz="UTC")
        bars = pd.DataFrame(dict(date=dates, close=np.arange(130)+100., volume=10.))
        peer = bars.copy()
        peer["close"] = 100.
        bot = Hub({"hub": {"Pairs": "A,B"}})
        bot.dp = SimpleNamespace(get_pair_dataframe=lambda **kw: peer)
        selected = bot.pair_selection(bars, "A", 1)
        self.assertFalse(selected.iloc[:96].any())
        self.assertTrue(selected.iloc[96:].all())
        peer.loc[120:, "close"] = 500
        changed = bot.pair_selection(bars, "A", 1)
        pd.testing.assert_series_equal(selected[:120], changed[:120])
        self.assertFalse(changed.iloc[-1])
        peer = peer.drop(index=110)
        self.assertFalse(bot.pair_selection(bars, "A", 1).iloc[110])
        self.assertTrue(bot.pair_selection(bars, "A", 0).all())

    def test_rotation_switch_scores_and_target(self):
        from compare_rotation import rotation
        settings = rotation("Unranked")
        bot = Hub({"hub":settings})
        d = pd.DataFrame(dict(close=[99.,101.]*15, open=100., high=101.1, low=98.9,
                              fast=100., slow=95., low_band=100., mid=104., adx=30.,
                              hist=[-1.,1.]*15, rsi=[30.,55.]*15, volume=1.))
        d.loc[27, "adx"] = 10
        d.loc[29, "slow"] = 110
        result = bot.rotation(d.copy(), "A", settings)
        self.assertEqual(result.regime.iloc[[25,27,29]].tolist(), ["trend","range","bear"])
        self.assertEqual(result.rotation_buy.iloc[[25,27,29]].tolist(), [True,True,False])
        self.assertTrue(result.rotation_sell.iloc[29])
        self.assertEqual(result.buy_score.iloc[25], 10)
        settings["Parameters"].update(Macd=0, Momentum=0, TargetAtr=1)
        changed = bot.rotation(d.copy(), "A", settings)
        self.assertFalse(changed.rotation_buy.iloc[25])
        self.assertGreater(changed.roi_target.iloc[25], changed.roi_target.iloc[27])
        self.assertLessEqual(changed.roi_target.max(), 0.04)

    def test_partial_exit_once_and_minimum_stake(self):
        from types import SimpleNamespace
        from compare_rotation import rotation
        bot = Hub({"hub":rotation("Standard")})
        bot.bot_start()
        self.assertTrue(bot.use_custom_roi)
        trade = SimpleNamespace(stake_amount=250, amount=2.5, has_open_orders=False,
                                nr_of_successful_exits=0)
        self.assertIsNone(bot.adjust_trade_position(trade,None,100,0.009,5))
        self.assertIsNone(bot.adjust_trade_position(trade,None,100,0.02,130))
        self.assertEqual(bot.adjust_trade_position(trade,None,100,0.02,5),(-125,"scale_out"))
        trade.nr_of_successful_exits = 1
        self.assertIsNone(bot.adjust_trade_position(trade,None,100,0.02,5))
        bot = Hub({"hub":rotation("Fixed")})
        bot.bot_start()
        self.assertFalse(bot.use_custom_roi)

    def test_delayed_adaptive_stop(self):
        from types import SimpleNamespace
        now = pd.Timestamp("2026-11-01T10:00Z")
        bot = Hub({"hub": dict(AtrStopMultiple=4, AdaptiveAtr=True, TrailStartPercent=1)})
        bar = pd.DataFrame([dict(date=now-pd.Timedelta(minutes=15), close=102,
                                 stop_atr=1, volatile=True)])
        bot.dp = SimpleNamespace(get_analyzed_dataframe=lambda *_: (bar, None))
        t = SimpleNamespace(open_date_utc=now, calc_profit_ratio=lambda rate: (rate-100)/100)
        self.assertIsNone(bot.custom_stoploss("BTC", t, now, 104, .04))
        t.open_date_utc = bar.date[0]
        self.assertAlmostEqual(bot.custom_stoploss("BTC", t, now, 104, .04), 7/104)
        bar.loc[0, "volatile"] = False
        self.assertAlmostEqual(bot.custom_stoploss("BTC", t, now, 104, .04), 6/104)
        bar.loc[0, "close"] = 100
        self.assertIsNone(bot.custom_stoploss("BTC", t, now, 104, .04))

    def test_loss_wait_uses_most_recent_pair_trade(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        now = pd.Timestamp("2026-11-01T10:00Z")
        bot = Hub({"hub": dict(LossCooldownCandles=8), "runmode": SimpleNamespace(value="backtest")})
        loss = SimpleNamespace(close_date_utc=now-pd.Timedelta(hours=1), close_profit_abs=-1)
        win = SimpleNamespace(close_date_utc=now, close_profit_abs=2)
        with patch("strategies.Hub.Trade.get_trades_proxy", return_value=[loss]) as query:
            args = ("BTC", "", 1, 1, "", now, "", "long")
            self.assertFalse(bot.confirm_trade_entry(*args))
            query.assert_called_once_with(pair="BTC", is_open=False, close_date=now-pd.Timedelta(hours=2))
            query.return_value = [win, loss]
            self.assertTrue(bot.confirm_trade_entry(*args))

    def test_fresh_signal(self):
        bot = Hub({"hub": dict(Strategy="Trend", Threshold=20, SignalReset=True)})
        bars = pd.DataFrame(dict(fast=2, slow=1, adx=[30, 10, 30, 30, 10, 30], volume=10))
        self.assertEqual(bot.populate_entry_trend(bars, {}).enter_long.fillna(0).tolist(),
                         [0, 0, 1, 0, 0, 1])

    def test_training_selection_and_sparse_fallback(self):
        from walk_forward import choose
        rows = [dict(ATR=m, Trades=10, Net_USDT=m, Drawdown_pct=2) for m in (3,4,5)]
        self.assertEqual(choose(rows), (5, "trained"))
        rows[0]["Trades"] = 9
        self.assertEqual(choose(rows), (4, "sparse"))

    def test_all_templates_use_only_available_candles(self):
        x = np.arange(500, dtype=float)
        close = 100 + np.sin(x / 5) + x / 25
        bars = pd.DataFrame(dict(close=close, open=close-.6, high=close+.1,
                                 low=close-.1, volume=x+5))
        for name in ("Momentum", "Trend", "Reversion", "Volume", "Pullback", "Breakout"):
            bot = Hub({"hub": {"Strategy": name, "Threshold": 40}})
            def signals(frame):
                d = bot.populate_indicators(frame.copy(), {})
                return bot.populate_exit_trend(bot.populate_entry_trend(d, {}), {})
            short = signals(bars.iloc[:350])
            pd.testing.assert_frame_equal(short, signals(bars).iloc[:350])

    def test_closed_bar_boundary_and_missing_data(self):
        # The last 4h candle turns bullish at 04:00. No earlier decision may see it.
        higher = pd.DataFrame(dict(date=pd.date_range(end="2026-01-10", periods=80, freq="4h", tz="UTC"),
                                   close=[100.]*79+[110.], volume=10.))
        base = pd.DataFrame(dict(date=pd.to_datetime(["2026-01-10 03:30","2026-01-10 03:45",
            "2026-01-10 04:00","2026-01-10 07:45"], utc=True)), index=[8,9,10,11])
        self.assertEqual(Hub.confirmation(base,higher,"4h",50).tolist(),[False,True,True,False])
        self.assertFalse(Hub.confirmation(base,higher.iloc[:-1],"4h",50).any())
        self.assertFalse(Hub.confirmation(base,higher.drop(index=75),"4h",50).any())
        hourly = higher.copy()
        hourly.date = pd.date_range(end="2026-01-10 03:00", periods=80, freq="1h", tz="UTC")
        self.assertEqual(Hub.confirmation(base,hourly,"1h",50).tolist(),[False,True,True,False])

    def test_btc_gate_and_cooldown(self):
        from types import SimpleNamespace
        config = dict(Strategy="Trend", MultiTimeframe=True, BtcFilter=True,
                      CooldownCandles=4, Threshold=20)
        bot = Hub({"hub": config})
        bot.dp = SimpleNamespace(current_whitelist=lambda: ["ETH/USDT"])
        self.assertIn(("BTC/USDT","4h"), bot.informative_pairs())
        self.assertEqual(bot.protections, [dict(method="CooldownPeriod",stop_duration_candles=4)])
        bars = pd.DataFrame(dict(fast=2,slow=1,adx=30,volume=10,confirmed_4h=True,
                                 confirmed_1h=True,volatile=False,btc_allowed=[False,True]))
        self.assertEqual(bot.populate_entry_trend(bars,{}).enter_long.fillna(0).tolist(),[0,1])

    def test_atr_stop_uses_last_closed_bar(self):
        from types import SimpleNamespace
        now=pd.Timestamp("2026-11-01T10:00Z")
        bot=Hub({"hub":{"AtrStopMultiple":2}})
        bar=pd.DataFrame([dict(date=now-pd.Timedelta(minutes=15),close=100,stop_atr=2)])
        bot.dp=SimpleNamespace(get_analyzed_dataframe=lambda *_:(bar,None))
        self.assertAlmostEqual(bot.custom_stoploss("BTC",None,now,101,0),5/101)
        self.assertIsNone(bot.custom_stoploss("BTC",None,now,95,0))
        self.assertIsNone(bot.custom_stoploss("BTC",None,now+pd.Timedelta(minutes=15),101,0))
        self.assertIsNone(bot.custom_stoploss("BTC",None,now-pd.Timedelta(minutes=5),101,0))

    def test_mtf_keeps_exits_and_blocks_unconfirmed_entries(self):
        b = dict(Strategy="Trend", Threshold=20, MultiTimeframe=True, ReducedStakePercent=40)
        bot = Hub({"hub": b})
        bars = pd.DataFrame(dict(fast=[2,2,2,2,0], slow=1, adx=30, volume=10,
                                 confirmed_4h=[False,True,True,True,False],
                                 confirmed_1h=[True,False,True,True,False],
                                 volatile=[False,False,False,True,False]))
        result=bot.populate_exit_trend(bot.populate_entry_trend(bars,{}),{})
        self.assertEqual(result.enter_tag.dropna().tolist(),["Trend","Trend_volatile"])
        self.assertEqual(result.exit_long.iloc[-1],1)
        self.assertEqual(bot.custom_stake_amount("",None,10,250,10,1000,1,"Trend_volatile","long"),100)
        self.assertEqual(bot.custom_stake_amount("",None,10,250,101,1000,1,"Trend_volatile","long"),0)

    def test_regime_filters_and_size(self):
        params = dict(AdxLimit=25, AtrLimit=1, SizePct=50)
        b = dict(Strategy="Regime", Threshold=35, Parameters=params)
        bot = Hub({"hub": b})
        bars = pd.DataFrame(dict(close=[8.,10.,15.,10.,16.], mid=11., low_band=9.,
            ceiling=12., volume=5., volume_floor=4., atr_percent=[0.,0.,2.,0.,1.],
            fast=[12.,12.,12.,8.,8.], slow=10., adx=[18.,18.,30.,30.,30.], rsi=25.))
        d = bot.populate_entry_trend(bot.regime_signals(bars,b),{})
        self.assertEqual(d.enter_tag.dropna().tolist(), ["sideways","bullish_volatile"])
        self.assertEqual(d.regime.iloc[-1], "bearish")
        for tag, expected in [("bullish_volatile",125),("sideways",250)]:
            self.assertEqual(bot.custom_stake_amount("",None,10,250,10,1000,1,tag,"long"),expected)

    def test_advanced_trigger_filters_and_exit_priority(self):
        bars = pd.DataFrame(dict(close=[8., 10., 10.], low_band=9., mid=11.,
            ceiling=12., floor=7., hist=[-1., 1., 2.], rsi=[25., 42., 45.],
            fast=12., slow=10., adx=18., volume=5., volume_floor=6.))
        p = dict(AdxLimit=25, Upper=70, BandBuy=1, Oversold=1, Range=1, MeanSell=1)
        def buy():
            return Hub.advanced_signals(bars.copy(), dict(Parameters=p, Threshold=35)).advanced_buy.tolist()
        self.assertEqual(buy(), [False, True, False])
        p["Liquid"] = 1
        self.assertFalse(any(buy()))
        del p["Liquid"]
        p["ChannelBuy"] = 1
        self.assertTrue(buy()[1])
        bars.loc[1, "mid"] = 10.
        self.assertFalse(any(buy()))

    def test_channel_excludes_current_high_and_checks_volume(self):
        bars = pd.DataFrame({k:[10.0]*50 for k in ("open","close","high","low","volume")})
        bars.loc[49, ["close","high","volume"]] = [11,12,15]
        params = {"Volume":1.5}
        bot = Hub({"hub":{"Strategy":"Breakout","Threshold":40,"Parameters":params}})
        for ratio,expected in [(1.5,True),(2,False)]:
            params["Volume"]=ratio
            d=bot.populate_indicators(bars.copy(),{})
            self.assertEqual(bot.populate_entry_trend(d,{})["enter_long"].iloc[-1]==1,expected)

if __name__ == "__main__":
    unittest.main()

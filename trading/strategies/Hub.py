import json
from pandas import Series, Timedelta, concat
from pathlib import Path
from datetime import datetime, timezone
import talib.abstract as ta
from freqtrade.strategy import IStrategy
from freqtrade.persistence import Trade

class Hub(IStrategy):
    timeframe = "15m"
    stoploss = -0.05
    minimal_roi = {"0": 0.04}
    startup_candle_count = 150

    def __init__(self, config):
        super().__init__(config)
        if config.get("hub", {}).get("Strategy") in ("Rebound", "Rally", "Pulse"):
            self.startup_candle_count = 700

    def bot_start(self, **kwargs):
        bot = self.config["hub"]
        self.use_custom_roi = bot["Strategy"] in ("Rally","Pulse") or (
            bot["Strategy"] == "Rotation" and bot["Parameters"]["TargetAtr"] > 0)

    def custom_roi(self, pair, trade, current_time, **kwargs):
        bot = self.config["hub"]
        if bot["Strategy"] in ("Rally","Pulse"):
            return (bot["Parameters"]["RallyTarget"] if Hub.is_rally(trade.enter_tag) else bot["Target"]) / 100
        frame, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        if frame.empty:
            return None
        bar = frame.iloc[-1]
        if not Timedelta(minutes=15) <= current_time - bar.date < Timedelta(minutes=30):
            return None
        return float(bar.roi_target)

    def adjust_trade_position(self, trade, current_time, current_rate, current_profit,
                              min_stake, **kwargs):
        bot = self.config["hub"]
        if bot["Strategy"] != "Rotation" or trade.has_open_orders or trade.nr_of_successful_exits:
            return None
        p = bot["Parameters"]
        fraction = p["PartialPct"] / 100
        if not fraction or current_profit < p["PartialAt"] / 100:
            return None
        if trade.amount * current_rate * min(fraction, 1-fraction) < (min_stake or 0):
            return None
        return -trade.stake_amount * fraction, "scale_out"

    def pair_rank(self, d, pair):
        strength, liquidity = {}, {}
        dynamic = self.config["hub"].get("DynamicUniverse")
        for symbol in sorted(self.config["hub"]["Pairs"].split(",")):
            bars = d if symbol == pair else self.dp.get_pair_dataframe(pair=symbol, timeframe="15m")
            if bars is None or bars.empty:
                if dynamic and symbol != pair:
                    continue
                return Series(float("inf"), index=d.index)
            price = bars.close.set_axis(bars.date)
            turnover = (bars.volume * bars.close).set_axis(bars.date).rolling(96).sum()
            valid = (price.index.to_series().diff(96) == Timedelta(days=1)) & (turnover > 0)
            if dynamic:
                active = bars.volume.set_axis(bars.date).gt(0).rolling(96).sum().eq(96)
                valid &= active & (turnover >= 5_000_000)
            trend = price.rolling(20).mean() / price.rolling(50).mean() - 1
            strength[symbol] = (price.pct_change(96, fill_method=None) + trend).where(valid)
            liquidity[symbol] = turnover.where(valid)
        # Compare only aligned closed bars. A missing peer invalidates that timestamp.
        moves = concat(strength, axis=1).reindex(d.date)
        volume = concat(liquidity, axis=1).reindex(d.date)
        score = 2 * moves.rank(axis=1) + volume.rank(axis=1)
        ranks = score.rank(axis=1, ascending=False, method="first")
        if dynamic:
            return ranks[pair].fillna(float("inf")).set_axis(d.index)
        return ranks[pair].where(score.notna().all(axis=1), float("inf")).set_axis(d.index)

    @staticmethod
    def recovery(d, bot):
        p = bot["Parameters"]
        d["rsi"] = ta.RSI(d, timeperiod=14)
        d["day_move"] = 100 * (d.close / d.close.shift(96) - 1)
        d["recent_rsi"] = d.rsi.shift().rolling(int(p["Window"])).min()
        d["prior_high"] = d.high.shift().rolling(int(p["Reclaim"])).max()
        d["turnover"] = (d.close * d.volume).rolling(96).sum()
        complete = (d.date.diff().eq(Timedelta(minutes=15)) & (d.volume > 0)).rolling(96).sum().eq(96)
        d["recovery_buy"] = (complete & (d.turnover >= 5_000_000) &
                             (d.day_move <= -p["Drop"]) & (d.recent_rsi <= bot["Threshold"]) &
                             (d.close > d.prior_high) & (d.close > d.open))
        if bot.get("DelayEntry") and bot["Strategy"] == "Recovery":
            d["recovery_buy"] = complete & d.recovery_buy.shift(1,fill_value=False)
        return d

    @staticmethod
    def btc_week(btc):
        # Require a full week of active, consecutive, closed quarter hours.
        active = btc.volume.gt(0) & btc.date.diff().eq(Timedelta(minutes=15))
        move = 100 * (btc.close / btc.close.shift(672) - 1)
        return move.where(active.rolling(672).sum().eq(672)).set_axis(btc.date)

    @staticmethod
    def is_rally(tag):
        return (tag or "").startswith("rally_")

    @staticmethod
    def rally_setup(d, btc, week, p):
        # The current bar closes before the order. Both weekly returns end at that same bar.
        relative = Hub.btc_week(d).set_axis(d.index)
        eligible = (week > max(p["Band"], p["RallyMin"])) & (relative >= week)
        mode = p["RallyMode"]
        if mode == 1:
            high = d.high.shift().rolling(672).max()
            return eligible & (d.close > high), "rally_breakout"
        if mode not in (2, 3):
            raise ValueError("Unsupported rally confirmation")
        fast = btc.close.rolling(96).mean()
        slow = btc.close.rolling(288).mean()
        trend = (btc.close > fast) & (fast > slow)
        source = btc if mode == 2 else d
        rsi = Series(ta.RSI(source.close, timeperiod=14), index=source.index)
        cross = rsi.ge(50) & rsi.shift().lt(50)
        if p.get("DipRsi",50) < 50:
            # Require a pullback in the hour before the crossover. Exclude the signal bar.
            cross &= rsi.shift().rolling(4).min().le(p["DipRsi"])
        def aligned(mask, dates):
            return mask.set_axis(dates).reindex(d.date, fill_value=False).set_axis(d.index)
        confirmed = aligned(trend, btc.date) & aligned(cross, source.date)
        return eligible & confirmed, "rally_btc" if mode == 2 else "rally_pair"

    @staticmethod
    def rebound(d, btc, bot):
        p = bot["Parameters"]
        d["rebound_buy"] = False
        d["setup"] = ""
        if btc is None or btc.empty or not btc.date.is_unique:
            return d
        week = Hub.btc_week(btc).reindex(d.date).set_axis(d.index)
        d["btc_week"] = week
        valid = (d.volume.gt(0) & d.date.diff().eq(Timedelta(minutes=15))).rolling(96).sum().eq(96)
        liquid = valid & d.turnover.ge(5_000_000) & week.notna()
        peak = d.high.shift().rolling(96).max()
        baseline = d.volume.shift().rolling(96).median()
        shock = ((d.low <= peak * (1-p["Drawdown"]/100)) & (d.low > 0) &
                 (d.close >= d.low * (1+p["Bounce"]/100)) &
                 (d.volume >= baseline * p["Volume"]))
        oversold = d.recovery_buy
        if not bot.get("IgnoreRegime"):
            shock &= week <= p["Band"]
            oversold = oversold & (week < -p["Band"])
        if bot["Strategy"]=="Pulse" and p["ConfirmVolume"]:
            # Only the next closed candle can confirm a shock. Never carry it across a gap.
            shock = ((shock & liquid).shift(1,fill_value=False) & (d.close > d.high.shift())
                     & (week <= p["Band"]))
        d.loc[oversold, "setup"] = "oversold"
        d.loc[shock, "setup"] = "volume_rebound"
        if bot["Strategy"] in ("Rally","Pulse"):
            rally, tag = Hub.rally_setup(d, btc, week, p)
            d.loc[rally, "setup"] = tag
        if bot.get("DelayEntry"):
            d["setup"] = d.setup.where(liquid,"").shift(1,fill_value="")
        d["rebound_buy"] = liquid & d.setup.ne("")
        return d

    @staticmethod
    def candidate(d, bot, step):
        family = step["Family"]
        if family == "Rotation":
            Hub.apply_limits(d, bot, step["Buy"], step["Sell"], step["Top"], step["FeeMultiple"])
            buy, sell = d.rotation_buy, d.rotation_sell
        elif family == "Trend":
            buy = (d.fast > d.slow) & (d.adx >= step["Buy"]) & (d.close > d.fast)
            sell = (d.fast < d.slow) | (d.rsi >= step["Sell"])
        elif family == "Pullback":
            buy = (d.fast > d.slow) & (d.rsi.shift() <= step["Buy"]) & (d.rsi > step["Buy"])
            sell = (d.fast < d.slow) | (d.rsi >= step["Sell"])
        else:
            raise ValueError("Invalid optimizer family")
        cost = bot["Fee"] / 100
        eligible = (d.pair_rank <= step["Top"]) & (d.move_budget >= 2*cost/(1-cost)*step["FeeMultiple"])
        d["rotation_buy"] = buy & eligible & ~sell & (d.adx >= step["MinAdx"])
        d["rotation_sell"] = sell
        if not step.get("Enabled", True):
            d["rotation_buy"], d["rotation_sell"] = False, True
        return d

    def pair_selection(self, d, pair, limit):
        return self.pair_rank(d, pair) <= limit if limit else Series(True, index=d.index)

    @staticmethod
    def apply_limits(d, bot, buy, sell, top, fee):
        d["rotation_sell"] = (d.regime == "bear") | (d.sell_score >= sell)
        d["selected"] = (top == 0) | (d.pair_rank <= top)
        # A two-ATR move is a volatility proxy, not a return forecast.
        cost = bot["Fee"] / 100
        hurdle = 2 * cost / (1 - cost) * fee
        d["rotation_buy"] = (d.setup_ready & (d.buy_score >= buy) & d.selected
                             & ~d.rotation_sell & (d.move_budget >= hurdle))
        return d

    def rotation(self, d, pair, bot):
        p = bot["Parameters"]
        strong = d.adx >= p["AdxLimit"]
        bull = strong & (d.fast > d.slow)
        bear = strong & ~bull
        d["regime"] = "range"
        d.loc[bull, "regime"] = "trend"
        d.loc[bear, "regime"] = "bear"
        # Trend follows momentum, range requires a recovery from an oversold bar.
        trend_setup = (d.close > d.fast) & (d.close.shift() <= d.fast.shift())
        range_setup = (d.close > d.low_band) & (d.close.shift() <= d.low_band.shift())
        setup = (bull & trend_setup) | (~strong & range_setup)
        momentum = (bull & d.rsi.between(50, 70)) | (~strong & (d.rsi.shift() < 40))
        macd = (bull & (d["hist"] > 0)) | (~strong & (d["hist"] > d["hist"].shift()))
        liquid = d.volume >= d.volume.shift().rolling(20).mean()
        d["buy_score"] = (setup * p["Setup"] + momentum * p["Momentum"]
                          + macd * p["Macd"] + liquid * p["Liquidity"])
        d["sell_score"] = (((bull & (d.close < d.fast)) | (~strong & (d.close >= d.mid))) * p["Setup"]
                           + ((bull & (d.rsi < 45)) | (~strong & (d.rsi > 60))) * p["Momentum"]
                           + (d["hist"] < 0) * p["Macd"] + (liquid & (d.close < d.open)) * p["Liquidity"])
        ready = d[["adx","slow","hist","rsi","low_band"]].notna().all(axis=1)
        d["setup_ready"] = ready & ~bear & setup
        d["pair_rank"] = self.pair_rank(d, pair) if p["TopPairs"] else 0
        atr = ta.ATR(d, timeperiod=14) / d.close
        floor = (p["PartialAt"] + 0.25 if p["PartialPct"] else 0.25) / 100
        d["roi_target"] = (atr * p["TargetAtr"] * (1 + bull * 0.5)).clip(
            lower=floor, upper=bot["Target"]/100)
        d["move_budget"] = (2 * atr).clip(upper=bot["Target"]/100)
        if bot.get("Portfolio"):
            return self.portfolio_signals(d, bot)
        if bot.get("V2Steps"):
            from pandas import Timestamp
            d["rotation_buy"], d["rotation_sell"] = False, True
            for step in bot["V2Steps"]:
                part = self.candidate(d.copy(), bot, step)
                active = d.date >= Timestamp(step["Start"], tz="UTC")
                for col in ("rotation_buy","rotation_sell"):
                    d.loc[active, col] = part.loc[active, col]
            return d
        limits = dict(Buy=bot["Threshold"], Sell=p["SellScore"], Top=p["TopPairs"],
                      FeeMultiple=p.get("FeeMultiple", 0))
        if bot.get("Schedule"):
            from pandas import Timestamp
            limits = {k: Series(v, index=d.index, dtype=float) for k,v in limits.items()}
            for step in bot["Schedule"]:
                active = d.date >= Timestamp(step["Start"], tz="UTC")
                for key in limits:
                    limits[key].loc[active] = step[key]
        return self.apply_limits(d, bot, *limits.values())

    def portfolio_signals(self, d, bot):
        from pandas import Timestamp
        d["owner"] = ""
        d["rotation_sell"] = False  # Each open position uses its own exit via custom_exit.
        families = ("Rotation", "Trend", "Pullback")
        for family in families:
            d["exit_"+family] = True
        for step in bot["Portfolio"]:
            active = d.date >= Timestamp(step["Start"], tz="UTC")
            d.loc[active, "owner"] = ""
            for family in families:
                d.loc[active, "exit_"+family] = True
            for member in step["Members"]:
                part = self.candidate(d.copy(), bot, member)
                family = member["Family"]
                d.loc[active, "exit_"+family] = part.loc[active, "rotation_sell"]
                # A spot pair can only have one owner. Members are sorted by training score.
                d.loc[active & part.rotation_buy & d.owner.eq(""), "owner"] = family
        d["rotation_buy"] = d.owner.ne("")
        return d

    @staticmethod
    def suspended(closed, family, now, limit):
        # Reconstruct the trip time from closed trades, including after a restart.
        events = sorted((t.close_date_utc, t.close_profit_abs or 0) for t in closed
                        if (t.enter_tag or "").split("_")[0] == family and t.close_date_utc <= now)
        return any(sum(p for at,p in events if end-Timedelta(days=7) < at <= end) <= -limit
                   for end,_ in events if end > now-Timedelta(hours=48))

    @staticmethod
    def protected_price(entry, close, fee, net):
        if net < 0.01:
            return 0
        breakeven = entry * (1+fee)/(1-fee)
        return breakeven + (close-breakeven)*0.5

    def informative_pairs(self):
        if not self.config["hub"].get("MultiTimeframe"):
            return []
        pairs = list(self.dp.current_whitelist())
        if self.config["hub"].get("BtcFilter") and "BTC/USDT" not in pairs:
            pairs.append("BTC/USDT")
        return [(pair, frame) for pair in pairs for frame in ("1h", "4h")]

    @property
    def protections(self):
        candles = self.config["hub"].get("CooldownCandles", 0)
        if not candles:
            return []
        return [{"method": "CooldownPeriod", "stop_duration_candles": candles}]

    def custom_stoploss(self, pair, trade, current_time, current_rate, current_profit, **kwargs):
        multiple = self.config["hub"].get("AtrStopMultiple", 0)
        if not multiple or current_rate <= 0:
            return None
        frame, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        if frame.empty:
            return None
        # Anchor to a completed close, not the current backtest candle's high.
        bar = frame.iloc[-1]
        if not Timedelta(minutes=15) <= current_time - bar["date"] < Timedelta(minutes=30):
            return None
        bot = self.config["hub"]
        delay = bot.get("TrailStartPercent", 0)
        if delay and (bar["date"] < trade.open_date_utc or
                      trade.calc_profit_ratio(bar["close"]) < delay / 100):
            # Skipping an update never loosens an already raised stop.
            return None
        if bot.get("AdaptiveAtr") and bar["volatile"]:
            multiple += 1
        stop = bar["close"] - multiple * bar["stop_atr"]
        if bot.get("ProfitLock"):
            stop = max(stop, self.protected_price(trade.open_rate, bar["close"], bot["Fee"]/100,
                                                  trade.calc_profit_ratio(bar["close"])))
        if not 0 < stop < current_rate or not bar["stop_atr"] > 0:
            return None
        return (current_rate - stop) / current_rate

    @staticmethod
    def confirmation(d, higher, frame, floor):
        if higher is None or higher.empty:
            return Series(False, index=d.index)
        duration = Timedelta(frame)
        # Timestamps mark opens. At 03:45 the 15m bar closes at 04:00,
        # so the 00:00-04:00 bar can first be used for the 04:00 order.
        required = (d.date + Timedelta(minutes=15)).dt.floor(frame) - duration
        fast = ta.EMA(higher, timeperiod=20)
        if frame == "4h":
            ok = fast > ta.EMA(higher, timeperiod=50)
            length = 50
        else:
            ok = higher.close > fast
            if floor is not None:
                ok = ok & (ta.RSI(higher, timeperiod=14) >= floor)
            length = 20
        consecutive = higher.date.diff().eq(duration).rolling(length-1).sum().eq(length-1)
        valid = (ok & consecutive & (higher.volume > 0)).set_axis(higher.date)
        # Only an exact match is valid. Do not carry a stale filter across a data gap.
        return valid.reindex(required, fill_value=False).set_axis(d.index)

    def populate_indicators(self, dataframe, metadata):
        d = self.base_indicators(dataframe)
        bot = self.config["hub"]
        if bot["Strategy"] == "Rotation":
            d = self.rotation(d, metadata["pair"], bot)
        if bot["Strategy"] in ("Rebound","Rally","Pulse"):
            btc = d if metadata["pair"] == "BTC/USDT" else self.dp.get_pair_dataframe(pair="BTC/USDT", timeframe="15m")
            d = self.rebound(d, btc, bot)
        if not bot.get("MultiTimeframe"):
            return d
        if self.timeframe != "15m":
            raise ValueError("Multi-timeframe requires 15m base candles")
        for frame in ("1h", "4h"):
            higher = self.dp.get_pair_dataframe(pair=metadata["pair"], timeframe=frame)
            d["confirmed_" + frame] = self.confirmation(d, higher, frame, bot["HourlyRsiFloor"])
        if bot.get("BtcFilter"):
            d["btc_allowed"] = True
            for frame in ("1h", "4h"):
                btc = self.dp.get_pair_dataframe(pair="BTC/USDT", timeframe=frame)
                d["btc_allowed"] &= self.confirmation(d, btc, frame, None)
        d["stop_atr"] = ta.ATR(d, timeperiod=14)
        if bot["Strategy"] != "Regime":
            d["volatile"] = 100 * d.stop_atr / d.close >= bot["VolatilityThreshold"]
        return d

    def base_indicators(self, dataframe):
        d = dataframe
        bot = self.config["hub"]
        name = bot["Strategy"]
        params = bot.get("Parameters", {})
        def period(key, default):
            return int(params.get(key, default))

        if name in ("Recovery", "Rebound", "Rally", "Pulse"):
            return self.recovery(d, bot)
        if name in ("Advanced", "Regime", "Rotation"):
            d["rsi"] = ta.RSI(d, timeperiod=14)
            d["adx"] = ta.ADX(d, timeperiod=14)
            d["fast"] = ta.EMA(d, timeperiod=20)
            d["slow"] = ta.EMA(d, timeperiod=50)
            d["hist"] = ta.MACD(d)["macdhist"]
            width = 2.0 if name == "Rotation" else float(params["Width"])
            bands = ta.BBANDS(d, timeperiod=20, nbdevup=width, nbdevdn=width)
            d["low_band"], d["mid"] = bands["lowerband"], bands["middleband"]
            if name == "Rotation":
                return d
            d["volume_floor"] = d.volume.shift().rolling(20).mean() * params["Volume"]
            d["ceiling"] = d.high.shift().rolling(int(params["Window"])).max()
            d["floor"] = d.low.shift().rolling(int(params["Exit"])).min()
            if name == "Regime":
                d["atr_percent"] = 100 * ta.ATR(d, timeperiod=14) / d.close
                return self.regime_signals(d, bot)
            return self.advanced_signals(d, bot)
        if name in ("Momentum", "Pullback", "Reversion"):
            d["rsi"] = ta.RSI(d, timeperiod=period("Rsi", 14))
        if name == "Momentum":
            d["hist"] = ta.MACD(d, fastperiod=period("Fast", 12),
                                slowperiod=period("Slow", 26),
                                signalperiod=period("Signal", 9))["macdhist"]
        elif name in ("Trend", "Pullback"):
            d["fast"] = ta.EMA(d, timeperiod=period("Fast", 20))
            d["slow"] = ta.EMA(d, timeperiod=period("Slow", 50))
            if name == "Trend":
                d["adx"] = ta.ADX(d, timeperiod=period("Adx", 14))
        elif name == "Reversion":
            width = float(params.get("Width", 2))
            bands = ta.BBANDS(d, timeperiod=period("Band", 20), nbdevup=width, nbdevdn=width)
            d["low_band"], d["mid"] = bands["lowerband"], bands["middleband"]
        elif name in ("Volume", "Breakout"):
            d["volume_floor"] = d.volume.shift().rolling(20).mean() * params.get("Volume", 1.5)
            if name == "Volume":
                d["ema"] = ta.EMA(d, timeperiod=period("Average", 21))
            else:
                d["ceiling"] = d.high.shift().rolling(period("Window", 20)).max()
                d["floor"] = d.low.shift().rolling(period("Exit", 10)).min()
        else:
            raise ValueError("Unknown strategy")
        return d

    @staticmethod
    def advanced_signals(d, bot):
        p, level = bot["Parameters"], bot["Threshold"]
        h = d["hist"]
        triggers = {
            "BandBuy": (d.close.shift() <= d.low_band.shift()) & (d.close > d.low_band),
            "ChannelBuy": (d.close > d.ceiling) & (d.close.shift() <= d.ceiling.shift()),
            "MacdBuy": (h > 0) & (h.shift() <= 0),
            "RsiBuy": (d.rsi > level) & (d.rsi.shift() <= level),
        }
        filters = {
            "Oversold": d.rsi.shift() <= level,
            "Range": d.adx < p["AdxLimit"],
            "Strength": d.adx >= p["AdxLimit"],
            "Uptrend": d.fast > d.slow,
            "Liquid": d.volume >= d.volume_floor,
        }
        exits = {
            "MeanSell": d.close >= d.mid,
            "ChannelSell": d.close < d["floor"],
            "MacdSell": (h < 0) & (h.shift() >= 0),
            "TrendSell": d.fast < d.slow,
            "RsiSell": d.rsi >= p["Upper"],
        }
        def combine(rules, require_all=False):
            selected = [v for k, v in rules.items() if p.get(k) == 1]
            if not selected and not require_all:
                raise ValueError("Missing buy or sell rule")
            mask = Series(require_all, index=d.index)
            for condition in selected:
                mask = mask & condition if require_all else mask | condition
            return mask

        d["advanced_sell"] = combine(exits)
        d["advanced_buy"] = combine(triggers) & combine(filters, True) & ~d.advanced_sell
        return d

    @staticmethod
    def regime_signals(d, bot):
        p = bot["Parameters"]
        trending = d.adx >= p["AdxLimit"]
        ready = d[["adx", "fast", "slow", "atr_percent"]].notna().all(axis=1)
        d["regime"] = "unknown"
        d.loc[ready & ~trending, "regime"] = "sideways"
        d.loc[ready & trending & (d.fast > d.slow), "regime"] = "bullish"
        d.loc[ready & trending & (d.fast <= d.slow), "regime"] = "bearish"
        d["volatile"] = d.atr_percent >= p["AtrLimit"]
        d["trend_entry"] = ((d.regime == "bullish") & (d.close > d.ceiling)
                            & (d.close.shift() <= d.ceiling.shift()) & (d.volume >= d.volume_floor))
        d["range_entry"] = ((d.regime == "sideways") & (d.close.shift() <= d.low_band.shift())
                            & (d.close > d.low_band) & (d.close < d.mid)
                            & (d.rsi.shift() <= bot["Threshold"]))
        return d

    def custom_stake_amount(self, pair, current_time, current_rate, proposed_stake,
                            min_stake, max_stake, leverage, entry_tag, side, **kwargs):
        bot = self.config["hub"]
        if bot.get("Strategy") in ("Recovery","Rebound","Rally","Pulse"):
            try:
                equity = min(bot["Balance"], self.wallets.get_total_stake_amount())
                key = "RallyRisk" if Hub.is_rally(entry_tag) else "RiskPct"
                risk_stake = equity * bot["Parameters"][key] / (bot["StopLoss"] + 2*bot["Fee"])
                # A market-wide shock can trigger every pair on the same bar.
                # Reserve equal fractions before orders arrive, independent of pair order.
                if (bot.get("Strategy") in ("Rebound","Rally","Pulse") and bot["Parameters"].get("ShareRisk")
                        and (entry_tag or "").startswith("volume_rebound")):
                    risk_stake /= bot["Positions"]
                proposed_stake = min(proposed_stake, max_stake, risk_stake)
                if proposed_stake < (min_stake or 0):
                    return 0
            except Exception:
                return 0
        if bot.get("Portfolio"):
            try:
                family = (entry_tag or "").split("_")[0]
                members = next(s["Members"] for s in reversed(bot["Portfolio"])
                               if s["Start"] <= current_time.date().isoformat())
                if not any(f["Family"] == family for f in members):
                    return 0
                equity = min(bot["Balance"], self.wallets.get_total_stake_amount())
                used = sum(t.stake_amount for t in Trade.get_trades_proxy(is_open=True)
                           if (t.enter_tag or "").split("_")[0] == family)
                proposed_stake = min(proposed_stake, max_stake, equity/len(members)-used)
                if bot.get("RiskPct"):
                    loss = bot["StopLoss"] + 2*bot["Fee"]
                    proposed_stake = min(proposed_stake, equity * bot["RiskPct"] / loss)
                if proposed_stake <= 0 or proposed_stake < (min_stake or 0):
                    return 0
            except Exception:
                return 0
        if (entry_tag or "").endswith("_volatile"):
            pct = bot["Parameters"]["SizePct"] if bot["Strategy"] == "Regime" else bot["ReducedStakePercent"]
            reduced = proposed_stake * pct / 100
            return reduced if reduced >= (min_stake or 0) else 0
        return proposed_stake

    def custom_exit(self, pair, trade, current_time, current_rate, current_profit, **kwargs):
        if self.config["hub"]["Strategy"] in ("Recovery","Rebound","Rally","Pulse"):
            key = "RallyHours" if Hub.is_rally(getattr(trade,"enter_tag",None)) else "Hours"
            if current_time-trade.open_date_utc >= Timedelta(hours=self.config["hub"]["Parameters"][key]):
                return "time_exit"
            return None
        if self.config["hub"].get("Portfolio"):
            frame, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
            family = trade.enter_tag.split("_")[0]
            if not frame.empty and frame.iloc[-1]["exit_"+family]:
                return family+"_exit"
            return None
        if self.config["hub"]["Strategy"] != "Regime":
            return None
        frame, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        if frame.empty:
            return None
        # Keep the original exit rule even when the market changes regime.
        bar = frame.iloc[-1]
        if (trade.enter_tag or "").startswith("bullish"):
            if bar["close"] < bar["floor"] or bar["fast"] < bar["slow"]:
                return "breakout_exit"
        elif bar["close"] >= bar["mid"]:
            return "range_exit"
        return None

    def populate_entry_trend(self, dataframe, metadata):
        d = dataframe
        bot = self.config["hub"]
        t = bot["Threshold"]
        name = bot["Strategy"]
        if name in ("Rebound","Rally","Pulse"):
            signal = d.rebound_buy
        elif name == "Recovery":
            signal = d.recovery_buy
        elif name == "Rotation":
            signal = d.rotation_buy
        elif name == "Regime":
            signal = d.trend_entry | d.range_entry
        elif name == "Advanced":
            signal = d.advanced_buy
        elif name == "Momentum":
            signal = (d.rsi > t) & (d["hist"] > 0) & (d["hist"].shift() <= 0)
        elif name == "Trend":
            signal = (d.fast > d.slow) & (d.adx > t)
        elif name == "Reversion":
            signal = (d.close < d.low_band) & (d.rsi < t)
        elif name == "Pullback":
            signal = (d.fast > d.slow) & (d.rsi.shift() <= t) & (d.rsi > t)
        elif name == "Breakout":
            signal = (d.close > d.ceiling) & (d.volume >= d.volume_floor)
        elif name == "Volume":
            gain = bot.get("Parameters", {}).get("Gain", 0.5)
            signal = ((d.close > d.ema) & (d.close >= d.open * (1 + gain / 100))
                      & (d.volume >= d.volume_floor))
        else:
            raise ValueError("Unknown strategy")
        signal = signal & (d.volume > 0)
        if bot.get("MultiTimeframe"):
            signal = signal & d.confirmed_4h & d.confirmed_1h
            if bot.get("BtcFilter"):
                signal = signal & d.btc_allowed
        if bot.get("SignalReset"):
            # A confirmation that stays true cannot trigger another entry.
            signal = signal & ~signal.shift(1, fill_value=True)
        d.loc[signal, "enter_long"] = 1
        if bot.get("Portfolio"):
            d.loc[signal, "enter_tag"] = d.loc[signal, "owner"]
        elif name in ("Rebound","Rally","Pulse"):
            d.loc[signal, "enter_tag"] = d.loc[signal, "setup"]
        elif name in ("Regime", "Rotation"):
            d.loc[signal, "enter_tag"] = d.loc[signal, "regime"]
        else:
            d.loc[signal, "enter_tag"] = name
        if name == "Regime" or bot.get("MultiTimeframe"):
            d.loc[signal & d.volatile, "enter_tag"] += "_volatile"
        return d

    def populate_exit_trend(self, dataframe, metadata):
        d = dataframe
        bot = self.config["hub"]
        name = bot["Strategy"]
        if name in ("Regime","Recovery","Rebound","Rally","Pulse"):
            d["exit_long"] = 0  # custom_exit uses the position's entry tag.
            return d
        if name == "Rotation":
            signal = d.rotation_sell
        elif name == "Advanced":
            signal = d.advanced_sell
        elif name == "Momentum":
            signal = d["hist"] < 0
        elif name == "Trend":
            signal = d.fast < d.slow
        elif name == "Reversion":
            signal = d.close >= d.mid
        elif name == "Pullback":
            signal = (d.fast < d.slow) | (d.rsi >= bot.get("Parameters", {}).get("Upper", 65))
        elif name == "Breakout":
            signal = d.close < d["floor"]
        elif name == "Volume":
            signal = d.close < d.ema
        else:
            raise ValueError("Unknown strategy")
        d.loc[signal, ["exit_long", "exit_tag"]] = (1, name)
        return d

    def confirm_trade_entry(self, pair, order_type, amount, rate, time_in_force,
                            current_time, entry_tag, side, **kwargs):
        bot = self.config["hub"]
        if bot.get("KillPct"):
            try:
                recent = Trade.get_trades_proxy(is_open=False, close_date=current_time-Timedelta(days=9))
                if self.suspended(recent, entry_tag.split("_")[0], current_time,
                                  bot["Balance"] * bot["KillPct"]/100):
                    return False
            except Exception:
                return False
        loss_wait = self.config["hub"].get("LossCooldownCandles", 0)
        if loss_wait:
            try:
                cutoff = current_time - Timedelta(minutes=15 * loss_wait)
                recent = Trade.get_trades_proxy(pair=pair, is_open=False, close_date=cutoff)
                if recent and max(recent, key=lambda t: t.close_date_utc).close_profit_abs < 0:
                    return False
            except Exception:
                return False
        if self.config["runmode"].value == "backtest":
            return True
        try:
            cmd = json.loads(Path(self.config["control"]).read_text())
            now = datetime.now(timezone.utc)
            if (not self.config["dry_run"] or cmd["Id"] != self.config["run_id"]
                    or cmd["Desired"] != "Running" or datetime.fromisoformat(cmd["Until"]) <= now
                    or (cmd["End"] and datetime.fromisoformat(cmd["End"]) <= now)):
                return False
            df, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
            seconds = {"5m": 300, "15m": 900, "1h": 3600}[self.timeframe]
            if (now - df.iloc[-1]["date"]).total_seconds() > seconds * 2:
                return False
            today = now.replace(hour=0, minute=0, second=0, microsecond=0)
            pnl = sum(t.close_profit_abs or 0 for t in Trade.get_trades_proxy(
                is_open=False, close_date=today))
            return pnl > -self.config["hub"]["DailyLimit"] * self.config["dry_run_wallet"] / 100
        except Exception:
            return False


import json, os, time, subprocess, zipfile, uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
from configuration import config
from walk_forward import evaluate_draft, validate_data

root = Path("/control")


def record_result(job, row):
    tmp = job.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(Results=[row], Schedule=[])))
    tmp.replace(job.with_suffix(".board"))


while True:
    time.sleep(5)
    for job in sorted(root.glob("*.job")):
        output = job.with_suffix(".result")
        if output.exists():
            continue
        try:
            rid = str(uuid.UUID(job.stem))
            b = json.loads(job.read_text())
            settings = config(b, rid, "", ("unused", "unused"))
            del settings["api_server"]
            path = Path("/tmp/bt.json")
            path.write_text(json.dumps(settings))
            dest = Path("/freqtrade/user_data/backtest_results") / rid
            dest.mkdir(parents=True, exist_ok=True)
            days = b.get("BacktestDays", 30)
            version = b.get("OptimizerVersion", 1)
            if days not in (30, 90, 180, 365) and not (days==1358 and version in (5,6,7) and b.get("Optimize")):
                raise ValueError("Unsupported period")
            end = datetime.fromisoformat(b["EndUtc"]).date() if "EndUtc" in b else datetime.now(timezone.utc).date()
            start = end - timedelta(days=days)
            # Keep short history separate. Freqtrade appends to existing files by default.
            data = Path("/freqtrade/user_data/data") / ("short" if days == 30 else "annual")
            if b.get("MultiTimeframe"):
                data = data / "mtf"
            def run(command, *args):
                subprocess.run(["freqtrade",command,"--config",str(path),"--datadir",str(data),*args],
                               check=True, timeout=1800)
            if b.get("Optimize"):
                if days not in (90, 180, 365, 1358):
                    raise ValueError("Unsupported optimization period")
                from optimizer_v2 import UNIVERSE, PAIRS
                if version in (5,6,7):
                    # Keep a separate long cache. An existing short file would only be appended to.
                    data = Path("/freqtrade/user_data/data") / ("v5-long" if days==1358 else "v5")
                    run("download-data", "--days", "1370" if days==1358 else "380",
                        "-t", "15m", "--pairs", *PAIRS.split(","))
                else:
                    data = Path("/freqtrade/user_data/data") / ("v2" if version >= 2 else "walk-forward")
                    run("download-data", "--days", "490", "-t", "15m", "1h", "4h",
                        "--pairs", *(UNIVERSE if version >= 2 else PAIRS).split(","))
                script = {1:"/app/optimizer.py",2:"/app/optimizer_v2.py",3:"/app/optimizer_v3.py",
                          4:"/app/recovery_study.py",5:"/app/rebound_study.py",6:"/app/rally_study.py",
                          7:"/app/pulse_study.py"}[version]
                subprocess.run(["python", script, str(data), str(dest),
                                "--end", str(end), "--days", str(days)], check=True, timeout=7200)
                report = json.loads((dest/"report.json").read_text())
                report["Release"] = os.environ.get("HUB_RELEASE")
                board = job.with_suffix(".board")
                tmp = job.with_suffix(".tmp")
                tmp.write_text(json.dumps(report))
                tmp.replace(board)
                result = ("Study complete · See Strategy Optimizer for fixed profiles and stress tests."
                          if version >= 4 else "Optimization complete · See Strategy Optimizer for test results and training settings.")
                tmp.write_text(result)
                tmp.replace(output)
                continue
            if b.get("WalkForward"):
                if not b.get("MultiTimeframe") or not b.get("AtrStopMultiple"):
                    raise ValueError("Walk-forward requires an MTF ATR stop")
                data = Path("/freqtrade/user_data/data/walk-forward")
                pairs = b["Pairs"].split(",")
                if b.get("BtcFilter") and "BTC/USDT" not in pairs:
                    pairs.append("BTC/USDT")
                run("download-data","--days","490","-t","15m","1h","4h","--pairs",*pairs)
                validate_data(data, pairs, start - timedelta(days=90), end)
                result = evaluate_draft(b, days, end, data, dest)
                row = json.loads((dest/"selection.json").read_text())[-1]
                record_result(job, dict(row, Profile=b["Name"]+" · Walk-forward"))
                tmp = job.with_suffix(".tmp")
                tmp.write_text(result)
                tmp.replace(output)
                continue
            run("download-data","--days","40" if days == 30 else "375","-t",b["Frame"])
            if b.get("MultiTimeframe"):
                # Allow >150 four-hour candles before the first decision.
                pairs = b["Pairs"].split(",")
                if b.get("BtcFilter") and "BTC/USDT" not in pairs:
                    pairs.append("BTC/USDT")
                run("download-data","--days","65" if days == 30 else "400","-t","1h","4h","--pairs",*pairs)
                import pandas as pd
                for pair in pairs:
                    for frame in ("1h", "4h"):
                        source = data / (pair.replace("/", "_") + "-" + frame + ".feather")
                        dates = pd.read_feather(source, columns=["date"]).date
                        required = pd.date_range(start, end, freq=frame, tz="UTC", inclusive="left")
                        if not required.isin(dates).all() or (dates < required[0]).sum() < 150:
                            raise ValueError(f"Insufficient {frame} data for {pair}")
            protections = ["--enable-protections"] if b.get("CooldownCandles") else []
            run("backtesting",*protections,"--strategy-path","/app/strategies","--cache","none",
                "--timerange",f"{start:%Y%m%d}-{end:%Y%m%d}","--export-directory",str(dest))
            with zipfile.ZipFile(max(dest.glob("*.zip"))) as z:
                filename = next(n for n in z.namelist() if n.endswith(".json") and "_config" not in n and "_Hub" not in n)
                stats = json.loads(z.read(filename))["strategy"]["Hub"]
            if (bool(stats["enable_protections"]) != bool(b.get("CooldownCandles"))
                    or bool(stats["use_custom_stoploss"]) != bool(b.get("AtrStopMultiple"))):
                raise ValueError("Backtest did not apply the requested risk controls")
            if (stats["backtest_start"][:10] != str(start) or stats["backtest_end"][:10] != str(end)
                    or set(stats["pairlist"]) != set(b["Pairs"].split(","))):
                raise ValueError("Incomplete backtest coverage")
            result = (f"{start} to {end} UTC · {stats['total_trades']} trades · "
                      f"{stats['profit_total_abs']:.2f} USDT ({stats['profit_total']:.2%}) · "
                      f"Wins {stats['wins']}/{stats['total_trades']} · "
                      f"Drawdown {stats['max_drawdown_account']:.2%} · "
                      f"Market {stats['market_change']:.2%}")
            if b["Strategy"] == "Rotation":
                trades = stats["trades"]
                partials = sum(o.get("ft_order_tag") == "scale_out" for t in trades for o in t["orders"])
                trend = sum(t["enter_tag"].startswith("trend") for t in trades)
                result += (f" · Trend {trend} · Range {len(trades)-trend}"
                           f" · Partial exits {partials}")
            record_result(job, dict(Profile=b["Name"], Days=days, End=str(end),
                Trades=stats["total_trades"], Net_USDT=stats["profit_total_abs"],
                Return_pct=stats["profit_total"]*100, Drawdown_pct=stats["max_drawdown_account"]*100,
                PF=stats["profit_factor"] if stats["losses"] else None))
        except Exception as e:
            print("Backtest failed",e,flush=True)
            result = "Failed · check backtest service logs"
        tmp = job.with_suffix(".tmp")
        tmp.write_text(result)
        tmp.replace(output)


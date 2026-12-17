"""Walk-forward portfolio of separately screened strategy families."""
import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

from optimizer import windows, leaderboard
from optimizer_v2 import UNIVERSE, template, select, RANGES
from walk_forward import simulate, validate_data


def validated(results):
    return len(results) == 3 and sum(r["Trades"] >= 2 and r["Net_USDT"] > 0 for r in results) >= 2


def screen(args):
    def fold(start):
        directory = args.output / start.isoformat()
        directory.mkdir(parents=True, exist_ok=True)
        if args.trials:
            source = args.trials / start.isoformat()
        else:
            source = directory
            subprocess.run([sys.executable, str(Path(__file__).with_name("optimizer_v2.py")),
                            str(args.data), str(directory), "--end", str(start), "--train"],
                           check=True, timeout=3600)
        trials = json.loads((source/"trials.json").read_text())
        if len(trials) != 72:
            raise ValueError("Incomplete family search")
        families = [select([r for r in trials if r["Family"] == family]) for family in RANGES]
        return dict(Start=str(start), **select(trials), Families=families)

    def month(item):
        start, family, index = item
        last = date.fromisoformat(start) - timedelta(days=1+30*(2-index))
        job = argparse.Namespace(end=last, output=args.output/start, data=args.data)
        bot = template()
        bot["V2Steps"] = [dict(family, Start=str(last-timedelta(days=32)))]
        return simulate(job, family["Family"]+str(index), 30, "test", 4, bot)

    with ThreadPoolExecutor(args.workers) as pool:
        steps = list(pool.map(fold, windows(args.end,args.days)))
        candidates = [(s["Start"],f) for s in steps for f in s["Families"] if f["Enabled"]]
        results = iter(pool.map(month, [(start,f,i) for start,f in candidates for i in range(3)]))
        for _,f in candidates:
            f["Months"] = [next(results) for _ in range(3)]
            f["Qualified"] = validated(f["Months"])
    for step in steps:
        step["Enabled"] = any(f.get("Qualified") for f in step["Families"])
    (args.output/"schedule.json").write_text(json.dumps(steps, default=str))


PROFILES = ("V3", "V3-Fixed", "V3-NoKill", "V3-NoLock", "V3-Solo", "V3-NoScreen", "V3-RiskOnly")


def portfolio(steps, profile="V3"):
    bot = template()
    schedule = []
    for step in steps:
        field = "Enabled" if profile in ("V3-NoScreen","V3-RiskOnly") else "Qualified"
        members = sorted((f for f in step["Families"] if f.get(field)),
                         key=lambda f:(f["Score"],-f["Drawdown"],f["Trades"]), reverse=True)
        if profile in ("V3-Solo","V3-RiskOnly"):
            members = members[:1]
        schedule.append(dict(Start=step["Start"], Members=members))
    bot.update(Portfolio=schedule, RiskPct=0 if profile=="V3-Fixed" else 0.5,
               KillPct=0 if profile in ("V3-NoKill","V3-RiskOnly") else 1,
               ProfitLock=profile not in ("V3-NoLock","V3-RiskOnly"))
    return bot


def evaluate(args):
    steps = json.loads((args.output/"schedule.json").read_text())
    if [s["Start"] for s in steps] != [str(d) for d in windows(args.end,args.days)]:
        raise ValueError("Mismatched training windows")

    def run(item):
        profile, days = item
        active = [s for s in steps if s["Start"] >= str(args.end-timedelta(days=days))]
        return simulate(args,profile,days,"test",4,portfolio(active,profile))

    with ThreadPoolExecutor(args.workers) as pool:
        rows = list(pool.map(run, [(p,d) for p in PROFILES for d in (90,180,365) if d<=args.days]))
    (args.output/"summary.json").write_text(json.dumps(rows,default=str))
    report = leaderboard(args.output)
    report["Version"] = 3
    (args.output/"report.json").write_text(json.dumps(report))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--end", required=True, type=date.fromisoformat)
    parser.add_argument("--days", type=int, choices=(90,180,365), default=365)
    parser.add_argument("--workers", type=int, choices=range(1,5), default=1)
    parser.add_argument("--trials", type=Path)
    parser.add_argument("--screen-only", action="store_true")
    parser.add_argument("--evaluate-only", action="store_true")
    args = parser.parse_args()
    validate_data(args.data, UNIVERSE.split(","), args.end-timedelta(days=args.days+91), args.end)
    if not args.evaluate_only:
        screen(args)
    if not args.screen_only:
        evaluate(args)

"""Compare fixed Rotation profiles and two Standard controls on the same data."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

from walk_forward import PAIRS, simulate, preset, validate_data


def rotation(profile):
    bot = preset("Trend")
    threshold, adx, sell, top, target, partial = {
        "Fast": (5, 20, 4, 3, 3, 0.6),
        "Slow": (8, 30, 6, 1, 5, 1.5)
    }.get(profile, (7, 25, 5, 2, 4, 1))
    params = dict(AdxLimit=adx, SellScore=sell, Setup=4, Momentum=2, Macd=2,
                  Liquidity=2, TopPairs=top, TargetAtr=target, PartialAt=partial, PartialPct=50)
    if profile == "Unranked":
        params["TopPairs"] = 0
    if profile == "Fixed":
        params.update(TargetAtr=0, PartialPct=0)
    bot.update(Strategy="Rotation", Threshold=threshold, Parameters=params)
    return bot


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--end", required=True, type=date.fromisoformat)
    args = parser.parse_args()
    validate_data(args.data, PAIRS.split(","), args.end-timedelta(days=365), args.end)
    with ThreadPoolExecutor(3) as pool:
        jobs = [pool.submit(simulate, args, p, n, "test", 4, rotation(p))
                for p in ("Standard", "Fast", "Slow", "Unranked", "Fixed") for n in (90,180,365)]
        rows = [j.result() for j in jobs]
    with (args.output / "results.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()

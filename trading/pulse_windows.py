"""Independent 90-day starts, ending at the same UTC boundary as the study."""
from argparse import ArgumentParser, Namespace
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
import json

from pulse_study import pulse
from rebound_study import run


def windows(end, count):
    return [end - timedelta(days=90*i) for i in reversed(range(count))]


def compare(args):
    def evaluate(end):
        dest = args.output / end.isoformat()
        dest.mkdir(parents=True, exist_ok=False)
        run(Namespace(data=args.data, output=dest, days=90, single=True, end=end, workers=1),
            ("V7", "V7-Open", "V6-Slow", "Recovery-Three"), pulse, 7)
        return json.loads((dest/"report.json").read_text())["Results"]
    with ThreadPoolExecutor(args.workers) as pool:
        rows = [r for group in pool.map(evaluate, windows(args.end,args.count)) for r in group]
    (args.output/"windows.json").write_text(json.dumps(rows))


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("data",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--end",type=date.fromisoformat,required=True)
    parser.add_argument("--count",type=int,choices=range(1,16),default=15)
    parser.add_argument("--workers",type=int,choices=range(1,5),default=1)
    compare(parser.parse_args())

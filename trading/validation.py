"""Isolated prospective validation. Only the paper runner reads these commands."""
import json
import uuid
from datetime import datetime, timedelta, timezone

from optimizer import metrics
from optimizer_v2 import accepted, template


def write(path, obj):
    tmp = path.with_suffix(".writing")
    tmp.write_text(json.dumps(obj, allow_nan=False))
    tmp.replace(path)


def eligible(board, now):
    if board.get("Version") not in (2,3):
        return False
    step = board["Schedule"][-1]
    age = (now.date()-datetime.fromisoformat(board["Results"][0]["End"]).date()).days
    if board["Version"] == 3:
        return 0 <= age <= 2 and any(f.get("Qualified") and accepted(f) for f in step["Families"])
    return 0 <= age <= 2 and step["Enabled"] and accepted(step)


def next_command(control, now):
    root = control.parent
    paused = (root/"validation.pause").exists()
    if control.exists():
        cmd = json.loads(control.read_text())
        if cmd.get("Finished"):
            cmd = None
    else:
        cmd = None
    if not cmd:
        if paused:
            return None
        for path in sorted(root.glob("*.board"), key=lambda p:p.stat().st_mtime, reverse=True):
            if path.with_suffix(".paper").exists():
                continue
            board = json.loads(path.read_text())
            if not eligible(board, now):
                continue
            step = board["Schedule"][-1]
            key = uuid.uuid5(uuid.NAMESPACE_URL, json.dumps(step, sort_keys=True)).hex
            if (root/(key+".validated")).exists():
                continue
            if board["Version"] == 3:
                from optimizer_v3 import portfolio
                bot = portfolio([step])
            else:
                bot = template()
                bot["V2Steps"] = [step]
            cmd = dict(Id=str(uuid.uuid4()), Config=json.dumps(bot), Source=path.stem,
                       Key=key, Started=now.isoformat(), End=(now+timedelta(days=30)).isoformat())
            break
    if not cmd:
        return None
    expired = now >= datetime.fromisoformat(cmd["End"])
    cmd.update(Desired="Paused" if paused or expired else "Running",
               Until=(now+timedelta(seconds=45)).isoformat())
    write(control, cmd)
    return cmd


def record(control, cmd, report):
    now = datetime.fromisoformat(report["At"])
    rows = report["Trades"]
    closed = sorted((t for t in rows if not t["Open"]), key=lambda t:t["Closed"])
    stats = metrics([t["Profit"] for t in closed], 1000)
    remaining = len(rows)-len(closed)
    expired = now >= datetime.fromisoformat(cmd["End"])
    done = expired and not remaining
    status = report["Status"]
    if expired:
        status = "Awaiting exits" if remaining else ("Passed" if accepted(stats) else "Not qualified")
    summary = dict(**stats, Status=status, Open=remaining, Started=cmd["Started"],
                   End=cmd["End"], At=report["At"], Net=sum(t["Profit"] for t in rows))
    write(control.parent/(cmd["Source"]+".paper"), summary)
    if done:
        write(control.parent/(cmd["Key"]+".validated"), summary)
        write(control, dict(cmd, Finished=True))
    return done

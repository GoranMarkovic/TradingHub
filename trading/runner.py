import json, os, secrets, subprocess, time, signal, uuid
from pathlib import Path
from datetime import datetime, timezone
import requests
from configuration import config

slot = int(os.environ["SLOT"])
if slot == 4:
    import validation
control = Path(f"/control/{slot}-command.json")
out = Path(f"/control/{slot}-report.json")
auth = ("runner", secrets.token_hex(24))
proc = current = None

def api(path, method="GET"):
    r = requests.request(method, "http://127.0.0.1:8080/api/v1/" + path,
                         auth=auth, timeout=5)
    r.raise_for_status()
    return r.json()

def stop(*args):
    if proc and proc.poll() is None:
        proc.terminate()
        proc.wait()
    if args:
        raise SystemExit()

def filled_fees(t):
    orders = [o for o in t.get("orders", []) if o.get("order_filled_timestamp")]
    if len(orders) > (1 if t["is_open"] else 2) and all(
            o.get("safe_price") and o.get("amount") for o in orders):
        return sum((o.get("filled") or o["amount"]) * o["safe_price"] *
                   (t.get("fee_open" if o["ft_is_entry"] else "fee_close") or 0) for o in orders)
    return (t.get("fee_open_cost") or 0) + (t.get("fee_close_cost") or 0)

def trades():
    rows = {t["trade_id"]: t for t in api("status")}
    offset = 0
    while True:
        batch = api(f"trades?limit=500&offset={offset}")["trades"]
        for t in batch:
            if not t["is_open"]:
                rows[t["trade_id"]] = t
        if len(batch) < 500:
            break
        offset += len(batch)
    return [dict(Id=i, Pair=t["pair"],
                 Profit=(t.get("profit_abs") or 0) + ((t.get("realized_profit") or 0) if t["is_open"] else 0),
                 Fees=filled_fees(t),
                 Open=t["is_open"], Reason=t.get("exit_reason") or t.get("enter_tag") or "",
                 Closed=datetime.fromtimestamp(t["close_timestamp"]/1000, timezone.utc).isoformat()
                 if t.get("close_timestamp") else None) for i,t in rows.items()]

signal.signal(signal.SIGTERM, stop)
while True:
    time.sleep(5)
    try:
        if slot == 4:
            cmd = validation.next_command(control, datetime.now(timezone.utc))
            if not cmd:
                continue
        elif control.exists():
            cmd = json.loads(control.read_text())
            if os.environ.get("HUB_MODE") == "production":
                from approval import verify
                verify(cmd, os.environ["APPROVAL_PUBLIC_KEY"], os.environ["HUB_RELEASE"])
        else:
            continue
        rid = str(uuid.UUID(cmd["Id"]))
        if rid != current or not proc or proc.poll() is not None:
            stop()
            current = rid
            Path("/tmp/run.json").write_text(json.dumps(config(json.loads(cmd["Config"]), rid, control, auth)))
            proc = subprocess.Popen(["freqtrade","trade","--config","/tmp/run.json",
                                     "--strategy-path","/app/strategies"])
            time.sleep(10)
            continue
        info = api("show_config")
        if not info["dry_run"]:
            stop()
            raise RuntimeError("Dry run required")
        state = info["state"].lower()
        desired = cmd["Desired"].lower()
        if datetime.fromisoformat(cmd["Until"]) < datetime.now(timezone.utc) and desired=="running":
            desired="paused"
        if state != desired:
            api("start" if desired=="running" or (state=="stopped" and desired=="paused")
                else "pause" if desired=="paused" else "stop", "POST")
            continue
        data = dict(Id=rid, Status=state.title(), At=datetime.now(timezone.utc).isoformat(),
                    Trades=trades() if state!="stopped" else [])
        tmp = out.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, allow_nan=False))
        tmp.replace(out)
        if slot == 4 and validation.record(control, cmd, data):
            stop()
    except Exception as e:
        print("Engine waiting:",type(e).__name__,str(e)[:160],flush=True)


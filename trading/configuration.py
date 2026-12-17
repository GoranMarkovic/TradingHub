import secrets

def config(b, rid, control, auth):
    # Freqtrade takes the smaller of static and per-trade ROI. Use the larger
    # target as the ceiling and let the entry tag choose the actual threshold.
    target = max(b["Target"], b["Parameters"]["RallyTarget"]) if b["Strategy"] in ("Rally","Pulse") else b["Target"]
    return dict(strategy="Hub", hub=b, run_id=rid, control=str(control),
                dry_run=True, dry_run_wallet=b["Balance"], trading_mode="spot",
                stake_currency="USDT", stake_amount=b["Stake"], fee=b["Fee"]/100,
                timeframe=b["Frame"], max_open_trades=b["Positions"],
                stoploss=-b["StopLoss"]/100, trailing_stop=b["Trailing"],
                use_custom_stoploss=bool(b.get("AtrStopMultiple")),
                position_adjustment_enable=(b["Strategy"] == "Rotation" and
                                            b["Parameters"]["PartialPct"] > 0),
                minimal_roi={"0": target/100}, initial_state="stopped",
                db_url=f"sqlite:////freqtrade/user_data/{rid}.sqlite",
                exchange=dict(name="binance", key="", secret="", pair_whitelist=b["Pairs"].split(","),
                              pair_blacklist=[], ccxt_config={"enableRateLimit": True}),
                pairlists=[dict(method="StaticPairList")],
                entry_pricing=dict(price_side="same", use_order_book=True, order_book_top=1),
                exit_pricing=dict(price_side="same", use_order_book=True, order_book_top=1),
                api_server=dict(enabled=True, listen_ip_address="127.0.0.1", listen_port=8080,
                                username=auth[0], password=auth[1], jwt_secret_key=secrets.token_hex(32),
                                ws_token=secrets.token_hex(32)))



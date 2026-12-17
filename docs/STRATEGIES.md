# Strategy templates

## Pulse v7

Choose **Strategy Optimizer → Run Pulse v7**. The 1,358-day study includes separate 365, 180 and 90-day starts ending at the same UTC boundary. Use **Draft Standard**, **Draft Fast**, **Draft Slow** or **Draft Open** to copy the tested market, risk and signal settings. Drafts do not start bots. Only v2 and v3 are eligible for automatic validation. Existing paper runners need the updated image before starting a Pulse profile. Preserve the data volumes.

Pulse starts from Rally Slow with the same BTC, ETH and SOL spot pairs, 1,000 USDT balance, 0.1% fee per side, three slots, 8% stop and 0.5% risk budget per entry before slippage. Volume entries divide this budget by the slot count. Changes are confined to the following rules.

- **Rising BTC.** The traded pair must keep up with BTC over seven days. BTC must gain more than 3% and close above its 24h average, which must exceed its 72h average. Before RSI(14) moves back to 50 from below, at least one of the four preceding 15m bars must have RSI at or below 45. The current candle is excluded. The editor also allows BTC as the RSI source.
- **Volume confirmation.** After the existing high-volume signal, the immediately following candle must close strictly above the signal high. Require valid liquidity and weekly BTC data at both points, and keep BTC outside the rally regime. If confirmation fails the signal expires. The separate oversold rule still operates.
- **Exits.** Standard holds rally trades for up to 120 hours. Fast uses 72 hours and Slow uses 168. The rally target remains 12%. Other entries retain an 8% target and 24-hour limit. Open removes the extra RSI dip by setting the ceiling to 50. Direct removes only the extra volume confirmation. Separate controls rerun Standard and Open with double fees and with a further one-candle delay.

### Comparing short periods

The dashboard counts full 90-day and 180-day blocks backwards from the end of the selected simulation. It sums net profit by close timestamp in each (start, end] block. Open positions and balances carry forward. An incomplete leading block is excluded. The separate CLI below starts each 90-day period with fresh capital and no positions. Final liquidation and cooldown resets can change results.

Run in the runner environment with BTC, ETH and SOL 15m Feather data, at least 700 warm-up candles, and fresh output paths.

```sh
python /app/pulse_study.py /data /study --end 2026-12-15 --days 1358 --workers 4
python /app/pulse_windows.py /data /windows --end 2026-12-15 --count 15 --workers 4
python /app/pulse_study.py /earlier-data /check --end 2022-07-01 --days 180 --workers 2
```

### Historical evaluation

The recent windows informed the design and overlap. Standard earned +1.73%, +4.40%, +5.03% and +13.53% over 90, 180, 365 and 1,358 days respectively, ending 2026-12-15 00:00 UTC. Rally Slow earned −0.07%, +2.72%, +2.17% and +15.57%. In 15 separate 90-day starts, both finished positive nine times. Standard's median return improved to +0.52% from +0.22%, but its mean declined to +0.83% from +0.89%. Open's mean was +1.10%, with eight positive periods. In a separate test ending 2022-07-01, excluded from the initial Pulse screen, Standard lost 3.53% over 180 days and Rally Slow lost 4.47%. Historical results do not establish future profitability. The engine does not separately model slippage or apply the paper runner's daily entry guard.

## Rally v6

In **Strategy Optimizer**, choose 90, 180, 365 or 1,358 days and **Run Rally v6**. Shorter periods are included. All drafts use paper trading. No v6 result can start automatic validation. Rebuild the web and runner images for new installations. Existing bot containers keep their original code until recreated with the new image and their existing volumes.

The default study keeps Rebound Shared for BTC down and flat regimes. A rally requires BTC's trailing seven-day return to exceed both the weekly band and the minimum rally gain (3% by default). The traded pair must at least match BTC's trailing return. Missing or stale BTC candles, incomplete weeks or insufficient turnover prevent entry. The signal is calculated at the close of a 15m candle and is eligible for entry on the next bar.

| Draft | Confirmation | Rally time limit | Rally target |
| --- | --- | ---: | ---: |
| Fast | Traded pair closes above the highest high of the previous 672 bars | 48 h | 8% |
| Standard | BTC RSI crosses back to 50 | 168 h | 12% |
| Slow | Traded pair RSI crosses back to 50 | 168 h | 12% |
| Strong | Standard with a 6% BTC minimum | 168 h | 12% |
| Strong Pair | Slow with a 6% BTC minimum | 168 h | 12% |
| Reduced | Standard with 0.2% rally risk | 168 h | 12% |
| Standard base | Standard with full volume-entry sizing from Rebound Standard | 168 h | 12% |

Both RSI confirmations require BTC to close above its 96-bar simple moving average and that average to exceed the 288-bar average. RSI(14) must move from below 50 to 50 or higher. The two 6% variants skip entries between +3% and +6%. An early entry can occupy a slot or trigger a cooldown during the next rally, so increasing the threshold changes the whole trade sequence.

The initial wallet is 1,000 USDT with at most three open spot positions. The 8% stop, 250 USDT stake ceiling and pair cooldowns also apply to rallies. Each rally entry normally budgets 0.5% of equity including both fees, with a separate risk knob. Simultaneous positions may lose more than that in aggregate. Rebound entries retain a 24-hour timeout and 8% target. The original entry tag determines the exit rules even after a regime change. In the strategy editor the wallet target applies to rebound trades and the rally target applies to upside trades.

**Attribution.** The regime table groups all trades by the last completed BTC candle before the fill. The rally table groups rally signals into (3%, 6%], (6%, 10%] and above 10%. The pair table shows the same signals by asset, including delayed entries whose regime changed. Each trade's whole net result is assigned to its entry. These numbers describe signals opened during rallies and are different from the incremental return over v5. Double-fee and 15m-delay controls are separate tests. Fees can affect position sizing and fill outcomes. Historical simulations do not model the runner's daily entry guard or additional slippage.

To reproduce the full study and the separate earlier check, use fresh folders and the same BTC, ETH and SOL 15m history as v5.

```sh
python /app/rally_study.py /data /out --end 2026-12-15 --days 1358 --workers 4
python /app/rally_study.py /data /earlier --end 2023-03-23 --days 240
```

The 1,358-day study ended at 2026-12-15 00:00 UTC and includes development data. Slow returned +15.57% with 4.06% maximum drawdown versus +3.78% and 1.01% for Rebound Shared. Of its 155.70 USDT net profit, 126.71 came from rally entries and 44.77 came from entries above +6%. It lost 0.07% over the final 90 days and 1.31% in the earlier 240-day check. The shorter horizons overlap. Signal families were screened on historical data and the strict thresholds were explored after initial comparisons. These results require prospective paper validation.

## Rebound v5

Choose **Run Rebound v5** in Strategy Optimizer. Each horizon includes the shorter periods at the same UTC end date. The 1,358-day run also tracks one continuous account for the entire interval. Only the v5 study supports this extended period. The runner downloads a separate 15m cache. Existing profiles and their automatic validation rules remain unchanged. Rebuild the runner and web images before using the drafts in a new installation.

The fixed study trades BTC, ETH and SOL against USDT. A pair requires 96 consecutive active 15m intervals and at least 5M USDT estimated turnover. BTC/USDT must be present. Match the exact timestamp of the closed BTC candle to the signal candle and require 672 active intervals before using the seven-day return. The strategy requests 700 warm-up candles. Missing or stale confirmations block entries.

| BTC move | Eligible entry |
| --- | --- |
| Below −3% | Either the Recovery Three oversold signal or the volume signal |
| −3% to +3% inclusive | Volume signal only |
| Above +3% | No entries |

For the volume signal, the current low must be at least 5% below the preceding 24h high, the candle must close at least 2% above its low, and volume must be at least 6× the previous 96 candles' median. The high and median exclude the current bar. If both signals trigger together, the volume rule determines sizing. Require a fresh signal and keep Recovery's pair cooldowns. A historical order can enter from the following candle.

All drafts start with 1,000 USDT and 0.1% fees per side, an 8% stop, an 8% ROI target and a 0.5% entry risk budget including fees. Fast, Standard and Slow time out after 12, 24 and 48 hours. One restricts Standard to one open position. Shared uses Standard's signals and divides each volume entry's budget by the configured position limit. At three slots that caps an initial volume stake at about 20.33 USDT, compared with 60.98 USDT for an oversold entry. Mixed signals may still risk more than 0.5% of equity in aggregate. Minimum order sizes can suppress entries. Slippage and gaps can increase losses.

The study includes Recovery Three and Core, Standard without the regime filter and separate double-fee and one-candle-delay controls for Standard and Shared. The delay shifts the original signal, without rechecking the weekly threshold. Regime attribution uses the last closed BTC candle before actual entry. It can therefore differ from the original signal regime. Totals include fees and group the entire trade by entry regime. A missing bucket records unavailable BTC history for older controls. The regime table uses fixed ±3% bands. Ordinary custom drafts may use different thresholds.

Run with a fresh output path and complete 15m data in the runner environment.

```sh
python /app/rebound_study.py /data /out --end 2026-12-15 --days 1358 --workers 4
python /app/rebound_study.py /data /earlier --end 2023-03-23 --days 240
```

### Evaluation limits

Development used 2023–2025 data and earlier Recovery results. Shared was introduced after observing simultaneous losses in the recent window. Treat these as exploratory backtests. A separate 240-day check precedes the March 2023 data gap. Short horizons overlap with the long run. The additional non-overlapping 90-day analysis uses closed P&L in the continuous account, so it can differ from fresh starts. Paper-only daily entry limits and real fill uncertainty are outside the historical simulation.

| Profile | 90 days | 180 days | 365 days | 1,358 days | Maximum drawdown over 1,358 days |
| --- | ---: | ---: | ---: | ---: | ---: |
| Recovery Three | +1.30% | +1.18% | +2.19% | +1.68% | 2.97% |
| Core | −0.44% | −0.44% | +0.23% | +0.79% | 1.37% |
| Rebound Standard | −0.68% | −0.26% | +0.66% | +7.34% | 2.23% |
| Rebound Shared | +0.07% | +0.21% | +0.79% | +3.78% | 1.01% |

These are cumulative net returns through 2026-12-15 00:00 UTC. Doubling fees reduced Shared to −0.19% over 90 days and +2.58% over 1,358 days. The gated strategies had no entries in the rising BTC regime. No v5 result triggers automatic promotion.

## Recovery v4 · fixed rebound profiles

In **Strategy Optimizer**, select a horizon and **Run Recovery study**. A 365-day run includes 90 and 180 days ending at the same UTC boundary. These windows overlap. The leaderboard compares other reports only at matching horizons and end dates. Use **Draft Three** to open the three-pair settings in Strategy Lab. Drafts do not start bots. Paper validation for v2 and v3 ignores these reports.

A buy requires a 24-hour decline of at least 6%, RSI(14) at or below 20 on at least one of the four preceding candles and a green 15m candle closing above both preceding highs. A rolling day must have 96 consecutive active intervals and at least 5 million USDT estimated turnover (close times volume). A fresh signal is required. Freqtrade can enter on the following candle. Exit at the 4% ROI target, 5% stop or a 12-hour timeout. Wait 48 candles after a close and 96 after a loss on the same pair.

| Draft | Change from Standard |
| --- | --- |
| Standard | BTC, ETH, SOL, XRP, BNB and ADA against USDT, up to three positions |
| Fast | Clear one high |
| Slow | Require an 8% decline |
| One | Only one open position |
| Three | BTC, ETH and SOL only |
| Core | Slow on BTC, ETH and SOL with one position |

The initial paper balance is 1,000 USDT. Each stake is capped at 250 USDT and at 0.5% of the smaller of current and starting equity divided by the stop fraction plus both fees. At 0.1% per side this allows about 96.15 USDT initially. Orders below the exchange minimum are skipped. The limit is an estimate. Slippage, gaps and simultaneous losses can increase portfolio risk. MTF and ATR remain optional for manual drafts. Changing a signal preset in the editor retains wallet, position, pair and risk controls outside the signal panel.

Standard and Core have separate controls for 0.2% fees per side and a one-candle entry delay. Fees also affect position size and exits. There is no independent slippage model. The runner's daily entry guard applies in paper trading only. The backtest checks data continuity, execution coverage, cooldowns and order cash flows. A missing interval aborts the study. To reproduce a continuous run in the runner environment, supply all six 15m spot Feather files with two warm-up days and the end boundary. Use a fresh output directory.

```sh
python /app/recovery_study.py /data /out --start 2023-03-28 --end 2026-12-15 --workers 2
```

### Historical evaluation

The year ending 2026-12-15 informed development. Standard returned +2.16% during that year but +1.00% and −4.19% in the separate years ending 2024-06-01 and 2025-06-01. The continuous 1,358-day simulation returned −0.36% for Standard, +1.44% for Slow and +1.68% for Three. A separate double-fee check reduced Three to +0.11%. Core was designed after reviewing earlier screens. All reported choices are exploratory and need forward paper evidence. Compare trade counts and capital exposure alongside returns. A high win rate alone can hide a few large losses.

For local updates rebuild the runner as well as the web service. Existing runner containers keep the code from their original image until recreated. Preserve their data volumes and archived runs.

## Optimizer v3 · portfolio controls

Select **Run optimizer v3** under Strategy Optimizer. V3 repeats the v2 family search on the same six pairs, with the same fees, rolling periods and one-day training gap. Each family winner must pass the v2 gate. The following controls are fixed before evaluation.

- **Monthly validation.** Rerun each passing candidate on the three consecutive 30-day slices of its 90-day training period. Each slice starts with a fresh balance. Require positive net P&L and at least two trades in two or more slices. This is a consistency check within training. Only the following evaluation period measures performance on later data.
- **Portfolio.** Divide the exposure limit equally among eligible families. A family may hold several positions within its share of equity. At most three positions can be open across the account. If multiple families signal the same pair, the highest training score gets priority. Its entry tag determines the exit rule. Removing a family signals an exit. A window with no eligible family holds cash. No rebalancing of existing positions occurs when limits change.
- **Position sizing.** Cap the equity basis at the starting wallet. Divide 0.5% of this basis by the initial stop distance plus two fees. At 1,000 USDT with a 5% stop and 0.1% per side this gives about 96.15 USDT. Apply the exchange minimum, 250 USDT ceiling, remaining family allocation and existing high-volatility reduction. Gaps and slippage can exceed the risk estimate.
- **Loss pause.** On each closed trade, a trailing seven-day net loss of at least 1% of initial balance in that family blocks its entries for 48 hours. Every qualifying close renews the pause. Open trades retain their exits. The runner reconstructs the pause from closed trades after a restart.
- **Profit protection.** Once a completed 15m candle shows at least 1% net profit, raise the proposed stop to at least halfway between fee-adjusted break-even and that close. The tighter of this level and the existing ATR stop applies when below the current rate. Stops cannot guarantee fills at the proposed price.

The report compares full v3 with fixed nominal sizing, no loss pause, no extra profit protection, the highest-ranked single passing family, no monthly screen, and a single v2 selection with risk sizing alone. Each variant retains the other applicable controls. The fixed variant retains the volatility adjustment and family limits. Differences are not additive.

Run `python /app/optimizer_v3.py /data /out --end 2026-12-15 --days 365` in the runner image. Use the v2 inputs and a fresh output directory. To reproduce the original study, `--trials /prior` reads the saved 72 v2 trials for each matching start date from that directory. Use only trials with identical data and configuration. The control volume stores dashboard summaries. A qualifying portfolio may use the existing isolated validation service when it is free. An active validation keeps its wallet. A new report never replaces an ongoing trial.

## Strategy Optimizer v2

Select Strategy Optimizer, a horizon and Run optimizer v2. The original v1 search remains available. V2 uses the same account, MTF, BTC confirmation, ATR risk controls, partial sales and rolling calendar as v1. Each 90-day training window has a one-day gap before evaluation. The 365-day run changes parameters after 95, 185 and 275 days without resetting the account. Shorter tests start with a fresh wallet.

The search compares three families with independent Optuna Tree-structured Parzen Estimator studies. Each has 24 trials including eight startup trials, seed 42. The search budget is a sample of the possible combinations. Repeat evaluations are possible. The four yearly windows share no future training observations. The shorter evaluation periods overlap the yearly test.

| Family | Entry variable | Exit variable |
| --- | --- | --- |
| Rotation | Weighted buy score 4–9 | Weighted sell score 4–9 or bearish regime |
| Trend | ADX 18–36, EMA20 above EMA50 and close above EMA20 | RSI 60–85 or EMA reversal |
| Pullback | RSI crosses above 32–52 with EMA20 above EMA50 | RSI 55–80 or EMA reversal |

All three share the Rotation Standard exit management. Search also varies the ADX floor from 10 to 24 by 2, top pairs from 1 to 5 and fee multiple from 1 to 4 by 0.25. The dynamic universe ranks BTC, ETH, SOL, XRP, BNB and ADA against USDT at each completed 15m bar using the Rotation ranking. A pair needs 96 consecutive active bars and at least 5 million USDT in approximate turnover (close times volume). Missing peers are excluded. Historical batch runs require complete input files. The fixed six-symbol pool does not reconstruct all historical listings or delistings. The three-pair control replays the same selections on BTC, ETH and SOL, without retraining.

The gate requires at least ten trades, positive net return, realized drawdown at most 5% and profit factor at least 1.15. Positive profit with no losses passes the profit factor test. Select the highest v1 score among qualifying trials. If none qualify, signal exit and block entries. The unrestricted control uses the highest scoring rejected trial during those windows. The selected thresholds are fixed before looking at the following evaluation period.

The validation service runs one separate dry-run wallet with a persistent database. Only the final training selection of a report ending within the past two UTC days can start. The historical evaluation return does not decide admission. No new entries are allowed after 30 calendar days. Existing positions continue to be managed. After the last exit the same performance gate assigns Passed or Not qualified. No promotion or live trading occurs. Pause all also pauses validation entries. Resume them in Strategy Optimizer. Pausing does not extend the calendar window. A repeated selection from the same report window does not restart a completed trial.

Run `python /app/optimizer_v2.py /data /out --end 2026-12-15 --days 365` in the runner image with at least 481 days of complete 15m, 1h and 4h spot candles for all six pairs. A fresh output directory keeps independent runs separate. The default worker count is one. Use up to four workers on a suitable host. The report.json file contains the training selections and independent evaluation metrics. Use the local smoke flag `--optimizer-v2` after a yearly run containing a cash window.

## Strategy Optimizer

Open Strategy Optimizer, choose 90, 180 or 365 days and run the search. This queues a paper-only Rotation Standard benchmark with the adaptive MTF preset, BTC/ETH/SOL against USDT, a 1,000 USDT wallet, three 250 USDT positions and 0.1% fees per side. It ignores editor drafts. Shorter evaluation horizons are included. Copy settings opens a static draft for a specific step. No active bot is retuned.

The Optuna GridSampler evaluates all 100 combinations per step using Freqtrade backtesting with protections. Buy thresholds are 5 and 7, sell thresholds are 4 through 8, top pairs are 1 or 2, and fee multiples are 1 through 3 in half steps. Shared indicators are computed once per training window. Entry requires the smaller of two ATR divided by close and the take-profit cap to cover the fee multiple times 2f/(1-f), where f is the per-side fee fraction. This measures volatility, not predicted profit. Set the multiple to zero to disable the gate while retaining fees.

Training score = net return in percentage points − 0.5 × realized drawdown in percentage points + min(profit factor, 3) − 1 − max(0, 10 − trades). Profit factor divides gross winning P&L by absolute losing P&L after costs. With no losses the score uses 3 for positive gains or 0 for no trades. Ties prefer lower drawdown then more trades. Even a losing winner proceeds to testing. The dashboard ranks evaluation returns separately from training scores.

Each training slice lasts 90 days and ends one day before its test starts. For a year the test segments run for 95, 90, 90 and 90 days. Later steps may train on earlier observations. The final 90 days never enter the search. Signals use the schedule by candle open. Each horizon starts fresh and continues through its parameter changes without resetting positions or equity. The control replays the same selections without the fee gate. Horizons overlap and should not be summed. Previously studied dates are not a prospective holdout.

Reproduce with `python /app/optimizer.py /data /out --end 2026-12-15 --days 365` in the pinned runner, using a fresh output directory and the walk-forward files with at least 481 days of history. Each step saves trials.json. Final reports and Freqtrade archives are under the job directory. Dashboard summaries use .board files on the control volume. Ordinary new tests on the same end date and horizon are also listed. Check wallet and pair settings in Backtesting when comparing different drafts. Run the local smoke test with --optimizer after a full run.

## Rotation

Select **Rotation · weighted signals** on 15m. **Apply MTF + adaptive risk** adds hourly RSI 45, BTC confirmation, delayed 4× ATR stop, cooldown and fresh signal settings. Existing bots retain their templates.

Price setup is mandatory for entry. Price, RSI, MACD and volume add 4, 2, 2 and 2 points respectively by default. Sell takes precedence. ADX(14) selects the regime each bar, including during open trades.

| Regime | Buy components | Sell components |
| --- | --- | --- |
| Strong ADX, EMA20 above EMA50 | Cross above EMA20, RSI 50–70, positive histogram, high volume | Close below EMA20, RSI below 45, negative histogram, high volume on red candle |
| ADX below threshold | Cross above lower Bollinger band (20, 2), previous RSI below 40, rising histogram, high volume | Close at or above middle band, RSI above 60, negative histogram, high volume on red candle |
| Strong ADX, EMA20 at or below EMA50 | Block | Exit regardless of score |

Volume is compared with the previous 20-bar mean. Among configured pairs, rank 24h return plus SMA20/SMA50 minus one. Double that rank and add the rank of 24h USDT turnover. Highest scores qualify, with alphabetical tie breaking. Missing peer bars block ranked entries. Zero disables ranking. Losing rank never forces a sale.

The target is ATR(14) divided by close times the multiplier, increased by 50% in bullish trends and capped by take profit. The floor is 0.25 percentage points above partial activation, or 0.25% without partial sales. Zero multiplier restores the fixed target. One partial sale is allowed if both pieces meet the exchange minimum. Set the sale percentage to zero to disable it. Backtests check adjustments at candle opens. An intrabar target or earlier signal may close the entire position first.

| Profile | Buy / sell | ADX | Top pairs | Target multiplier | Sell half at |
| --- | --- | --- | --- | --- | --- |
| Fast | 5 / 4 | 20 | 3 | 3 | 0.6% |
| Standard | 7 / 5 | 25 | 2 | 4 | 1% |
| Slow | 8 / 6 | 30 | 1 | 5 | 1.5% |

Run `python /app/compare_rotation.py /data /out --end 2026-12-15` in the runner with the walk-forward spot files. This compares fixed profiles plus Standard without ranking and Standard without partial or adaptive profit taking. Use `--rotation` in the local smoke test for a 365-day Standard job.

## Base profiles

Momentum enters on a positive MACD histogram crossover with RSI above threshold and exits on negative histogram. Trend enters with EMA20 above EMA50 and ADX above threshold and exits on the opposite EMA ordering. Reversion enters below the lower Bollinger band with RSI below threshold and exits at the middle band. Each uses the configured ROI and stop loss. These are experimental baselines.

Historical jobs download 40 days for warmup and simulate the last 30 completed UTC days. Exchange fill assumptions and the paper-only daily loss guard differ from forward tests. Treat market change as a reference, not a fee-adjusted benchmark.

## Strategy lab

Open Create bot or Tune a copy. Pick a template and a starting profile. Fast, Standard and Slow change indicator settings only. Adjust a slider or type a value for a custom setup. Switching templates loads Standard. Save bot creates an idle configuration. Existing bots and runs keep their original settings.

| Template | Parameters | Trigger and exit |
|---|---|---|
| MACD momentum | RSI period and floor, MACD fast, slow and signal | Histogram crosses above zero with RSI above floor. Exit on negative histogram. |
| EMA trend | Fast and slow EMA, ADX period and floor | Fast above slow with sufficient ADX. Exit when fast falls below slow. |
| Bollinger reversion | Band period and width, RSI period and ceiling | Close below lower band with low RSI. Exit at middle band. |
| Channel breakout | Entry and exit windows, relative volume | Close above previous highs. Exit below previous lows. |
| RSI pullback | EMA periods, RSI period, recovery and upper levels | RSI crosses above recovery level in an uptrend. Exit at upper level or trend reversal. |
| Volume impulse | EMA period, candle gain %, relative volume | Bullish candle clears the EMA with enough gain and volume. Exit below EMA. |

Relative volume uses the preceding 20 candles. All periods count candles at the selected timeframe. Compare profiles queues three independent historical simulations with preset signal parameters. Test draft queues the exact custom setup. Both use the regular single-worker queue without occupying a paper slot. Open Backtesting to review the actual dates, settings, returns, trade counts and drawdowns. Tune a copy from any result to refine or save it. Runs crossing midnight UTC may use different dates. Verify the dates before comparing results. Profiles describe settings, not expected returns.

## Advanced mode

Choose **Advanced · combine signals** in Strategy lab. Start from Range recovery or Trend breakout. Each preset resets the rule selection and signal parameters. Wallet and risk controls stay unchanged. Test draft queues one configuration. Tune a copy on a result reopens its rules.

Any selected buy trigger can fire. Every checked confirmation must pass on that candle. Any sell condition can exit and suppresses a simultaneous entry. Positive volume is required for entries. At least one buy and sell rule must be selected. The two ADX regimes are mutually exclusive. Stop loss and ROI remain separate engine rules.

- Range recovery enters when price crosses back above the lower Bollinger band (20 periods, 2 deviations) after RSI was at most 35 and current ADX is below 25. It exits at the middle band.
- Trend breakout enters on the first close above the prior 20 highs with EMA20 above EMA50, ADX at least 25 and volume at least 1.5 times the prior 20-bar mean. It exits below the prior 10 lows or when EMA20 drops below EMA50.

RSI and ADX use 14 bars. MACD uses 12/26/9. RSI recovery and MACD histogram sign changes are optional event triggers. Channel windows and reference volume exclude the current bar. These presets are experimental. Compare the same costs and time windows and reserve a separate validation period.

See [Freqtrade guards and triggers](https://www.freqtrade.io/en/stable/hyperopt/) and [signal collisions](https://www.freqtrade.io/en/stable/strategy-customization/). The smoke test option --advanced submits both backtests.

## Market Regime Detection

Select Market Regime Detection in Strategy lab. The classifier evaluates closed candles separately for each pair. Standard parameters below are experimental defaults, not optimized thresholds.

- When ADX(14) is below 25, allow range recovery only. Previous close must be at or below the lower Bollinger band (20, 2), prior RSI(14) at most 35, and current close back inside the lower half of the bands.
- With ADX at least 25, require EMA20 above EMA50 for bullish breakout. Enter on the first close above the previous 20 highs with volume at least 1.5 times the preceding 20-bar average. Otherwise block entry during bearish trends.
- Treat volatility independently. At ATR(14) / close of 1% or more, halve the proposed stake. Skip if below the exchange minimum. Existing positions keep their size.
- The entry tag records the selected rule and volatility flag. Range positions exit at the middle band. Breakout positions exit on a close below the previous ten lows or EMA20 below EMA50. Regime changes do not replace existing exit rules. Stop loss and ROI still apply.

Both the editor and Backtesting accept 30, 90, 180 or 365 complete UTC days. Each queued test stores its end date. Annual data is cached separately from short tests. The smoke test switch --regime queues three Standard runs. All tests remain paper only.

## Multi-timeframe analysis

In Strategy lab, choose any template, enable Multi-timeframe analysis, then use Test draft or Save bot. Tune a copy preserves these controls. Changing the base signal profile leaves the confirmations intact. Existing bots and old snapshots default to single-timeframe processing.

- **4h trend** requires EMA20 above EMA50 on the same pair.
- **1h confirmation** requires close above EMA20 and RSI(14) at or above the configured minimum (default 50).
- **15m entry** uses the selected strategy and requires both confirmations. Exits remain independent. At ATR(14) of 1% of close or higher, reduce new orders to 50% of the proposed stake by default. Skip below exchange minimum. Market Regime uses its own ATR controls exactly once.

All timestamps denote candle opens in UTC. A 15m candle opening at 03:30 uses the 4h candle that closed at 00:00. The 03:45 candle can first use the 4h candle closing at 04:00. Each confirmation requires an exact closed timestamp and consecutive history. Missing confirmations block entries. Historic simulations use a dedicated data cache with extra warmup for higher frames. The application checks higher-frame coverage before reporting a result. See [Freqtrade informative pairs](https://www.freqtrade.io/en/stable/strategy-customization/).

Run tests/smoke.cjs with --mtf to queue a 30-day RSI Pullback Slow control and a filtered run. No saved bots are started by this check.

## Optional MTF risk controls

Enable Multi-timeframe analysis and choose Apply tested settings to set hourly RSI 45, BTC confirmation, ATR multiple 2 and four cooldown candles. Select the desired signal template separately. Existing single-timeframe bots and previous MTF configurations keep these controls off. Each control can be changed independently.

- BTC filter requires the latest closed BTC/USDT 4h EMA20 above EMA50 and 1h close above EMA20. Missing BTC confirmation blocks entries. BTC is downloaded as reference data even when excluded from the tradable pairs.
- The dynamic stop uses the last closed 15m close minus the selected multiple of ATR(14). The fixed initial stop remains the floor. The stop only tightens, stale bars leave the previous stop in place, and the separate trailing stop is disabled. ATR stake reduction is independent of this exit rule.
- CooldownPeriod locks the exited pair with Freqtrade's candle rounding. Four candles means at least one hour on 15m bars. Zero disables cooldown. Backtests enable protections explicitly and verify the risk flags before reporting success.

Run the local smoke test with --combo to submit a 90-day EMA Trend Standard simulation. See [Freqtrade custom stoploss](https://www.freqtrade.io/en/stable/strategy-callbacks/#custom-stoploss) for assumptions about candle highs and lows.

## Adaptive risk and walk-forward testing

Enable Multi-timeframe analysis and select Apply adaptive settings. This keeps the signal template, enables BTC confirmation and sets the hourly RSI floor to 45. Existing bots retain their prior behavior.

- The default base multiplier is 4. A volatile closed bar adds 1 to the multiplier using the same volatility threshold as stake reduction. A wider candidate cannot lower an existing stop.
- Trailing updates require a completed bar from the trade with at least 1% net profit at its close. Below the threshold the last stop stays in force. Set the threshold to zero for immediate updates.
- The regular pair cooldown is one 15-minute candle with exchange candle rounding. After a net loss, the total minimum wait is eight candles from the last close. Zero loss cooldown disables the extra check.
- Fresh signal mode triggers on a false-to-true transition of the complete entry condition. A transition missed during cooldown is discarded.

Test draft uses the specified multiplier. Walk-forward test instead evaluates base multiples 3, 4 and 5 on the 90 days immediately preceding the requested window. Highest net USDT wins, then lowest drawdown, then closest to 4. If any candidate has fewer than ten trades, the result is marked sparse and uses 4. The worker starts a fresh wallet for the selected test, saves selection.json alongside the archives and reports the chosen multiplier. It never changes the draft or a running bot. Use --walk in the local smoke test to exercise this flow.

For the two reference profiles run `python /app/walk_forward.py /data /out --end 2026-12-15` inside the runner image. Supply ordered Binance spot Feather candles for BTC, ETH and SOL against USDT at 15m, 1h and 4h for the preceding 480 days including warm-up. Use a separate output folder per run. The CSV includes training and control rows. Each horizon has one independent parameter selection, held constant throughout its test. The three test periods overlap and must not be compounded. Simulations exclude the paper-only daily loss gate.

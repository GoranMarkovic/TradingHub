# TradingHub

Private Binance Spot paper dashboard for three independent Freqtrade engines. No exchange account required.

The quick start below is **desktop development**. For the 4 GB VM use the [production and promotion runbook](docs/DEPLOYMENT.md). Production accepts signed, reviewed Pulse v7 presets and omits both research workers.

1. Copy .env.example to .env only for a new installation. Set DB_PASSWORD to a random alphanumeric string and ADMIN_PASSWORD to a unique long password containing upper and lower case letters, digits and punctuation.
2. From the repository root run the following commands with Docker Compose.

```sh
docker compose --env-file .env -f deploy/compose.yml -f deploy/compose.dev.yml build web bot1
docker compose --env-file .env -f deploy/compose.yml -f deploy/compose.dev.yml up -d
```

3. Open http://127.0.0.1:5180 and sign in with the administrator password. Start Momentum or clone it to try other strategies. Three matching idle bots can start a seven-day comparison. Backtesting runs independently.

Run dotnet build and dotnet test with .NET 10. For the local browser smoke test install Playwright for Node and Microsoft Edge, then run node --env-file=.env tests/smoke.cjs. The optional --start, --three and --backtest switches create paper activity. Use a disposable instance for testing.

Read [deployment](docs/DEPLOYMENT.md), [architecture](docs/ARCHITECTURE.md), [security](docs/SECURITY.md), [strategies](docs/STRATEGIES.md) and [remaining validation](docs/ROADMAP.md).

Use **Create bot → Strategy lab** to compare three profiles per strategy or test custom parameters. See [strategy settings](docs/STRATEGIES.md). Run the browser smoke test with --lab to enqueue three channel breakout backtests.

Use **Strategy Optimizer → Run Recovery study** to compare fixed rebound profiles, position limits and execution costs. Open a completed v4 study to draft a paper bot. Add `--recovery` to the browser smoke test with a completed 365-day study, or include `--queue-recovery` as well to submit a new 90-day study.

Use **Strategy Optimizer → Run Rebound v5** for 90, 180, 365 or 1,358 days. The [Rebound guide](docs/STRATEGIES.md#rebound-v5) explains BTC regimes, position sizing, test controls and limitations. With a completed 1,358-day study, `--rebound` checks all four views and the Shared draft. Add `--queue-rebound` to queue a fresh 90-day study.

Use **Strategy Optimizer → Run Rally v6** to evaluate upside entries against v5 and Recovery Three. The [Rally guide](docs/STRATEGIES.md#rally-v6) covers the BTC thresholds, confirmation options, trade attribution and separate exit rules. With a completed 1,358-day study use `--rally` for browser checks. Add `--queue-rally` to submit a fresh 90-day study.

Use **Strategy Optimizer → Run Pulse v7** to compare pullback confirmations, shorter rally timeouts and older profiles over four horizons. The [Pulse guide](docs/STRATEGIES.md#pulse-v7) explains how to run independent 90-day comparisons. With a completed 1,358-day study, `--pulse` checks the dashboard and drafts. Add `--queue-pulse` to submit a 90-day study.

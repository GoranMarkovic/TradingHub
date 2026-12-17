# Architecture

Blazor Interactive Server uses Identity and a short-lived HubDb per operation. PostgreSQL holds users, templates as bot settings, runs, latest trade arrays, equity samples and activity. Each active run is assigned a unique numeric slot. A background service refreshes a 60-second command lease every 15 seconds through atomic file replacement. Python supervises Freqtrade on a private loopback REST port and returns a report keyed by run UUID. Freqtrade owns one persistent SQLite file per run. Web never writes it.

Dashboard equity is initial capital plus reported open and closed net profits. Fees are informational and not subtracted twice. Chart data includes currently assigned slots only and uses last known marks. Closed and open results remain in Trade history after End run. Reports are snapshots, not a full order-event ledger. The backtest container serializes jobs from the control volume and stores separate archives.

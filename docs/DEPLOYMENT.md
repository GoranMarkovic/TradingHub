# Desktop research and home paper trading

## Release checklist

If the registry accepts only one image during a release, retry the same tag. Publication preserves an existing image tag and checks both remote manifests before creating the release. Never reuse a published version for different code.

If an initial push creates the workflow and the tag together, check the Actions page for a tag run. If missing, run TradingHub manually from main with the existing release tag. The manual job checks the selected commit against the tag and main history before building the tagged source.

Push a reviewed semantic version tag to publish. The tag workflow runs the test suites, publishes the web and runner images to GHCR and then creates the GitHub release. Verify the release job before installation. Signed configurations and the public verification key travel separately. Keep the private signing key on the desktop.

Use the development Compose commands in README on the desktop only. Set HUB_RELEASE to the intended immutable tag (for example v1.0.0) before rebuilding web and runner. Recreate the research worker and web on that release between experiments. Keep the desktop keys volume private and backed up. It holds the P-256 signing key alongside the ASP.NET keys. The VM only receives the public key. Use distinct credentials on the two machines.

1. Test the release candidate and run Strategy Optimizer → Run Pulse v7 with 1,358 days selected. Review the matching 90, 180, 365 and 1,358 day results, stress cases and separate paper performance. The four periods overlap. A positive simulation does not establish future profitability.
2. Expand Strategy promotion on the selected report. Copy the public verification key to the VM through a trusted channel. Each period must have positive net return, at least 10 trades, and drawdown at most 10%. Review and approve each desired preset manually. Download its signed JSON. Legacy reports remain readable but need a new study for approval. A paper trial is a manual review step.
3. Release the exact reviewed source as a new vX.Y.Z tag using the existing GHCR workflow. Never reuse a tag. The release label is an operator assertion, not a source attestation. Keep the desktop, report directory and signing account trusted. Do not change code under a tested release label.
4. After deployment sign in → Bots → Import approved paper strategy. Review the profile and results, then click Start. Only Standard, Fast, Slow and Open Pulse v7 presets can be signed. A package contains settings and evidence only. Its profile, release and UTC test end identify the version. Run snapshots preserve that name and all parameters. Import never edits a running bot. Archive idle old versions when convenient. Other versions and custom drafts stay on the desktop.

## VM installation

Use a separate Linux VM with 2 vCPU, 4 GB RAM, 30 GB disk and optionally 2 GB swap. This is a starting budget. Monitor docker stats, OOM events and free space during paper trials. Limits are 640 MiB and 0.6 CPU per runner, 512 MiB and 0.6 CPU for web, 384 MiB and 0.5 CPU for PostgreSQL. Logs rotate at 3 × 10 MB per long-running container. Named volumes and backups grow independently.

Install Python 3.11+, Git, Docker Engine and Compose v2 with !reset support. Check out the approved tag under /opt/tradinghub. Sign in to GHCR with read access. Copy .env.example to .env on the VM, set permissions to 600 and generate independent credentials as described in README. Set these four values for the approved release.

    HUB_RELEASE=v1.0.0
    WEB_IMAGE=ghcr.io/OWNER/tradinghub-web:v1.0.0
    BOT_IMAGE=ghcr.io/OWNER/tradinghub-runner:v1.0.0
    APPROVAL_PUBLIC_KEY=BASE64_PUBLIC_KEY_FROM_DESKTOP

Use the lowercase owner. Run from the repository root with no conflicting exported Compose variables. Never run the development quick start here.

    export BACKUP_DIR=/mnt/tradinghub-backups
    bash deploy/scripts/deploy.sh
    docker compose -f .local/home.json ps
    curl -fsS http://127.0.0.1:5180/health

The manual script uses the tradinghub-home project on first install and refuses existing unmanaged volumes. The protected .local/home.json stores the active resolved configuration including secrets. Preserve it across checkouts. Only use the deployment scripts to switch projects. No optimizer, validation slot or backtest worker runs here. PostgreSQL and runner APIs have no public ports. Connect via an SSH tunnel or trusted private HTTPS proxy with WebSocket forwarding to loopback port 5180. Confirm each bot timestamp after starting it. Health covers web and database only.

## Snapshot, upgrade and restore

Use an encrypted off-VM mount for BACKUP_DIR. Check that it is mounted before every manual backup or upgrade. Keep backups, .env and .local private. Never use down -v. The backup stops services including PostgreSQL during a cold volume copy. It resumes previously running services after a standalone backup. Allow downtime for the archive. The physical snapshot includes PostgreSQL, control and approval files, engine databases, keys, configuration, checksums and image IDs. Retain the exact container images separately including PostgreSQL and Alpine for disaster recovery. Snapshot files are sensitive and checksums only detect corruption.

    bash deploy/scripts/backup.sh

Optional daily backup at 04:00 VM time uses the service account and paths in the supplied systemd units. Review paths first and keep seven daily and four weekly copies on external storage. No automatic deletion is configured.

    sudo install -m 644 deploy/tradinghub-backup.* /etc/systemd/system/
    sudo systemctl daemon-reload
    sudo systemctl enable --now tradinghub-backup.timer

For an upgrade pause entries, wait for open positions to close, stop and end each run. Repeat release review, change the image tags and release in .env and run deploy.sh. An active slot blocks upgrades. The script snapshots the previous installation before applying migrations. Import fresh packages after a release change. Deployment is manual. If startup fails, inspect logs and restore the previous snapshot as needed.

Test recovery on an isolated VM first. Only use trusted snapshots. Restore the saved image IDs and corresponding tags, then run the following command with the selected directory.

    bash deploy/scripts/rollback.sh /mnt/tradinghub-backups/YYYYMMDDTHHMMSSZ

Rollback verifies hashes and local image IDs, creates separate named volumes, restores into them and stops the current project before switching. Previous volumes and the old manifest remain on disk. Allow room for both copies. Runs active at snapshot time can resume automatically. Check the active project, run IDs, equity, open positions and timestamps before relying on it. Align the checkout and .env with the restored release for future deployments.

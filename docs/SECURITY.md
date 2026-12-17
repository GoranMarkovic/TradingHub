# Security

Keep .env and backups private. ADMIN_PASSWORD is applied only on first database initialization. Changing the environment does not rotate an existing Identity password. No self-registration. The Freqtrade API uses per-process credentials. The service network and command volume are trusted boundaries. Do not mount docker.sock or provide exchange credentials. Only trusted repository code should run in the strategy container.

Pause prevents fresh entries. Existing orders may still fill. Stop also suspends exit management. If connectivity is lost the strategy rejects entries once the lease expires. Daily realized loss uses UTC and initial capital. These controls cannot guarantee a specific maximum loss. Use loopback or a private trusted HTTPS proxy. Never forward port 5180 from the internet.

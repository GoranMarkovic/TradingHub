"""Manage one isolated, paper-only Compose installation. Run from the repository root."""
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
import uuid
from pathlib import Path

LIVE = Path(".local/home.json")
VOLUMES = ("database", "control", "keys", "one", "two", "three", "validation")
SERVICES = {"init", "postgres", "web", "bot1", "bot2", "bot3"}


def docker(*args, **options):
    return subprocess.run(["docker", *args], check=True, **options)


def output(*args):
    return docker(*args, stdout=subprocess.PIPE).stdout.decode().strip()


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def compose(file, *args):
    return ("compose", "-f", str(file), *args)


def save(path, config):
    # Compose interpolates dollar signs again when reading a rendered file.
    path.write_text(json.dumps(config).replace("$", "$$"), encoding="utf8")


def read(path):
    return json.loads(path.read_text(encoding="utf8").replace("$$", "$"))


def check(config):
    services = config["services"]
    require(set(services) == SERVICES, "Unexpected production services")
    env = services["web"]["environment"]
    release = env["HUB_RELEASE"]
    require(re.fullmatch(r"v\d+\.\d+\.\d+", release), "Use a versioned release")
    for name in ("web", "bot1", "bot2", "bot3"):
        service = services[name]
        settings = service["environment"]
        require(settings["HUB_MODE"] == "production" and settings["HUB_RELEASE"] == release
                and settings["APPROVAL_PUBLIC_KEY"] == env["APPROVAL_PUBLIC_KEY"]
                and service["image"].endswith(":" + release), "Release or key mismatch")
    for vol in VOLUMES:
        require(config["volumes"][vol]["name"] == config["name"] + "_" + vol, "Unexpected volume")


def digest(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def image_ids(config):
    return {name: output("image", "inspect", "-f", "{{.Id}}", service["image"])
            for name, service in config["services"].items()}


def snapshot(upgrade=False):
    root = Path(os.environ["BACKUP_DIR"])
    require(root.is_absolute() and root.is_dir(), "Mount the protected backup directory first")
    config = read(LIVE)
    check(config)
    dest = root / time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    dest.mkdir()
    dc = compose(LIVE)
    running = output(*dc, "ps", "--services", "--status", "running").split()
    ids = image_ids(config)
    for name in running:
        container = output(*dc, "ps", "-q", name)
        require(output("inspect", "-f", "{{.Image}}", container) == ids[name], "Local image changed")
    images = config["services"]
    save(dest / "home.json", config)
    (dest / "images.json").write_text(json.dumps(ids))
    completed = False
    try:
        if "web" in running:
            docker(*dc, "stop", "web")
        if upgrade:
            query = 'SELECT count(*) FROM "Runs" WHERE "Slot" IS NOT NULL'
            require(output(*dc, "exec", "-T", "postgres", "psql", "-U", "hub", "-Atc", query) == "0",
                    "End all paper runs before upgrading")
        docker(*dc, "stop")
        for name in VOLUMES:
            vol = config["volumes"][name]["name"]
            docker("volume", "inspect", vol, stdout=subprocess.DEVNULL)
            with (dest / (name + ".tgz")).open("xb") as stream:
                docker("run", "--rm", "--network", "none", "-v", vol + ":/state:ro",
                       images["init"]["image"], "tar", "czf", "-", "-C", "/state", ".", stdout=stream)
        hashes = {f.name: digest(f) for f in dest.iterdir()}
        (dest / "checksums.json").write_text(json.dumps(hashes))
        completed = True
        print("Snapshot", dest, flush=True)
    finally:
        if running and not (completed and upgrade):
            docker(*dc, "start", *running)


def fresh(project):
    existing = output("volume", "ls", "-q").splitlines()
    require(not any(v.startswith(project + "_") for v in existing), "Project already has volumes")


def activate(candidate):
    candidate.replace(LIVE)
    docker(*compose(LIVE, "up", "-d", "--pull", "never"))
    for _ in range(30):
        try:
            with urllib.request.urlopen("http://127.0.0.1:5180/health", timeout=3) as response:
                if response.status == 200:
                    print("Web and database ready. Verify bot timestamps separately.")
                    return
        except OSError:
            time.sleep(2)
    raise SystemExit("Health check failed. Inspect logs and use rollback.sh if necessary.")


def deploy():
    project = read(LIVE)["name"] if LIVE.exists() else "tradinghub-home"
    if not LIVE.exists():
        fresh(project)
    config = json.loads(output("compose", "-p", project, "--env-file", ".env",
                               "-f", "deploy/compose.yml", "-f", "deploy/compose.prod.yml",
                               "config", "--format", "json"))
    check(config)
    candidate = LIVE.with_name("next.json")
    save(candidate, config)
    if LIVE.exists():
        old = read(LIVE)
        require(old["services"]["web"]["environment"]["HUB_RELEASE"] !=
                config["services"]["web"]["environment"]["HUB_RELEASE"], "Choose a new release")
        require(old["services"]["postgres"]["environment"] == config["services"]["postgres"]["environment"],
                "Database credentials changed")
    # Pull both versioned application images. All three slots share the runner.
    docker(*compose(candidate, "pull", "web", "bot1"))
    for service in ("init", "postgres"):
        image = config["services"][service]["image"]
        if not output("image", "ls", "-q", image):
            docker("pull", image)
    if LIVE.exists():
        snapshot(upgrade=True)
    activate(candidate)


def restore(dest):
    hashes = json.loads((dest / "checksums.json").read_text())
    for name in ["home.json", "images.json", *(v + ".tgz" for v in VOLUMES)]:
        require(digest(dest / name) == hashes[name], "Corrupt snapshot")
    config = read(dest / "home.json")
    check(config)
    require(image_ids(config) == json.loads((dest / "images.json").read_text()),
            "Restore the exact saved images first")
    project = "tradinghub-restore-" + uuid.uuid4().hex[:12]
    fresh(project)
    config["name"] = project
    config["networks"]["default"]["name"] = project + "_default"
    for name, spec in config["volumes"].items():
        spec["name"] = project + "_" + name
    candidate = LIVE.with_name("restore.json")
    save(candidate, config)
    docker(*compose(candidate, "create", "--pull", "never"))
    for name in VOLUMES:
        with (dest / (name + ".tgz")).open("rb") as stream:
            docker("run", "--rm", "-i", "--network", "none", "-v", project + "_" + name + ":/state",
                   config["services"]["init"]["image"], "tar", "xzf", "-", "-C", "/state", stdin=stream)
    if LIVE.exists():
        docker(*compose(LIVE, "stop"))
        LIVE.rename(LIVE.with_name("previous-" + uuid.uuid4().hex + ".json"))
    activate(candidate)


if __name__ == "__main__":
    import fcntl
    os.umask(0o077)
    LIVE.parent.mkdir(exist_ok=True)
    with LIVE.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if sys.argv[1:] == ["deploy"]:
            deploy()
        elif sys.argv[1:] == ["backup"]:
            snapshot()
        elif len(sys.argv) == 3 and sys.argv[1] == "rollback":
            restore(Path(sys.argv[2]))
        else:
            raise SystemExit("Use deploy, backup or rollback SNAPSHOT")


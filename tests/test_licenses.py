"""Runs license.py against a throwaway git remote, and the C# client against a local web server.

Needs git, the .NET SDK, and: pip install pytest cryptography
"""
import functools
import shutil
import subprocess
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import license as tool

A, B = "a" * 64, "b" * 64
DEAD_URL = "http://127.0.0.1:1"


@pytest.fixture(scope="session")
def driver(tmp_path_factory):
    out = tmp_path_factory.mktemp("driver")
    subprocess.run(["dotnet", "build", str(ROOT / "tests/driver/Driver.csproj"), "-o", str(out),
                    "-v", "q", f"-p:BaseIntermediateOutputPath={out}/obj/"], check=True)
    return ["dotnet", str(out / "Driver.dll")]


@pytest.fixture
def repo(tmp_path, monkeypatch):
    path, remote = tmp_path / "repo", tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
    subprocess.run(["git", "clone", "-q", str(remote), str(path)], check=True, capture_output=True)
    for args in (["config", "user.name", "t"], ["config", "user.email", "t@example.com"],
                 ["config", "commit.gpgsign", "false"], ["config", "push.autoSetupRemote", "true"]):
        subprocess.run(["git", "-C", str(path), *args], check=True)
    private = tmp_path / "private"
    for name, value in {"REPO": path, "PUBLISHED": path / "docs", "PRIVATE": private,
                        "KEY_FILE": private / "signing_key.pem",
                        "NAMES_FILE": private / "customers.json"}.items():
        monkeypatch.setattr(tool, name, value)
    return path


@pytest.fixture
def cli(repo, monkeypatch, capsys):
    def call(*args):
        monkeypatch.setattr(sys, "argv", ["license.py", *args])
        tool.main()
        return capsys.readouterr().out
    call("init")
    return call


@pytest.fixture
def check(driver, cli, repo, tmp_path):
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    (repo / "docs").mkdir()
    server = ThreadingHTTPServer(("127.0.0.1", 0),
                                 functools.partial(Quiet, directory=str(repo / "docs")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    live = f"http://127.0.0.1:{server.server_port}"

    def call(hwid=A, online=True, days=0, offline_days=7, public_key=None):
        return subprocess.run(
            driver + [live if online else DEAD_URL, public_key or tool.public_key(),
                      str(tmp_path / f"cache-{hwid[0]}" / "c.json"), hwid, str(days),
                      str(offline_days)],
            capture_output=True, text=True, check=True).stdout.strip()

    yield call
    server.shutdown()
    server.server_close()


def pushed_files(repo):
    return subprocess.run(["git", "-C", str(repo), "ls-tree", "-r", "--name-only", "origin/main"],
                          capture_output=True, text=True).stdout.split()


def test_add_and_revoke(cli, check, repo):
    assert check() == "NotLicensed"
    cli("add", A, "--name", "Jan")
    assert pushed_files(repo) == [f"docs/{A}.txt"]
    assert check() == "ok"
    assert check(B) == "NotLicensed"
    cli("remove", "Jan")
    assert pushed_files(repo) == []
    assert check() == "NotLicensed"
    assert check(online=False) == "Offline"  # going offline doesn't bring it back


def test_customer_names_and_key_stay_private(cli, repo):
    cli("add", A, "--name", "Jan")
    assert "Jan" in cli("list")
    history = subprocess.run(["git", "-C", str(repo), "log", "-p"], capture_output=True, text=True)
    assert A in history.stdout
    assert "Jan" not in history.stdout and "PRIVATE KEY" not in history.stdout


def test_expiry_and_renewal(cli, check, repo):
    cli("add", A, "--days", "30")
    assert check() == "ok until"
    (repo / "docs" / f"{A}.txt").write_text(tool.sign(A, int(time.time()) - 5))
    assert check(days=-60) == "Expired"  # setting the PC's clock back doesn't help online
    assert "expired" in cli("list")
    cli("add", A)
    assert check() == "ok"


def test_offline(cli, check):
    cli("add", A)
    assert check(online=False) == "Offline"  # needs internet the first time
    assert check() == "ok"
    assert check(online=False, offline_days=0) == "Offline"
    assert check(online=False, days=6) == "ok"
    assert check(online=False, days=3) == "Clock"
    assert check(online=False, days=8) == "Offline"


def test_copied_and_forged_licenses(cli, check, repo):
    cli("add", A)
    shutil.copy(repo / "docs" / f"{A}.txt", repo / "docs" / f"{B}.txt")
    assert check(B) == "Invalid"
    real = tool.public_key()
    tool.KEY_FILE.unlink()
    cli("init")
    cli("add", A)
    assert check(public_key=real) == "Invalid"


def test_init_keeps_existing_key(cli):
    before = tool.KEY_FILE.read_bytes()
    assert "already" in cli("init")
    assert tool.KEY_FILE.read_bytes() == before


def test_failed_push_can_be_retried(cli, repo, tmp_path):
    remote = tmp_path / "remote.git"
    remote.rename(tmp_path / "gone")
    with pytest.raises(SystemExit, match="not online yet"):
        cli("add", A)
    (tmp_path / "gone").rename(remote)
    cli("publish")
    assert pushed_files(repo) == [f"docs/{A}.txt"]


def test_bad_input(cli):
    for args in (["add", "abc"], ["add", A, "--days", "0"], ["remove", "nobody"]):
        with pytest.raises(SystemExit):
            cli(*args)


def test_push_after_someone_else_pushed(cli, repo, tmp_path):
    cli("add", A)
    other = tmp_path / "other"
    subprocess.run(["git", "clone", "-q", str(tmp_path / "remote.git"), str(other)], check=True)
    (other / "README.md").write_text("x")
    for args in (["add", "."], ["-c", "user.name=o", "-c", "user.email=o@example.com",
                                "-c", "commit.gpgsign=false", "commit", "-qm", "x"], ["push", "-q"]):
        subprocess.run(["git", "-C", str(other), *args], check=True)
    cli("add", B)
    assert pushed_files(repo) == ["README.md", f"docs/{A}.txt", f"docs/{B}.txt"]

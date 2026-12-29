"""Create and remove licenses. Run `python license.py --help`.

Your private signing key and customer names are stored in your user folder
(.hwid-licenses), never in this repository, because this repository is public.
"""
import argparse
import base64
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature

REPO = Path(__file__).resolve().parent
PUBLISHED = REPO / "docs"  # GitHub Pages serves this folder
PRIVATE = Path(os.environ.get("HWID_LICENSES_DIR") or Path.home() / ".hwid-licenses")
KEY_FILE = PRIVATE / "signing_key.pem"
NAMES_FILE = PRIVATE / "customers.json"


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def create_key() -> None:
    PRIVATE.mkdir(parents=True, exist_ok=True)
    key = ec.generate_private_key(ec.SECP256R1())
    # O_EXCL: never overwrite an existing key.
    fd = os.open(KEY_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                  serialization.NoEncryption()))


def load_key() -> ec.EllipticCurvePrivateKey:
    if not KEY_FILE.exists():
        sys.exit("No signing key on this PC yet. Run: python license.py init\n"
                 "If you made one on another PC, copy its .hwid-licenses folder here instead.")
    return serialization.load_pem_private_key(KEY_FILE.read_bytes(), password=None)


def public_key() -> str:
    # X and Y, 32 bytes each. The point format puts one extra byte (0x04) in front.
    return b64(load_key().public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)[1:])


def sign(hwid: str, expires_at: int | None) -> str:
    payload = json.dumps({"hwid": hwid, "issued_at": int(time.time()),
                          "expires_at": expires_at}).encode()
    r, s = decode_dss_signature(load_key().sign(payload, ec.ECDSA(hashes.SHA256())))
    return f"{b64(payload)}.{b64(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}"


def read_license(path: Path) -> dict:
    body = path.read_text().split(".")[0]
    return json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))


def read_names() -> dict:
    return json.loads(NAMES_FILE.read_text("utf-8")) if NAMES_FILE.exists() else {}


def write_names(names: dict) -> None:
    NAMES_FILE.write_text(json.dumps(names, indent=2, ensure_ascii=False), "utf-8")


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True)


def publish(message: str) -> None:
    for args in (("add", "--all", "docs"), ("commit", "-m", message, "--", "docs"), ("push",)):
        result = git(*args)
        if result.returncode and args[0] == "push":
            # GitHub may have newer changes. Get them first, then push again.
            git("pull", "--rebase", "--autostash")
            result = git("push")
        if result.returncode and "nothing to commit" not in result.stdout:
            sys.exit(f"Saved on this PC, but not online yet. `git {args[0]}` said:\n"
                     f"{(result.stderr or result.stdout).strip()}\n"
                     "Fix that, then run: python license.py publish")
    print("Online. It can take about 10 minutes before apps see the change.")


def find(text: str) -> Path:
    """Find a license by HWID, the start of a HWID, or the exact customer name."""
    names = read_names()
    matches = [p for p in PUBLISHED.glob("*.txt")
               if (len(text) >= 6 and p.stem.startswith(text.lower())) or names.get(p.stem) == text]
    if len(matches) != 1:
        sys.exit("No license matches that." if not matches else
                 "More than one license matches that. Use the HWID from `python license.py list`.")
    return matches[0]


def hwid_argument(value: str) -> str:
    value = value.strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", value):
        raise argparse.ArgumentTypeError("a HWID is 64 characters, 0-9 and a-f")
    return value


def days_argument(value: str) -> int:
    if not 1 <= int(value) <= 36500:
        raise argparse.ArgumentTypeError("must be between 1 and 36500")
    return int(value)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python license.py")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="create your signing key (once)")
    sub.add_parser("public-key", help="show the public key to put in your app")
    add = sub.add_parser("add", help="license a PC, or renew it")
    add.add_argument("hwid", type=hwid_argument)
    add.add_argument("--days", type=days_argument, help="lifetime in days (default: never expires)")
    add.add_argument("--name", help="who it's for; stays on this PC")
    remove = sub.add_parser("remove", help="revoke a license")
    remove.add_argument("who", help="HWID, the start of one, or the customer name")
    sub.add_parser("list", help="list licenses")
    sub.add_parser("publish", help="push again after a failed push")
    args = parser.parse_args()

    if args.command == "init":
        if KEY_FILE.exists():
            print("You already have a signing key, so nothing was changed.")
        else:
            create_key()
            print(f"Created {KEY_FILE}\nBack this file up and never share it.")
        print(f"Public key for your app:\n{public_key()}")
    elif args.command == "public-key":
        print(public_key())
    elif args.command == "add":
        expires_at = int(time.time()) + args.days * 86400 if args.days else None
        token = sign(args.hwid, expires_at)
        PUBLISHED.mkdir(exist_ok=True)
        (PUBLISHED / f"{args.hwid}.txt").write_text(token)
        if args.name:
            write_names(read_names() | {args.hwid: args.name})
        publish("Update licenses")
    elif args.command == "remove":
        path = find(args.who)
        path.unlink()
        names = read_names()
        if names.pop(path.stem, None):
            write_names(names)
        publish("Update licenses")
    elif args.command == "list":
        names = read_names()
        print(f"{'HWID':<16}{'EXPIRES':<14}NAME")
        for path in sorted(PUBLISHED.glob("*.txt")):
            expires = read_license(path)["expires_at"]
            text = "never" if expires is None else time.strftime("%Y-%m-%d", time.localtime(expires))
            if expires is not None and expires <= time.time():
                text = "expired"
            print(f"{path.stem[:12]:<16}{text:<14}{names.get(path.stem, '')}")
    else:
        publish("Update licenses")


if __name__ == "__main__":
    main()

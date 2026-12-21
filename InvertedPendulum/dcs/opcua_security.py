"""Optional OPC UA security: encrypted connections and a username and password for every client.

Off by default, so the simulation runs on a laptop with no setup. Turn it on (run_hmi.py --secure) before the
server is reachable from a network. Then the server:
  - offers only signed and encrypted endpoints (Basic256Sha256 and Aes256Sha256RsaPss, SignAndEncrypt),
  - refuses anonymous clients: each one logs in with a username and password from the users file,
  - makes its own self-signed certificate on first start (kept in the pki folder; valid 5 years, made again
    when it expires or the machine's name changes).
Client certificates are not checked against a trust list; the password is what lets a client in.

The users file holds a salted PBKDF2-SHA256 hash per user, never the password. Manage it with:
  python -m dcs.opcua_security add-user <name>       # asks for the password twice
  python -m dcs.opcua_security remove-user <name>
  python -m dcs.opcua_security list-users
Both default to ~/.config/digitaltwins/ (shared by every simulation on the machine); --users / --pki override.
"""
import argparse
import getpass
import hashlib
import hmac
import json
import os
import secrets
import socket
import sys
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "digitaltwins"
DEFAULT_USERS = CONFIG_DIR / "opcua_users.json"
DEFAULT_PKI = CONFIG_DIR / "pki"
ITERATIONS = 200_000


def _hash(password, salt, iterations=ITERATIONS):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations).hex()


def load_users(path=DEFAULT_USERS):
    path = Path(path)
    if not path.is_file():
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f).get("users", {})


def save_users(users, path=DEFAULT_USERS):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"users": users}, f, indent=1)
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o600)       # owner only (no effect on Windows)
    except OSError:
        pass


def add_user(name, password, path=DEFAULT_USERS):
    if not name or len(password) < 8:
        raise ValueError("Give a username and a password of at least 8 characters")
    users = load_users(path)
    salt = secrets.token_bytes(16)
    users[name] = {"salt": salt.hex(), "iterations": ITERATIONS, "hash": _hash(password, salt)}
    save_users(users, path)


def check_password(users, name, password):
    u = users.get(name or "")
    if u is None or password is None:
        return False
    if isinstance(password, bytes):
        password = password.decode("utf-8", "replace")
    calc = _hash(password, bytes.fromhex(u["salt"]), int(u.get("iterations", ITERATIONS)))
    return hmac.compare_digest(calc, u["hash"])


class PasswordUserManager:
    """asyncua user manager: a client gets in only with a username and password from the users file."""

    def __init__(self, path=DEFAULT_USERS):
        self.path = Path(path)

    def get_user(self, iserver, username=None, password=None, certificate=None):
        from asyncua.crypto.permission_rules import User, UserRole
        users = load_users(self.path)        # read each time, so added or removed users apply at once
        if check_password(users, username, password):
            return User(role=UserRole.User, name=username)
        return None


def advertised_host(host):
    """The name clients use to reach the server: the machine's network name when bound to every interface."""
    if host in ("127.0.0.1", "localhost"):
        return "localhost"
    if host in ("0.0.0.0", "", "::"):
        name = socket.gethostname()
        return name if "." in name else name + ".local"
    return host


def _host_names(host):
    """Every name a client may use for this machine; all go in the certificate."""
    short = socket.gethostname()
    names = [short, short.split(".")[0], short.split(".")[0] + ".local", advertised_host(host), "localhost"]
    return list(dict.fromkeys(n for n in names if n))


def ensure_certificate(key_file, cert_file, app_uri, host, days=1825):
    """A self-signed server certificate with every host name; made again if missing, expired or a name is missing."""
    from cryptography import x509
    from cryptography.x509.oid import ExtendedKeyUsageOID
    from asyncua.crypto import cert_gen, uacrypto

    names = _host_names(host)
    key_file, cert_file = Path(key_file), Path(cert_file)
    if key_file.is_file():
        with open(key_file, "rb") as f:
            from cryptography.hazmat.primitives.serialization import load_pem_private_key
            key = load_pem_private_key(f.read(), password=None)
    else:
        key = cert_gen.generate_private_key()
        key_file.write_bytes(cert_gen.dump_private_key_as_pem(key))
    try:
        os.chmod(key_file, 0o600)
    except OSError:
        pass
    if cert_file.is_file():
        cert = x509.load_der_x509_certificate(cert_file.read_bytes())
        try:
            have = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.DNSName)
        except x509.ExtensionNotFound:
            have = []
        if (not uacrypto.check_certificate(cert, app_uri) and {n.casefold() for n in names} <= {h.casefold() for h in have}
                and cert.public_key().public_numbers() == key.public_key().public_numbers()):
            return
    sans = [x509.UniformResourceIdentifier(app_uri)] + [x509.DNSName(n) for n in names]
    cert = cert_gen.generate_self_signed_app_certificate(
        key, app_uri.split(":")[-2], {"organizationName": "Digital twin simulation"}, sans,
        extended=[ExtendedKeyUsageOID.SERVER_AUTH, ExtendedKeyUsageOID.CLIENT_AUTH], days=days)
    from cryptography.hazmat.primitives.serialization import Encoding
    cert_file.write_bytes(cert.public_bytes(Encoding.DER))


async def secure(srv, app_uri, host, users_path=DEFAULT_USERS, pki_dir=DEFAULT_PKI):
    """Set up an asyncua Server (made with PasswordUserManager) for encrypted, password-only access."""
    from asyncua import ua

    if not load_users(users_path):
        raise RuntimeError(f"--secure needs at least one user in {users_path}. "
                           "Add one with: python -m dcs.opcua_security add-user <name>")
    pki = Path(pki_dir)
    pki.mkdir(parents=True, exist_ok=True)
    stem = app_uri.split(":")[-2]
    key, cert = pki / f"{stem}_key.pem", pki / f"{stem}_cert.der"
    ensure_certificate(key, cert, app_uri, host)
    await srv.load_certificate(str(cert))
    await srv.load_private_key(str(key))
    srv.set_security_policy([ua.SecurityPolicyType.Basic256Sha256_SignAndEncrypt,
                             ua.SecurityPolicyType.Aes256Sha256RsaPss_SignAndEncrypt])
    srv.set_identity_tokens([ua.UserNameIdentityToken])


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m dcs.opcua_security", description="Manage OPC UA users.")
    ap.add_argument("--users", default=str(DEFAULT_USERS), help=f"users file (default {DEFAULT_USERS})")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add-user", help="add a user, or change a user's password")
    a.add_argument("name")
    a.add_argument("--password-stdin", action="store_true", help="read the password from standard input")
    r = sub.add_parser("remove-user", help="remove a user")
    r.add_argument("name")
    sub.add_parser("list-users", help="list the users")
    args = ap.parse_args(argv)

    if args.cmd == "add-user":
        if args.password_stdin:
            pw = sys.stdin.readline().rstrip("\n")
        else:
            pw = getpass.getpass(f"Password for {args.name}: ")
            if pw != getpass.getpass("Again: "):
                sys.exit("The two passwords differ; nothing changed.")
        try:
            add_user(args.name, pw, args.users)
        except ValueError as e:
            sys.exit(str(e))
        print(f"Saved {args.name} in {args.users}")
    elif args.cmd == "remove-user":
        users = load_users(args.users)
        if users.pop(args.name, None) is None:
            sys.exit(f"No user called {args.name}")
        save_users(users, args.users)
        print(f"Removed {args.name}")
    else:
        names = sorted(load_users(args.users))
        print("\n".join(names) if names else f"No users in {args.users}")


if __name__ == "__main__":
    main()

"""Isolated Dropbox market storage verification. No academic credential fallback."""
import argparse
import hashlib
import json
import os
import secrets
import unittest
from unittest.mock import Mock
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

EXPECTED = "ti@imgestao.com.br"
PREFIX = "/IM Estrategia e Gestao/Dados"
NAMES = ("DROPBOX_MARKET_APP_KEY", "DROPBOX_MARKET_APP_SECRET",
         "DROPBOX_MARKET_REFRESH_TOKEN")

def request(url, data, headers):
    try:
        with urlopen(Request(url, data=data, headers=headers, method="POST"), timeout=30) as response:
            return response.read()
    except HTTPError as exc:
        # Do not emit request bodies, tokens or provider response details.
        raise RuntimeError(f"Dropbox HTTP {exc.code}") from None

def token():
    values = {key: os.environ.get(key) for key in NAMES}
    missing = [key for key, val in values.items() if not val]
    if missing:
        raise RuntimeError("Missing market credentials: " + ", ".join(missing))
    result = request("https://api.dropboxapi.com/oauth2/token", urlencode({
        "grant_type": "refresh_token", "refresh_token": values[NAMES[2]],
        "client_id": values[NAMES[0]], "client_secret": values[NAMES[1]],
    }).encode(), {"Content-Type": "application/x-www-form-urlencoded"})
    return json.loads(result)["access_token"]

class Client:
    def __init__(self, access):
        self.headers = {"Authorization": "Bearer " + access}

    def rpc(self, endpoint, payload=None):
        return json.loads(request("https://api.dropboxapi.com/2/" + endpoint,
                                  json.dumps(payload).encode(),
                                  {**self.headers, "Content-Type": "application/json"}))

    def content(self, endpoint, path, data=b""):
        args = {"path": path}
        if endpoint == "files/upload":
            args.update(mode="add", autorename=False, mute=True, strict_conflict=True)
        return request("https://content.dropboxapi.com/2/" + endpoint, data,
                       {**self.headers, "Dropbox-API-Arg": json.dumps(args),
                        "Content-Type": "application/octet-stream"})

def validate(client, write_probe=False):
    identity = client.rpc("users/get_current_account")
    if str(identity.get("email", "")).strip().casefold() != EXPECTED.casefold():
        raise RuntimeError("Account mismatch: refusing all writes")
    quota = client.rpc("users/get_space_usage")
    allocation = quota.get("allocation", {})
    allocated = allocation.get("allocated")
    used = quota.get("used")
    result = {"account_verified": True, "used_bytes": used,
              "allocated_bytes": allocated, "free_bytes": (
                  max(0, allocated-used) if isinstance(allocated,int) and isinstance(used,int) else None),
              "write_probe": "not_requested"}
    if write_probe:
        # Root is app-relative. Only a unique, newly created probe is removed.
        path = "/.im-market-probe-" + secrets.token_hex(16) + ".json"
        payload = b'{"purpose":"market-storage-integrity-test"}'
        uploaded = json.loads(client.content("files/upload", path, payload))
        try:
            downloaded = client.content("files/download", path)
            if hashlib.sha256(payload).digest() != hashlib.sha256(downloaded).digest():
                raise RuntimeError("Probe content mismatch")
            result["write_probe"] = "verified"
        finally:
            client.rpc("files/delete_v2", {"path": uploaded["id"]})
    return result

class Tests(unittest.TestCase):
    def test_wrong_account_no_write(self):
        client = Mock()
        client.rpc.return_value = {"email": "imgestao@outlook.com"}
        with self.assertRaises(RuntimeError):
            validate(client, True)
        client.rpc.assert_called_once_with("users/get_current_account")
        client.content.assert_not_called()

    def test_read_only(self):
        client = Mock()
        client.rpc.side_effect = [{"email": EXPECTED},
                                  {"used": 100, "allocation": {"allocated": 200}}]
        self.assertEqual(validate(client)["free_bytes"], 100)
        client.content.assert_not_called()

    def test_round_trip(self):
        client = Mock()
        client.rpc.side_effect = [{"email": EXPECTED},
                                  {"used": 100, "allocation": {"allocated": 200}}, {}]
        client.content.side_effect = [b'{"id":"id:probe"}',
                                      b'{"purpose":"market-storage-integrity-test"}']
        self.assertEqual(validate(client, True)["write_probe"], "verified")
        client.rpc.assert_called_with("files/delete_v2", {"path": "id:probe"})

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--write-probe", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        unittest.main(argv=["market-storage"], verbosity=2)
    else:
        try:
            print(json.dumps(validate(Client(token()), args.write_probe), indent=2))
        except (RuntimeError, OSError, ValueError, KeyError, TypeError) as exc:
            # Avoid logging exception bodies that could contain credentials.
            print(str(exc) if isinstance(exc, RuntimeError) else "Storage validation failed")
            raise SystemExit(1)

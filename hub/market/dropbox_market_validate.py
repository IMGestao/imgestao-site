"""Isolated Dropbox market storage verification. No academic credential fallback."""
import argparse
import json
import os
import secrets
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

# Keep the existing direct script entry point used by the Dropbox workflow.
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from hub.storage.object_store import DropboxObjectStore, verify_object

EXPECTED = "ti@imgestao.com.br"
PREFIX = "/IM Estratégia e Gestão/Dados"
FOLDERS = ("/IM Estratégia e Gestão", PREFIX, *(
    PREFIX + suffix for suffix in ("/Bronze", "/Bronze/Mercado", "/Silver",
    "/Silver/Mercado", "/Gold", "/Gold/Mercado", "/Backup", "/Logs")))

class DropboxError(RuntimeError):
    def __init__(self, status, tag=None, path_tag=None):
        super().__init__(f"Dropbox HTTP {status}")
        self.status, self.tag, self.path_tag = status, tag, path_tag
NAMES = ("DROPBOX_MARKET_APP_KEY", "DROPBOX_MARKET_APP_SECRET",
         "DROPBOX_MARKET_REFRESH_TOKEN")

def request(url, data, headers):
    try:
        with urlopen(Request(url, data=data, headers=headers, method="POST"), timeout=30) as response:
            return response.read()
    except HTTPError as exc:
        # Do not emit request bodies, tokens or provider response details.
        tag = path_tag = None
        try:
            error = json.loads(exc.read()).get("error", {})
            if isinstance(error, dict):
                tag = error.get(".tag")
                detail = error.get("path", {})
                if isinstance(detail, dict):
                    path_tag = detail.get(".tag")
        except (ValueError, TypeError, OSError, AttributeError):
            pass
        raise DropboxError(exc.code, tag, path_tag) from None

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

def ensure_folders(client):
    for path in FOLDERS:
        try:
            metadata = client.rpc("files/get_metadata", {"path": path})
        except DropboxError as exc:
            if (exc.status, exc.tag, exc.path_tag) != (409, "path", "not_found"):
                raise
            client.rpc("files/create_folder_v2", {"path": path, "autorename": False})
            metadata = client.rpc("files/get_metadata", {"path": path})
        if metadata.get(".tag") != "folder" or metadata.get("path_lower") != path.lower():
            raise RuntimeError("Folder verification failed")
    return len(FOLDERS)

def validate(client, write_probe=False, provision=False):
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
    if provision and not write_probe:
        raise RuntimeError("Provisioning requires a successful write probe")
    if write_probe:
        # Root is app-relative. Only a unique, newly created probe is removed.
        key = ".im-market-probe-" + secrets.token_hex(16) + ".json"
        payload = b'{"purpose":"market-storage-integrity-test"}'
        store = DropboxObjectStore(client)
        uploaded_id = store.put_new(key, payload)
        try:
            verify_object(store, key, payload)
            result["write_probe"] = "verified"
        finally:
            client.rpc("files/delete_v2", {"path": uploaded_id})
    if provision:
        result["folders_verified"] = ensure_folders(client)
    return result

class Tests(unittest.TestCase):
    def test_wrong_account_no_write(self):
        client = Mock()
        client.rpc.return_value = {"email": "imgestao@outlook.com"}
        with self.assertRaises(RuntimeError):
            validate(client, True)
        client.rpc.assert_called_once_with("users/get_current_account")
        client.content.assert_not_called()

    def test_folder_idempotence(self):
        client = Mock()
        client.rpc.side_effect = [{".tag": "folder", "path_lower": path.lower()} for path in FOLDERS]
        self.assertEqual(ensure_folders(client), 10)
        self.assertTrue(all(call.args[0] == "files/get_metadata" for call in client.rpc.call_args_list))

    def test_folder_creation(self):
        client = Mock()
        responses = []
        for path in FOLDERS:
            responses.extend([DropboxError(409, "path", "not_found"), {},
                              {".tag": "folder", "path_lower": path.lower()}])
        client.rpc.side_effect = responses
        self.assertEqual(ensure_folders(client), 10)

    def test_wrong_account_no_provision(self):
        client = Mock()
        client.rpc.return_value = {"email": "imgestao@outlook.com"}
        with self.assertRaises(RuntimeError):
            validate(client, True, True)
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

    def test_corrupt_probe_cleans_only_the_created_object_and_skips_provisioning(self):
        client = Mock()
        client.rpc.side_effect = [{"email": EXPECTED}, {}, {}]
        client.content.side_effect = [b'{"id":"id:generated-probe"}', b"corrupt"]
        with self.assertRaisesRegex(RuntimeError, "Probe content mismatch"):
            validate(client, True, True)
        self.assertEqual([call.args[0] for call in client.rpc.call_args_list],
                         ["users/get_current_account", "users/get_space_usage", "files/delete_v2"])
        client.rpc.assert_called_with("files/delete_v2", {"path": "id:generated-probe"})

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--write-probe", action="store_true")
    parser.add_argument("--provision", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        unittest.main(argv=["market-storage"], verbosity=2)
    else:
        try:
            report = validate(Client(token()), args.write_probe, args.provision)
            # Public repository: report outcomes, not precise private quota usage.
            free = report.pop("free_bytes")
            capacity = report.pop("allocated_bytes")
            report.pop("used_bytes")
            report["quota_read"] = free is not None
            report["capacity_gb"] = round(capacity / 1e9, 2) if isinstance(capacity, int) else None
            report["free_space_band_gb"] = ("below_0.1" if free < 1e8 else
                "0.1_to_1" if free < 1e9 else "at_least_1") if free is not None else None
            print(json.dumps(report, indent=2))
        except (RuntimeError, OSError, ValueError, KeyError, TypeError) as exc:
            # Avoid logging exception bodies that could contain credentials.
            print(str(exc) if isinstance(exc, RuntimeError) else "Storage validation failed")
            raise SystemExit(1)

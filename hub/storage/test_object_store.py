import io
import unittest
from unittest.mock import Mock

from hub.storage.object_store import DropboxObjectStore, ExperimentalR2ObjectStore, verify_object


class ObjectStoreTests(unittest.TestCase):
    def test_dropbox_delegates_to_the_existing_client(self):
        client = Mock()
        client.content.side_effect = [b'{"id":"id:fixture"}', b"fixture bytes"]
        store = DropboxObjectStore(client)

        self.assertEqual(store.put_new("probe/fixture.json", b"fixture bytes"), "id:fixture")
        client.content.assert_called_with("files/upload", "/probe/fixture.json", b"fixture bytes")
        verify_object(store, "probe/fixture.json", b"fixture bytes")
        client.content.assert_called_with("files/download", "/probe/fixture.json")

    def test_r2_sends_create_only_request_and_closes_download(self):
        client = Mock()
        body = io.BytesIO(b"fixture bytes")
        client.put_object.return_value = {"ETag": '"fixture-etag"'}
        client.get_object.return_value = {"Body": body}
        store = ExperimentalR2ObjectStore(client, "fixture-bucket")

        self.assertEqual(store.put_new("probe/fixture.json", b"fixture bytes"), '"fixture-etag"')
        client.put_object.assert_called_once_with(
            Bucket="fixture-bucket",
            Key="experiments/observatorio-im/probe/fixture.json",
            Body=b"fixture bytes",
            IfNoneMatch="*",
        )
        verify_object(store, "probe/fixture.json", b"fixture bytes")
        client.get_object.assert_called_once_with(
            Bucket="fixture-bucket", Key="experiments/observatorio-im/probe/fixture.json"
        )
        self.assertTrue(body.closed)

    def test_r2_rejects_conflict_without_a_retry_that_can_overwrite(self):
        client = Mock()
        client.put_object.side_effect = RuntimeError("PreconditionFailed")
        store = ExperimentalR2ObjectStore(client, "fixture-bucket")

        with self.assertRaisesRegex(RuntimeError, "PreconditionFailed"):
            store.put_new("fixture", b"fixture bytes")

        client.put_object.assert_called_once()
        self.assertEqual(client.put_object.call_args.kwargs["IfNoneMatch"], "*")

    def test_keys_outside_the_shared_format_do_not_reach_either_provider(self):
        keys = ("", ".", "..", "/path", "x/../path", "x//path", "x/", "a\\b", "Upper", "a%2f")
        for constructor in (
            DropboxObjectStore,
            lambda client: ExperimentalR2ObjectStore(client, "fixture-bucket"),
        ):
            client = Mock()
            store = constructor(client)
            for key in keys:
                with self.subTest(store=type(store).__name__, key=key):
                    with self.assertRaisesRegex(ValueError, "Invalid storage object key"):
                        store.put_new(key, b"")
                    with self.assertRaisesRegex(ValueError, "Invalid storage object key"):
                        store.read(key)
            self.assertEqual(client.mock_calls, [])

    def test_r2_requires_an_explicit_bucket(self):
        with self.assertRaisesRegex(ValueError, "experimental R2 bucket"):
            ExperimentalR2ObjectStore(Mock(), " ")

    def test_verify_object_rejects_corrupt_content_and_closes_stream(self):
        client = Mock()
        body = io.BytesIO(b"corrupt")
        client.get_object.return_value = {"Body": body}
        store = ExperimentalR2ObjectStore(client, "fixture-bucket")

        with self.assertRaisesRegex(RuntimeError, "Probe content mismatch"):
            verify_object(store, "fixture", b"expected")

        self.assertTrue(body.closed)

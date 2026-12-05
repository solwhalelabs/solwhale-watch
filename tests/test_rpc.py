import contextlib
import io
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import whalewatch as w


class RpcTests(unittest.TestCase):
    def test_non_json_response_is_retried_and_reported(self):
        def fake_urlopen(req, timeout=60):
            return io.BytesIO(b"<html>maintenance</html>")

        stderr = io.StringIO()
        with mock.patch.object(w.urllib.request, "urlopen", side_effect=fake_urlopen) as urlopen, \
                mock.patch.object(w.time, "sleep"), \
                contextlib.redirect_stderr(stderr):
            result = w.rpc("http://rpc.invalid", "getSlot", [], retries=2)

        self.assertIsNone(result)
        self.assertEqual(urlopen.call_count, 2)
        self.assertIn("[warn] getSlot failed: invalid JSON from RPC", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()

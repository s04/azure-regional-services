import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

import update_archive as archive


@patch("update_archive.time.sleep")
@patch("update_archive.urlopen")
class FetchTests(unittest.TestCase):
    def test_recovers_after_throttling_and_timeout(self, open_url, sleep):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b'{"Items":[]}'
        open_url.side_effect = [
            HTTPError("https://example.org", 429, "Busy", {"Retry-After": "7"}, None),
            TimeoutError(),
            response,
        ]
        data, _ = archive.fetch_json("https://example.org")
        self.assertEqual(data, {"Items": []})
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [7, 4])

    def test_stops_after_three_attempts(self, open_url, sleep):
        open_url.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            archive.fetch_json("https://example.org")
        self.assertEqual(open_url.call_count, 3)

    def test_permanent_error_fails_immediately(self, open_url, sleep):
        open_url.side_effect = HTTPError("https://example.org", 400, "Bad request", {}, None)
        with self.assertRaises(HTTPError):
            archive.fetch_json("https://example.org")
        sleep.assert_not_called()


class ArchiveTests(unittest.TestCase):
    def test_failed_query_stops_before_building_snapshot(self):
        failure = {"service": "Storage", "region": "eastus", "error": "timeout"}
        with (
            patch.object(archive, "fetch", return_value=(b"const data = []", {})),
            patch.object(archive, "fetch_price_snapshot", return_value={"failures": [failure]}),
            patch.object(archive, "build_medallion_documents") as build,
        ):
            self.assertEqual(archive.main(), 2)
            build.assert_not_called()

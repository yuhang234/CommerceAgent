import unittest
from collections import OrderedDict
from unittest.mock import patch

from Message.core.queue import SimpleMessageQueue
from Message.models.queue_models import QueueConfig


class QueueDeduplicationCacheTests(unittest.TestCase):
    def test_capacity_cleanup_evicts_only_oldest_entries(self):
        queue = SimpleMessageQueue(
            "dedup-cache-capacity",
            QueueConfig(enable_deduplication=True),
        )
        queue._deduplication_cache = OrderedDict(
            (f"key-{index}", None) for index in range(10001)
        )

        queue._cleanup_deduplication_cache()

        self.assertEqual(len(queue._deduplication_cache), 10000)
        self.assertNotIn("key-0", queue._deduplication_cache)
        self.assertIn("key-1", queue._deduplication_cache)
        self.assertIn("key-10000", queue._deduplication_cache)

    def test_time_window_cleanup_expires_cached_keys(self):
        queue = SimpleMessageQueue(
            "dedup-cache-expiration",
            QueueConfig(enable_deduplication=True, deduplication_window=300),
        )
        queue._deduplication_cache = OrderedDict(
            (("old-key", None), ("recent-key", None))
        )
        queue._last_cleanup_time = 100.0

        with patch("Message.core.queue.time.time", return_value=401.0):
            queue._cleanup_deduplication_cache()

        self.assertEqual(len(queue._deduplication_cache), 0)
        self.assertEqual(queue._last_cleanup_time, 401.0)


if __name__ == "__main__":
    unittest.main()

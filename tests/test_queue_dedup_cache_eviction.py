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
            (f"key-{index}", 9999.0) for index in range(10001)
        )

        with patch("Message.core.queue.time.monotonic", return_value=10000.0):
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
            (("old-key", 100.0), ("recent-key", 399.0))
        )

        with patch("Message.core.queue.time.monotonic", return_value=401.0):
            queue._cleanup_deduplication_cache()

        self.assertEqual(list(queue._deduplication_cache.items()), [("recent-key", 399.0)])


if __name__ == "__main__":
    unittest.main()

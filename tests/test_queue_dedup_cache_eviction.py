import unittest
from collections import OrderedDict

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


if __name__ == "__main__":
    unittest.main()

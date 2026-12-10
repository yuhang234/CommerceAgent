import unittest

from Message.core.queue import SimpleMessageQueue
from Message.models.queue_models import QueueConfig
from bridge.context import ChannelType, Context, ContextType


def make_context(msg_id: str) -> Context:
    return Context.create_pinduoduo_context(
        content="same payload",
        msg_id=msg_id,
        from_uid="customer-1",
        user_id="account-1",
        shop_id="shop-1",
        user_msg_type=ContextType.TEXT,
        channel_type=ChannelType.PINDUODUO,
    )


class QueueDeduplicationRegressionTests(unittest.IsolatedAsyncioTestCase):
    async def test_full_queue_rejection_does_not_poison_deduplication_cache(self):
        queue = SimpleMessageQueue("dedup-retry", QueueConfig(max_size=1))

        await queue.put(make_context("first"))
        rejected_context = make_context("retryable")

        with self.assertRaisesRegex(RuntimeError, "Queue is full"):
            await queue.put(rejected_context)

        first = await queue.get(timeout=0.1)
        self.assertIsNotNone(first)

        accepted_id = await queue.put(rejected_context)
        self.assertTrue(accepted_id)
        self.assertEqual(queue.size(), 1)

        accepted = await queue.get(timeout=0.1)
        self.assertIsNotNone(accepted)
        self.assertEqual(accepted.context.kwargs.msg_id, "retryable")

        # The queue has capacity now, so duplicate suppression—not saturation—
        # is what must prevent the repeated upstream message from being queued.
        duplicate_id = await queue.put(make_context("retryable"))
        self.assertTrue(duplicate_id)
        self.assertEqual(queue.size(), 0)

    async def test_expired_key_is_accepted_and_new_key_remains_cached(self):
        queue = SimpleMessageQueue(
            "dedup-expired-key", QueueConfig(max_size=2, deduplication_window=300)
        )
        await queue.put(make_context("same-after-idle"))
        await queue.get(timeout=0.1)

        # Simulate an idle period longer than the deduplication window.
        key = next(iter(queue._deduplication_cache))
        queue._deduplication_cache[key] = __import__('time').monotonic() - 301

        await queue.put(make_context("same-after-idle"))
        self.assertEqual(queue.size(), 1)

        # The newly accepted key must remain cached after the expiry pass.
        await queue.get(timeout=0.1)
        await queue.put(make_context("same-after-idle"))
        self.assertEqual(queue.size(), 0)

    async def test_distinct_messages_are_not_deduplicated(self):
        queue = SimpleMessageQueue("dedup-distinct", QueueConfig(max_size=2))

        first_id = await queue.put(make_context("first"))
        second_id = await queue.put(make_context("second"))

        self.assertNotEqual(first_id, second_id)
        self.assertEqual(queue.size(), 2)


if __name__ == "__main__":
    unittest.main()

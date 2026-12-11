import asyncio
import unittest

from Message.core.queue import SimpleMessageQueue
from Message.models.queue_models import QueueConfig


class QueueTimeoutTests(unittest.IsolatedAsyncioTestCase):
    async def test_zero_timeout_returns_none_instead_of_waiting_forever(self):
        queue = SimpleMessageQueue("zero-timeout", QueueConfig())

        result = await asyncio.wait_for(queue.get(timeout=0), timeout=0.1)

        self.assertIsNone(result)

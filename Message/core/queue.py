"""
简化的消息队列实现
只支持FIFO队列，移除未使用的复杂功能
"""

import asyncio
import hashlib
import time
from collections import OrderedDict
from typing import Optional, Dict
from utils.logger_loguru import get_logger

from ..models.queue_models import MessageWrapper, QueueStats, QueueConfig
from bridge.context import Context, _context_value


logger = get_logger(__name__)


class SimpleMessageQueue:
    """简化的消息队列 - 只支持FIFO"""

    def __init__(self, name: str, config: QueueConfig):
        self.name = name
        self.config = config
        self.logger = get_logger(f"Queue.{name}")

        # 基本队列
        self._queue = asyncio.Queue(maxsize=config.max_size)
        self._stats = QueueStats()
        self._closed = False

        # 去重缓存（可选）
        self._deduplication_cache: Optional[OrderedDict[str, float]] = (
            OrderedDict() if config.enable_deduplication else None
        )

    async def put(self, context: Context) -> str:
        """放入消息"""
        if self._closed:
            raise RuntimeError("Queue is closed")

        if self._queue.full():
            self._stats.total_enqueued += 1  # 计入统计但拒绝
            raise RuntimeError("Queue is full")

        message_wrapper = MessageWrapper(
            message_id="",  # 将在__post_init__中生成
            context=context,
            timestamp=time.time()
        )

        # Expire old keys before checking duplicates. Otherwise, a repeated
        # message can remain suppressed indefinitely when no new unique message
        # arrives to trigger the periodic cleanup.
        if self._deduplication_cache is not None:
            self._cleanup_deduplication_cache()

        # 检查去重
        if self._should_deduplicate(message_wrapper):
            self.logger.debug(f"Message deduplicated: {message_wrapper.message_id}")
            return message_wrapper.message_id

        try:
            # put_nowait keeps the capacity check, deduplication check, enqueue,
            # and cache update atomic within this event loop. A rejected message
            # must remain retryable with the same upstream message ID.
            self._queue.put_nowait(message_wrapper)
        except asyncio.QueueFull:
            self._stats.total_enqueued += 1  # Count the rejected attempt as before.
            raise RuntimeError("Queue is full")

        self._stats.enqueue()
        self._remember_enqueued_message(message_wrapper)
        self.logger.debug(f"Message enqueued: {message_wrapper.message_id}")
        return message_wrapper.message_id

    async def get(self, timeout: Optional[float] = None) -> Optional[MessageWrapper]:
        """获取消息"""
        if self._closed and self._queue.empty():
            return None

        try:
            if timeout == 0:
                try:
                    wrapper = self._queue.get_nowait()
                except asyncio.QueueEmpty:
                    return None
            elif timeout is not None:
                wrapper = await asyncio.wait_for(self._queue.get(), timeout)
            else:
                wrapper = await self._queue.get()

            self._stats.dequeue()
            self.logger.debug(f"Message dequeued: {wrapper.message_id}")
            return wrapper

        except asyncio.TimeoutError:
            return None

    def size(self) -> int:
        """获取队列大小"""
        return self._queue.qsize()

    def is_empty(self) -> bool:
        """检查队列是否为空"""
        return self._queue.empty()

    def is_closed(self) -> bool:
        """Return whether no more messages may be enqueued."""
        return self._closed

    def get_stats(self) -> QueueStats:
        """获取统计信息"""
        stats = QueueStats(
            total_enqueued=self._stats.total_enqueued,
            total_dequeued=self._stats.total_dequeued,
            current_size=self.size(),
            last_activity=self._stats.last_activity
        )
        return stats

    def close(self):
        """关闭队列"""
        self._closed = True
        self.logger.info(f"Queue {self.name} closed")

    def _deduplication_key(self, wrapper: MessageWrapper) -> Optional[str]:
        """Build the stable key used to detect duplicate incoming messages."""
        if self._deduplication_cache is None:
            return None

        msg_id = _context_value(wrapper.context, "msg_id")
        if msg_id:
            dedup_key = f"mid:{msg_id}"
        else:
            from_uid = _context_value(wrapper.context, "from_uid")
            channel = ""
            ct = getattr(wrapper.context, "channel_type", None)
            if ct is not None:
                channel = getattr(ct, "value", str(ct))
            content_str = (
                str(wrapper.context.content)
                if wrapper.context.content is not None
                else ""
            )
            dedup_key = f"u:{channel}:{from_uid}:{content_str}"

        return hashlib.md5(dedup_key.encode("utf-8")).hexdigest()

    def _should_deduplicate(self, wrapper: MessageWrapper) -> bool:
        """Check the cache without reserving a key for an unaccepted message."""
        key_hash = self._deduplication_key(wrapper)
        return key_hash is not None and key_hash in self._deduplication_cache

    def _remember_enqueued_message(self, wrapper: MessageWrapper) -> None:
        """Remember a message only after the queue has accepted it."""
        key_hash = self._deduplication_key(wrapper)
        if key_hash is None:
            return
        self._deduplication_cache[key_hash] = time.monotonic()
        self._enforce_deduplication_capacity()

    def _cleanup_deduplication_cache(self):
        """Remove keys whose individual deduplication windows have elapsed."""
        if self._deduplication_cache is None:
            return

        now = time.monotonic()
        window = max(0.0, float(self.config.deduplication_window))
        expired = 0
        # Entries are inserted in timestamp order; remove only the expired
        # prefix so a recent message is never evicted with an older batch.
        while self._deduplication_cache:
            _, inserted_at = next(iter(self._deduplication_cache.items()))
            if now - inserted_at <= window:
                break
            self._deduplication_cache.popitem(last=False)
            expired += 1

        if expired:
            self.logger.debug(f"Deduplication cache expired {expired} old entries")
        self._enforce_deduplication_capacity()

    def _enforce_deduplication_capacity(self) -> None:
        """Keep the newest deduplication keys within the memory bound."""
        MAX_DEDUP_ENTRIES = 10000
        evicted = 0
        while len(self._deduplication_cache) > MAX_DEDUP_ENTRIES:
            self._deduplication_cache.popitem(last=False)
            evicted += 1
        if evicted:
            self.logger.debug(
                f"Deduplication cache evicted {evicted} oldest entries at capacity"
            )

    async def clear(self):
        """清空队列"""
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
            except asyncio.QueueEmpty:
                break
        self.logger.info(f"Queue {self.name} cleared")


class QueueManager:
    """队列管理器 - 简化版"""

    def __init__(self):
        self._queues: Dict[str, SimpleMessageQueue] = {}
        self.logger = get_logger("QueueManager")

    def get_or_create_queue(self, name: str, config: Optional[QueueConfig] = None) -> SimpleMessageQueue:
        """获取或创建队列"""
        if name not in self._queues:
            if config is None:
                config = QueueConfig()
            queue = SimpleMessageQueue(name, config)
            self._queues[name] = queue
            self.logger.debug(f"Created queue: {name}")
        return self._queues[name]

    def get_queue(self, name: str) -> Optional[SimpleMessageQueue]:
        """获取队列"""
        return self._queues.get(name)

    def remove_queue(self, name: str) -> Optional[SimpleMessageQueue]:
        """Remove a closed queue from this loop/account registry."""
        queue = self._queues.pop(name, None)
        if queue is not None:
            queue.close()
        return queue

    def recreate_queue(self, name: str, config: Optional[QueueConfig] = None) -> SimpleMessageQueue:
        """重新创建队列以绑定当前事件循环"""
        try:
            old = self._queues.get(name)
            if old:
                old.close()
                self._queues.pop(name, None)
        except Exception:
            pass
        if config is None:
            config = QueueConfig()
        queue = SimpleMessageQueue(name, config)
        self._queues[name] = queue
        self.logger.info(f"Recreated queue: {name}")
        return queue

    def list_queues(self) -> Dict[str, QueueStats]:
        """列出所有队列及其统计信息"""
        return {name: queue.get_stats() for name, queue in self._queues.items()}

    async def close_all(self):
        """关闭所有队列"""
        for queue in list(self._queues.values()):
            queue.close()
        self._queues.clear()
        self.logger.info("All queues closed")


# 全局队列管理器实例
queue_manager = QueueManager()

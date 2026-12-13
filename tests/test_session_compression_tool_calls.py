import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import AsyncMock

from Agent.CustomerAgent.custom.session_manager import SessionManager


def assistant_call(*call_ids):
    return SimpleNamespace(
        role="assistant",
        content=json.dumps({"content": "lookup", "tool_calls": [{"id": call_id} for call_id in call_ids]}),
        tool_call_id=None,
    )


def tool_result(call_id):
    return SimpleNamespace(role="tool", content="result", tool_call_id=call_id)


def message(role="user"):
    return SimpleNamespace(role=role, content="text", tool_call_id=None)


class SafeCompressionBoundaryTests(unittest.TestCase):
    def test_retains_assistant_request_when_tool_results_cross_boundary(self):
        messages = [message(), message(), assistant_call("call-1", "call-2"), tool_result("call-1"), tool_result("call-2"), message()]
        self.assertEqual(SessionManager._safe_retain_start(messages, 3), 2)

    def test_keeps_boundary_when_complete_tool_group_is_already_retained(self):
        messages = [message(), assistant_call("call-1"), tool_result("call-1"), message(), message()]
        self.assertEqual(SessionManager._safe_retain_start(messages, 1), 1)

    def test_does_not_move_boundary_for_unrelated_tool_results(self):
        messages = [assistant_call("call-1"), tool_result("other-call"), message(), message()]
        self.assertEqual(SessionManager._safe_retain_start(messages, 2), 2)

    def test_ignores_legacy_non_json_assistant_content(self):
        messages = [SimpleNamespace(role="assistant", content="plain reply", tool_call_id=None), tool_result("call-1"), message()]
        self.assertEqual(SessionManager._safe_retain_start(messages, 1), 1)

    def test_retains_request_when_earlier_result_would_be_summarized(self):
        # Defensive coverage for out-of-order legacy timestamps/rows.
        messages = [message(), tool_result("call-1"), assistant_call("call-1"), message()]
        self.assertEqual(SessionManager._safe_retain_start(messages, 2), 1)

    def test_keeps_all_results_when_multiple_result_rows_cross_boundary(self):
        messages = [
            message(),
            tool_result("call-1"),
            assistant_call("call-1", "call-2"),
            tool_result("call-2"),
            message(),
        ]
        self.assertEqual(SessionManager._safe_retain_start(messages, 3), 1)

    def test_boundary_expansion_reaches_a_stable_group_partition(self):
        messages = [
            assistant_call("call-1"),
            message(),
            assistant_call("call-2"),
            tool_result("call-1"),
            tool_result("call-2"),
            message(),
        ]
        self.assertEqual(SessionManager._safe_retain_start(messages, 4), 0)


class CompressionNoOpIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_full_tool_group_skips_summary_without_changing_history(self):
        with TemporaryDirectory() as directory:
            manager = SessionManager(
                str(Path(directory) / "sessions.db"), retain_count=2
            )
            try:
                session_id = "full-tool-group"
                calls = [
                    {"id": f"call-{index}"} for index in range(1, 4)
                ]
                self.assertTrue(manager.add_message(
                    session_id, "assistant",
                    json.dumps({"content": "lookup", "tool_calls": calls}),
                ))
                for call in calls:
                    self.assertTrue(manager.add_message(
                        session_id, "tool", "result", tool_call_id=call["id"]
                    ))

                before = manager.get_history(session_id)
                summarize = AsyncMock(return_value="summary")

                compressed = await manager.compress_history(session_id, summarize)

                self.assertFalse(compressed)
                summarize.assert_not_awaited()
                self.assertEqual(manager.get_history(session_id), before)
                self.assertEqual(manager.get_message_count(session_id), len(before))
                self.assertFalse(any(
                    item["role"] == "summary"
                    for item in manager.get_history(session_id)
                ))
            finally:
                manager.dispose()


class CompressionDatabaseLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_database_session_is_closed_while_summary_is_awaited(self):
        with TemporaryDirectory() as directory:
            manager = SessionManager(
                str(Path(directory) / "sessions.db"), retain_count=2
            )
            try:
                session_id = "session-release-before-llm"
                for index in range(5):
                    manager.add_message(session_id, "user", f"message-{index}")

                session_closed = unittest.mock.Mock(wraps=manager._session)
                # The snapshot helper must return plain data, not ORM instances.
                snapshot = await __import__("asyncio").to_thread(
                    manager._load_compression_snapshot, session_id
                )
                self.assertEqual(len(snapshot["ids"]), 3)
                self.assertTrue(all(
                    isinstance(item, dict) for item in snapshot["summary_input"]
                ))

                started = __import__("asyncio").Event()
                release = __import__("asyncio").Event()

                async def summarize(messages):
                    started.set()
                    await release.wait()
                    manager.add_message(session_id, "user", "arrived-during-summary")
                    return "summary"

                task = __import__("asyncio").create_task(
                    manager.compress_history(session_id, summarize)
                )
                await started.wait()
                # A separate DB operation must remain usable during LLM I/O.
                self.assertTrue(manager.add_message(
                    "other-session", "user", "database-remains-available"
                ))
                release.set()
                self.assertTrue(await task)

                history = manager.get_history(session_id)
                self.assertIn(
                    "arrived-during-summary",
                    [item["content"] for item in history],
                )
                self.assertEqual(
                    [item["role"] for item in history].count("summary"), 1
                )
            finally:
                manager.dispose()

    async def test_concurrent_compressions_are_serialized(self):
        with TemporaryDirectory() as directory:
            manager = SessionManager(
                str(Path(directory) / "sessions.db"), retain_count=2
            )
            try:
                session_id = "concurrent-compression"
                for index in range(6):
                    manager.add_message(session_id, "user", f"message-{index}")
                started = __import__("asyncio").Event()
                release = __import__("asyncio").Event()
                calls = []

                async def summarize(messages):
                    calls.append(messages)
                    if len(calls) == 1:
                        started.set()
                        await release.wait()
                    return "summary"

                first = __import__("asyncio").create_task(
                    manager.compress_history(session_id, summarize)
                )
                await started.wait()
                second = __import__("asyncio").create_task(
                    manager.compress_history(session_id, summarize)
                )
                release.set()
                results = await __import__("asyncio").gather(first, second)
                self.assertEqual(results.count(True), 1)
                self.assertLessEqual(len(calls), 2)
            finally:
                manager.dispose()


if __name__ == "__main__":
    unittest.main()

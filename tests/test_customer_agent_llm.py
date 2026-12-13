import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest import mock

from pydantic import BaseModel

from Agent.CustomerAgent.custom.customer_agent import CustomerAgent
from Agent.CustomerAgent.custom import customer_agent as customer_agent_module
from Agent.CustomerAgent.custom.agent_config import AgentConfig
from Agent.CustomerAgent.custom.tool_decorator import TOOL_REGISTRY, agent_tool
from Agent.CustomerAgent.custom.tool_executor import ToolExecutor
from Agent.CustomerAgent.custom.llm_client import LLMResponse
from Agent.CustomerAgent.custom.session_manager import SessionManager
from Agent.CustomerAgent.custom.tool_decorator import get_tools_for_llm
from utils.llm_provider import LLMProfile, LLMProvider
from utils.llm_transport import NormalizedFunction, NormalizedToolCall


class _LookupParams(BaseModel):
    value: str


class CustomerAgentRuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def test_initialization_passes_one_validated_profile_snapshot_to_client(self):
        profile_config = AgentConfig(
            provider="deepseek",
            model_name="deepseek-chat",
            api_key="key",
            api_base="",
        )

        class FakeClient:
            instances = []

            def __init__(self, **kwargs):
                self.profile = kwargs["profile"]
                self.tools = []
                self.initialized = False
                FakeClient.instances.append(self)

            async def initialize(self):
                self.initialized = True

            async def close(self):
                pass

        fake_session = mock.Mock()
        with mock.patch.object(
            customer_agent_module.AgentConfig,
            "load_from_config",
            return_value=profile_config,
        ), mock.patch.object(customer_agent_module, "LLMClient", FakeClient), mock.patch.object(
            customer_agent_module, "SessionManager", return_value=fake_session
        ), mock.patch.object(customer_agent_module, "get_tools_for_llm", return_value=[]):
            agent = CustomerAgent()
            self.assertTrue(await agent.initialize_async())
            self.assertTrue(FakeClient.instances[0].initialized)
            self.assertEqual(agent._active_profile.provider, LLMProvider.DEEPSEEK)
            self.assertIs(agent._active_profile, FakeClient.instances[0].profile)
            await agent.close()

    async def test_multi_round_tool_loop_preserves_transcript_and_profile_snapshot(self):
        tool_name = "__test_customer_agent_lookup__"

        @agent_tool(
            name=tool_name,
            description="test lookup",
            param_model=_LookupParams,
        )
        def lookup(params: _LookupParams) -> str:
            return f"lookup:{params.value}"

        first_call = NormalizedToolCall(
            id="call-1",
            function=NormalizedFunction("__test_customer_agent_lookup__", '{"value":"x"}'),
        )

        class FakeClient:
            def __init__(self):
                self.calls = []
                self.responses = [
                    LLMResponse("checking", [first_call], object(), {}),
                    LLMResponse("final answer", [], object(), {}),
                ]

            async def chat(self, messages, **kwargs):
                self.calls.append((messages, kwargs))
                return self.responses.pop(0)

        with TemporaryDirectory() as directory:
            session = SessionManager(str(Path(directory) / "session.db"))
            try:
                agent = object.__new__(CustomerAgent)
                agent._config = SimpleNamespace(max_loops=3)
                agent._llm_client = FakeClient()
                agent._tool_executor = ToolExecutor()
                agent._session_manager = session
                profile = LLMProfile(
                    provider=LLMProvider.DEEPSEEK,
                    model_name="deepseek-chat",
                    api_key="key",
                )
                agent._active_profile = profile
                messages = [{"role": "user", "content": "please lookup"}]

                result = await agent._run_agent_loop(
                    messages,
                    {},
                    session_id="session-1",
                )

                self.assertEqual(result, "final answer")
                self.assertEqual(messages[1]["tool_calls"][0]["id"], "call-1")
                self.assertEqual(messages[2]["tool_call_id"], "call-1")
                self.assertEqual(messages[2]["content"], "lookup:x")
                self.assertEqual(len(agent._llm_client.calls), 2)
                self.assertTrue(agent._llm_client.calls[0][1].get("tool_choice"))
                history = session.get_history("session-1")
                self.assertEqual(
                    json.loads(history[0]["content"])["tool_calls"][0]["id"],
                    "call-1",
                )
                self.assertEqual(history[1]["tool_call_id"], "call-1")
            finally:
                session.dispose()
                TOOL_REGISTRY.pop(tool_name, None)

    async def test_summary_operation_explicitly_disables_tools(self):
        calls = []

        class FakeClient:
            async def chat(self, messages, **kwargs):
                calls.append(kwargs)
                return LLMResponse("summary", [], object(), {})

        class FakeSession:
            async def compress_history(self, session_id, callback):
                await callback([{"role": "user", "content": "history"}])

        agent = object.__new__(CustomerAgent)
        agent._llm_client = FakeClient()
        agent._session_manager = FakeSession()
        await agent._compress_with_llm("session-1")
        self.assertEqual(calls[0]["tool_choice"], "none")
        self.assertFalse(calls[0]["use_tools"])


    async def test_summary_failure_preserves_original_history(self):
        class FailingClient:
            async def chat(self, messages, **kwargs):
                raise RuntimeError("summary provider unavailable")

        with TemporaryDirectory() as directory:
            session = SessionManager(
                str(Path(directory) / "session.db"), retain_count=1
            )
            try:
                for index in range(4):
                    self.assertTrue(session.add_message(
                        "session-1", "user", f"message-{index}"
                    ))
                before = session.get_history("session-1")

                agent = object.__new__(CustomerAgent)
                agent._llm_client = FailingClient()
                agent._session_manager = session

                await agent._compress_with_llm("session-1")

                self.assertEqual(session.get_history("session-1"), before)
                self.assertEqual(session.get_message_count("session-1"), 4)
            finally:
                session.dispose()


    async def test_record_context_serializes_concurrent_writes_for_one_conversation(self):
        import threading
        import time

        class TrackingSession:
            def __init__(self):
                self.active = 0
                self.max_active = 0
                self.guard = threading.Lock()
                self.messages = []

            def add_message(self, **kwargs):
                with self.guard:
                    self.active += 1
                    self.max_active = max(self.max_active, self.active)
                try:
                    time.sleep(0.03)
                    self.messages.append(kwargs)
                    return True
                finally:
                    with self.guard:
                        self.active -= 1

        agent = object.__new__(CustomerAgent)
        agent._is_initialized = True
        agent._conversation_locks = {}
        agent._session_manager = TrackingSession()
        contexts = [
            customer_agent_module.Context.create_pinduoduo_context(
                content=f"merchant message {index}",
                from_uid="merchant-1",
                to_uid="customer-1",
                shop_id="shop-1",
                user_id="account-1",
                origin="merchant",
            )
            for index in range(2)
        ]

        results = await asyncio.gather(
            *(agent.record_context(context) for context in contexts)
        )

        self.assertEqual(results, [True, True])
        self.assertEqual(agent._session_manager.max_active, 1)
        self.assertEqual(len(agent._session_manager.messages), 2)
        self.assertEqual(
            {message["session_id"] for message in agent._session_manager.messages},
            {agent._conversation_session_id(contexts[0])},
        )


    async def test_record_context_waits_for_active_buyer_reply_on_same_conversation(self):
        class TrackingSession:
            def __init__(self):
                self.messages = []

            def add_message(self, **kwargs):
                self.messages.append(kwargs)
                return True

        agent = object.__new__(CustomerAgent)
        agent._is_initialized = True
        agent._conversation_locks = {}
        agent._session_manager = TrackingSession()
        reply_started = asyncio.Event()
        release_reply = asyncio.Event()

        async def active_reply(query, context, session_id):
            reply_started.set()
            await release_reply.wait()
            return "reply complete"

        agent._async_reply_unlocked = active_reply
        buyer_context = customer_agent_module.Context.create_pinduoduo_context(
            content="buyer question",
            from_uid="customer-1",
            to_uid="merchant-1",
            shop_id="shop-1",
            user_id="account-1",
            origin="buyer",
        )
        merchant_context = customer_agent_module.Context.create_pinduoduo_context(
            content="merchant product card",
            from_uid="merchant-1",
            to_uid="customer-1",
            shop_id="shop-1",
            user_id="account-1",
            origin="merchant",
        )

        reply_task = asyncio.create_task(agent.async_reply("buyer question", buyer_context))
        await asyncio.wait_for(reply_started.wait(), timeout=1)
        context_task = asyncio.create_task(agent.record_context(merchant_context))
        await asyncio.sleep(0)

        self.assertFalse(context_task.done())
        self.assertEqual(agent._session_manager.messages, [])

        release_reply.set()
        reply_result, context_result = await asyncio.gather(reply_task, context_task)

        self.assertEqual(reply_result, "reply complete")
        self.assertTrue(context_result)
        self.assertEqual(len(agent._session_manager.messages), 1)
        self.assertEqual(
            agent._session_manager.messages[0]["session_id"],
            agent._session_id(buyer_context, "buyer question"),
        )


    async def test_conversation_lock_registry_reclaims_idle_entries(self):
        class TrackingSession:
            def add_message(self, **kwargs):
                return True

        agent = object.__new__(CustomerAgent)
        agent._is_initialized = True
        agent._conversation_locks = {}
        agent._session_manager = TrackingSession()

        for index in range(100):
            context = customer_agent_module.Context.create_pinduoduo_context(
                content=f"merchant message {index}",
                from_uid="merchant-1",
                to_uid=f"customer-{index}",
                shop_id="shop-1",
                user_id="account-1",
                origin="merchant",
            )
            self.assertTrue(await agent.record_context(context))

        self.assertEqual(agent._conversation_locks, {})

    async def test_cancelled_waiter_keeps_shared_lock_until_holder_exits(self):
        agent = object.__new__(CustomerAgent)
        agent._conversation_locks = {}
        holder_started = asyncio.Event()
        release_holder = asyncio.Event()

        async def hold_lock():
            async with agent._conversation_lock("conversation-1"):
                holder_started.set()
                await release_holder.wait()

        holder = asyncio.create_task(hold_lock())
        await asyncio.wait_for(holder_started.wait(), timeout=1)
        entry = agent._conversation_locks["conversation-1"]

        async def wait_for_lock():
            async with agent._conversation_lock("conversation-1"):
                return None

        waiter = asyncio.create_task(wait_for_lock())
        await asyncio.sleep(0)
        self.assertIs(agent._conversation_locks["conversation-1"], entry)
        self.assertEqual(entry.users, 2)

        waiter.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await waiter

        self.assertIs(agent._conversation_locks["conversation-1"], entry)
        self.assertEqual(entry.users, 1)

        release_holder.set()
        await holder
        self.assertEqual(agent._conversation_locks, {})

    async def test_initialization_failure_closes_partially_created_resources(self):
        profile_config = AgentConfig(
            provider="deepseek", model_name="deepseek-chat", api_key="test-key", api_base=""
        )

        class FakeClient:
            instances = []
            def __init__(self, **kwargs):
                self.tools = []
                self.closed = False
                FakeClient.instances.append(self)
            async def initialize(self):
                return None
            async def close(self):
                self.closed = True

        fake_session = mock.Mock()
        with mock.patch.object(
            customer_agent_module.AgentConfig, "load_from_config", return_value=profile_config
        ), mock.patch.object(
            customer_agent_module, "LLMClient", FakeClient
        ), mock.patch.object(
            customer_agent_module, "SessionManager", return_value=fake_session
        ), mock.patch.object(
            customer_agent_module, "get_tools_for_llm", side_effect=RuntimeError("tool registry failed")
        ):
            agent = CustomerAgent()
            self.assertFalse(await agent.initialize_async())

        self.assertTrue(FakeClient.instances[0].closed)
        fake_session.dispose.assert_called_once_with()
        self.assertIsNone(agent._llm_client)
        self.assertIsNone(agent._session_manager)
        self.assertFalse(agent._is_initialized)


if __name__ == "__main__":
    unittest.main()

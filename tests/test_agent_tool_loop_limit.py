import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from Agent.CustomerAgent.custom.customer_agent import CustomerAgent


class AgentToolLoopLimitRegressionTests(unittest.IsolatedAsyncioTestCase):
    async def test_only_executed_tool_calls_are_persisted_before_loop_limit(self):
        agent = object.__new__(CustomerAgent)
        agent._config = SimpleNamespace(max_loops=2)
        agent._session_manager = MagicMock()
        agent._tool_executor = MagicMock()

        first_tool_call = SimpleNamespace(
            id="call-executed",
            function=SimpleNamespace(name="lookup", arguments="{}"),
        )
        final_unexecuted_tool_call = SimpleNamespace(
            id="call-not-executed",
            function=SimpleNamespace(name="lookup", arguments="{}"),
        )
        first_response = SimpleNamespace(
            has_tool_calls=True,
            content="First lookup",
            tool_calls=[first_tool_call],
        )
        limit_response = SimpleNamespace(
            has_tool_calls=True,
            content="Another lookup requested",
            tool_calls=[final_unexecuted_tool_call],
        )
        final_response = SimpleNamespace(
            has_tool_calls=False,
            content="Final answer",
            tool_calls=[],
        )

        tool_result = SimpleNamespace(
            to_dict=lambda: {
                "role": "tool",
                "tool_call_id": "call-executed",
                "content": "Lookup result",
            },
            tool_call_id="call-executed",
            content="Lookup result",
        )
        agent._tool_executor.execute_parallel = AsyncMock(
            return_value=[tool_result]
        )
        agent._chat_with_vision_fallback = AsyncMock(
            side_effect=[first_response, limit_response, final_response]
        )

        messages = []
        result = await agent._run_agent_loop(
            messages, {}, session_id="session-1"
        )

        self.assertEqual(result, "Final answer")
        agent._tool_executor.execute_parallel.assert_awaited_once_with(
            [first_tool_call], {}
        )
        self.assertEqual(
            [message.get("role") for message in messages],
            ["assistant", "tool", "user"],
        )
        persisted_messages = [
            call.kwargs for call in agent._session_manager.add_message.call_args_list
        ]
        self.assertEqual(
            [message["role"] for message in persisted_messages],
            ["assistant", "tool"],
        )
        self.assertIn("call-executed", persisted_messages[0]["content"])
        self.assertEqual(
            persisted_messages[1]["tool_call_id"], "call-executed"
        )
        self.assertNotIn(
            "call-not-executed",
            repr(messages) + repr(persisted_messages),
        )


if __name__ == "__main__":
    unittest.main()

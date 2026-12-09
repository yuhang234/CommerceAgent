import json
import unittest
from types import SimpleNamespace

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


if __name__ == "__main__":
    unittest.main()

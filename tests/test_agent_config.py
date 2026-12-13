import unittest
from unittest.mock import PropertyMock, patch

from Agent.CustomerAgent.custom.agent_config import AgentConfig


class AgentConfigValidationTests(unittest.TestCase):
    def test_max_loops_must_be_a_positive_integer(self):
        for value in (0, -1, True, 1.5, 0.0, None, "2"):
            with self.subTest(max_loops=value):
                config = AgentConfig(max_loops=value)
                with patch.object(
                    AgentConfig,
                    "profile",
                    new_callable=PropertyMock,
                ) as profile:
                    self.assertFalse(config.validate())
                    profile.assert_not_called()

    def test_positive_integer_max_loops_is_accepted(self):
        config = AgentConfig(max_loops=2)
        with patch.object(
            AgentConfig,
            "profile",
            new_callable=PropertyMock,
            return_value=object(),
        ) as profile:
            self.assertTrue(config.validate())
            profile.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()

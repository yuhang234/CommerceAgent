import unittest
from unittest import mock

from Agent.CustomerAgent.custom.agent_config import AgentConfig
from Agent.CustomerAgent.custom import customer_agent as customer_agent_module
from Agent.CustomerAgent.custom.customer_agent import CustomerAgent


class CustomerAgentConstructorConfigTests(unittest.IsolatedAsyncioTestCase):
    async def test_constructor_runtime_options_override_global_runtime_defaults(self):
        loaded_config = AgentConfig(
            db_path="global.db",
            token_window=100,
            compress_ratio=0.5,
            retain_count=3,
            max_loops=2,
            temperature=0.8,
            provider="deepseek",
            model_name="deepseek-chat",
            api_key="test-key",
        )

        class FakeClient:
            def __init__(self, **kwargs):
                self.tools = []

            async def initialize(self):
                pass

            async def close(self):
                pass

        session = mock.Mock()
        with mock.patch.object(
            customer_agent_module.AgentConfig,
            "load_from_config",
            return_value=loaded_config,
        ), mock.patch.object(
            customer_agent_module, "LLMClient", FakeClient
        ), mock.patch.object(
            customer_agent_module, "SessionManager", return_value=session
        ) as session_manager, mock.patch.object(
            customer_agent_module, "get_tools_for_llm", return_value=[]
        ):
            agent = CustomerAgent(
                db_path="constructor.db",
                token_window=4096,
                compress_ratio=0.6,
                retain_count=8,
                max_loops=4,
                temperature=0.2,
            )
            self.assertTrue(await agent.initialize_async())

            session_manager.assert_called_once_with(
                db_path="constructor.db",
                token_window=4096,
                compress_ratio=0.6,
                retain_count=8,
                model_name="deepseek-chat",
            )
            self.assertEqual(agent._config.max_loops, 4)
            self.assertEqual(agent._config.temperature, 0.2)
            await agent.close()

    async def test_global_database_path_is_used_when_constructor_omits_it(self):
        loaded_config = AgentConfig(
            db_path="global.db",
            token_window=8192,
            compress_ratio=0.4,
            retain_count=6,
            max_loops=7,
            temperature=0.9,
            provider="deepseek",
            model_name="deepseek-chat",
            api_key="test-key",
        )

        class FakeClient:
            def __init__(self, **kwargs):
                self.tools = []

            async def initialize(self):
                pass

            async def close(self):
                pass

        session = mock.Mock()
        with mock.patch.object(
            customer_agent_module.AgentConfig,
            "load_from_config",
            return_value=loaded_config,
        ), mock.patch.object(
            customer_agent_module, "LLMClient", FakeClient
        ), mock.patch.object(
            customer_agent_module, "SessionManager", return_value=session
        ) as session_manager, mock.patch.object(
            customer_agent_module, "get_tools_for_llm", return_value=[]
        ):
            agent = CustomerAgent()
            self.assertTrue(await agent.initialize_async())
            self.assertEqual(
                session_manager.call_args.kwargs,
                {
                    "db_path": "global.db",
                    "token_window": 8192,
                    "compress_ratio": 0.4,
                    "retain_count": 6,
                    "model_name": "deepseek-chat",
                },
            )
            self.assertEqual(agent._config.max_loops, 7)
            self.assertEqual(agent._config.temperature, 0.9)
            await agent.close()

    async def test_agent_config_defaults_are_used_when_no_runtime_options_are_supplied(self):
        loaded_config = AgentConfig(
            db_path="global.db",
            provider="deepseek",
            model_name="deepseek-chat",
            api_key="test-key",
        )

        class FakeClient:
            def __init__(self, **kwargs):
                self.tools = []

            async def initialize(self):
                pass

            async def close(self):
                pass

        session = mock.Mock()
        with mock.patch.object(
            customer_agent_module.AgentConfig,
            "load_from_config",
            return_value=loaded_config,
        ), mock.patch.object(
            customer_agent_module, "LLMClient", FakeClient
        ), mock.patch.object(
            customer_agent_module, "SessionManager", return_value=session
        ) as session_manager, mock.patch.object(
            customer_agent_module, "get_tools_for_llm", return_value=[]
        ):
            agent = CustomerAgent()
            self.assertTrue(await agent.initialize_async())

            session_manager.assert_called_once_with(
                db_path="global.db",
                token_window=AgentConfig().token_window,
                compress_ratio=AgentConfig().compress_ratio,
                retain_count=AgentConfig().retain_count,
                model_name="deepseek-chat",
            )
            self.assertEqual(agent._config.max_loops, AgentConfig().max_loops)
            self.assertEqual(agent._config.temperature, AgentConfig().temperature)
            await agent.close()


if __name__ == "__main__":
    unittest.main()

import unittest
from pathlib import Path

from AgentLogic.AgentVars import AgentVars
from AgentLogic.agent import Agent


class AgentTests(unittest.TestCase):
    data:AgentVars
    def setUp(self) -> None:
        data = AgentVars(
            api_key="none",
            provider="openai compactible",
            base_url="http://127.0.0.1:9931",
            model="gemma-4-E2B-it-Q4_K_S.gguf"
        )
        self.data = data
    def test_data_accessibility(self):
            data = self.data
            self.assertTrue(Path(data.db_location).parent.exists())

    def test_list_sessions(self):
        agent = Agent(data=self.data)
        sessions = agent.list_sessions()
        print(sessions)
        self.assertTrue(sessions , "Note: for this test to pass db file must exist at Achill/data/Achill.db")
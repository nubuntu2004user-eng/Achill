
import unittest
from pathlib import Path

from AgentLogic.AgentVars import AgentVars
from AgentLogic.ConfigPersistence import load_config, write_config
from AgentLogic.agent import Agent


class AgentTests(unittest.TestCase):
    data:AgentVars
    def setUp(self) -> None:
        data = AgentVars(
            api_key="none",
            provider="ollama",
            base_url="http://127.0.0.1:11434",
            model="gemma4:e2b",
            system_prompt="You are a helpfull assistant"
        )
        self.data = data
    def test_data_accessibility(self):
            data = self.data
            self.assertTrue(Path(data.db_location).parent.exists())

    def test_list_sessions(self):
        agent = Agent(data=self.data)
        sessions = agent.list_sessions()
        self.assertTrue(sessions , "Note: for this test to pass db file must exist at Achill/data/Achill.db")

    def test_persistence(self):
        result_code = write_config(self.data.root_dir , self.data)
        self.assertTrue(result_code == "Wrote successfully")
        result = load_config(self.data.root_dir)
        passed: bool = False
        if (
        self.data.model == result.model and
        self.data.provider == result.provider and
        self.data.base_url == result.base_url and
        self.data.api_key == result.api_key
        ): passed = True

        self.assertTrue(passed , "Note: for this test to pass config file must exist at Achill/data/config.json")
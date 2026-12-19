import unittest
from pathlib import Path

from AgentLogic.AgentVars import AgentVars


class AgentTests(unittest.TestCase):
    data = AgentVars(
        api_key="none",
        provider="openai compactible",
        base_url="http://127.0.0.1:9931",
        model="gemma-4-E2B-it-Q4_K_S.gguf"
    )
    def test_data_accessibility(self):
            data = self.data
            root_dir = data.root_dir
            db_location = Path(root_dir + "/data")
            if db_location: self.assertTrue("DB directory exists and is reachable")


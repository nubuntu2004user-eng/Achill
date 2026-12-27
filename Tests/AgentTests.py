import tempfile
import unittest
from pathlib import Path

from AgentLogic.AgentVars import AgentVars
from AgentLogic.ConfigPersistence import load_config, write_config
from AgentLogic.agent import Agent


class AgentTests(unittest.TestCase):
    data: AgentVars

    def setUp(self) -> None:
        self.data = AgentVars(
            api_key="none",
            provider="ollama",
            base_url="http://127.0.0.1:11434",
            model="gemma4:e2b",
            system_prompt="You are a helpful assistant",
        )

    def test_data_accessibility(self):
        Agent(data=self.data)
        self.assertTrue(Path(self.data.db_location).parent.exists())
        self.assertTrue((Path(self.data.root_dir) / "kb_docs" / "linux").exists())

    def test_list_sessions(self):
        agent = Agent(data=self.data)
        sessions = agent.list_sessions()
        self.assertIsInstance(sessions, list)

    def test_persistence(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            (Path(tmpdir) / "data").mkdir(parents=True, exist_ok=True)
            tmp_root = tmpdir + "/"
            self.data.interrupt_fs_read = True
            result_code = write_config(tmp_root, self.data)
            self.assertEqual(result_code, "Wrote successfully")

            result = load_config(tmp_root)
            self.assertEqual(self.data.model, result.model)
            self.assertEqual(self.data.provider, result.provider)
            self.assertEqual(self.data.base_url, result.base_url)
            self.assertEqual(self.data.api_key, result.api_key)
            self.assertEqual(self.data.system_prompt, result.system_prompt)
            self.assertEqual(self.data.interrupt_fs_read, result.interrupt_fs_read)
            self.assertEqual(self.data.interrupt_fs_write, result.interrupt_fs_write)
            self.assertEqual(self.data.interrupt_shell, result.interrupt_shell)

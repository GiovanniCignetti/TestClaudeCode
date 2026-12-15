import unittest
from unittest.mock import patch

from agents.base import BaseAgent


class BackendTests(unittest.TestCase):
    def agent(self, backend):
        return BaseAgent(name="test", system_prompt="test", backend=backend)

    def test_invalid_override(self):
        for value in ("", "locla"):
            with self.assertRaises(ValueError):
                self.agent(value)

    @patch("agents.base.httpx.post")
    def test_local(self, post):
        agent = self.agent(" LOCAL ")
        self.assertEqual(agent.backend, "local")
        payload = post.return_value.json
        payload.return_value = {"choices": [{"message": {"content": " ok "}}]}
        self.assertEqual(agent.run("test"), "ok")
        for value in ({}, {"choices": []}, {"choices": [{"message": {"content": None}}]}):
            payload.return_value = value
            with self.assertRaises(RuntimeError):
                agent.run("test")
        payload.side_effect = ValueError()
        with self.assertRaises(RuntimeError):
            agent.run("test")

"""离线验证日常流程。只对临时目录写入虚构配置，不启动游戏。"""
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
import main as agent


class DailyTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_period(self):
        path = self.root / "calendar.json"
        now = datetime.datetime(2026, 1, 2, 15, tzinfo=agent._CN)
        event = dict(name="破碎防线·暗域 第12期", start="2026-01-01",
                     end="2026-01-02", precision="day")
        self.assertIsNone(agent._calendar_period(path, now))
        path.write_text(json.dumps({"items": [event]}), encoding="utf8")
        self.assertEqual(agent._calendar_period(path, now), 12)
        self.assertIsNone(agent._calendar_period(path, now + datetime.timedelta(days=1)))
        path.write_text("{", encoding="utf8")
        self.assertIsNone(agent._calendar_period(path, now))

    def test_schedule(self):
        monday = datetime.date(2026, 6, 1)
        self.assertEqual(agent._schedule_key("exchange", monday), "2026-06")
        self.assertEqual(agent._schedule_key("claim", monday), "2026-06-01")
        self.assertIsNone(agent._schedule_key("exchange", monday.replace(day=8)))
        self.assertIsNone(agent._schedule_key("claim", monday.replace(day=2)))

    def test_completion_and_instance_isolation(self):
        path = self.root / "state.json"
        argv = SimpleNamespace(custom_action_param=json.dumps({"state_file": str(path)}))
        gate = agent.AnyuPeriodGate()
        with patch.object(agent, "_anyu_instance_key", return_value="a") as key, \
                patch.object(agent, "_anyu_read_period", return_value=(12, "")) as read:
            self.assertTrue(gate.run(None, argv))
            self.assertTrue(gate.run(None, argv))  # 上次中途退出
            self.assertTrue(agent.AnyuMarkPeriod().run(None, argv))
            self.assertFalse(gate.run(None, argv))
            read.return_value = (13, "")
            self.assertTrue(gate.run(None, argv))
            key.return_value = "b"
            read.return_value = (12, "")
            self.assertTrue(gate.run(None, argv))
            read.return_value = (None, "")
            self.assertFalse(gate.run(None, argv))

    def tool(self, script, *args, success=True):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "tools" / script), "--config-dir",
             str(self.root / "config"), *args], capture_output=True,
            env={**os.environ, "PYTHONIOENCODING": "utf8", "SystemRoot": str(self.root)})
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result.stdout

    def test_finite_queue(self):
        config = self.root / "config"
        inst = config / "instances"
        inst.mkdir(parents=True)
        (config / "config.json").write_text("{}", encoding="utf8")
        default = inst / "default.json"
        items = [{"name": name, "entry": name} for name in ("邮箱", "CustomProgramAction")]
        default.write_text(json.dumps({"Resource": "官服", "TaskItems": items}), encoding="utf8")
        numbers = ["1" + ch * 10 for ch in "23"]
        gen = "gen-account-instances.py"
        self.tool(gen, "--accounts", *numbers, "--check")
        self.assertFalse((inst / "acc2.json").exists())
        self.assertNotIn(numbers[0].encode(), self.tool(gen, "--accounts", *numbers))

        def entries(path):
            return [t["entry"] for t in json.loads(path.read_text(encoding="utf8"))["TaskItems"]]

        self.assertEqual(entries(default), ["切换账号", "CountdownAction", "邮箱", "SwitchInstanceAction"])
        last = inst / "acc2.json"
        self.assertEqual(entries(last), ["切换账号", "CountdownAction", "邮箱"])
        console = self.root / "ldconsole.exe"
        console.touch()
        args = ["add-close-emulator-task.py", "--window", "scoped", "--console", str(console),
                "--index", "2", "--instances"]
        self.tool(*args, "default", "--check", success=False)
        self.tool(*args, "acc2")
        self.assertEqual(entries(last)[-1], "CustomProgramAction")
        self.assertNotIn("taskkill", last.read_text(encoding="utf8"))


if __name__ == "__main__":
    unittest.main()

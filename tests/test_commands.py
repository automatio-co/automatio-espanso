"""Runs the commands of package.yml exactly as Espanso does on this system, against a stand-in API."""
import json, os, shutil, socket, subprocess, sys, tempfile, time, unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
MATCHES = {match["trigger"]: match for match in yaml.safe_load((ROOT / "package" / "package.yml").read_text(encoding="utf-8"))["matches"]}
SHELLS = [["powershell", "-Command"], ["pwsh", "-Command"]] if os.name == "nt" else [[name, "-c"] for name in ("bash", "sh", "zsh") if shutil.which(name)]


class Commands(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = Path(tempfile.mkdtemp())
        shutil.copytree(ROOT / "package", cls.work / "config" / "match" / "packages" / "automatio")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            cls.port = probe.getsockname()[1]
        cls.log = cls.work / "calls.log"
        script = cls.work / "config" / "match" / "packages" / "automatio" / "automatio.py"
        text = script.read_text(encoding="utf-8")
        assert text.count('"https://automatio.ai/api/v1"') == 1
        script.write_text(text.replace("https://automatio.ai/api/v1", f"http://127.0.0.1:{cls.port}/api/v1"), encoding="utf-8")
        cls.api = subprocess.Popen([sys.executable, str(ROOT / "tests" / "mock.py"), str(cls.port), str(cls.log)])
        for _ in range(50):
            with socket.socket() as probe:
                if probe.connect_ex(("127.0.0.1", cls.port)) == 0:
                    break
            time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.api.terminate()

    def run_all(self, trigger, key="test-key", **fields):
        """The output in every shell; `key` is saved before."""
        outputs = []
        for number, shell in enumerate(SHELLS):
            home = self.work / f"home{number}"
            if key:
                (home / "automatio-espanso").mkdir(parents=True, exist_ok=True)
                (home / "automatio-espanso" / "api-key").write_text(key)
            command = MATCHES[trigger]["vars"][-1]["params"]["cmd"]
            env = {**os.environ, "CONFIG": str(self.work / "config"), "APPDATA": str(home), "XDG_CONFIG_HOME": str(home),
                   "AUTOMATIO_API_URL": "http://127.0.0.1:1", **{"ESPANSO_WEB_" + name.upper(): value for name, value in fields.items()}}
            done = subprocess.run([*shell, command], env=env, capture_output=True)
            self.assertEqual(done.returncode, 0, (shell, done.stdout, done.stderr))
            outputs.append(done.stdout.decode("utf-8").replace("\r\n", "\n").strip())
        self.assertEqual(len(set(outputs)), 1, outputs)
        return outputs[0]

    def test_search_types_five_pages(self):
        lines = self.run_all(":websearch", query='say "hi" $(whoami) `whoami` ünï').splitlines()
        self.assertEqual(len(lines), 5)
        self.assertEqual(lines[0], '- Result 1 for say "hi" $(whoami) `whoami` ünï: https://example.com/1')

    def test_read_types_the_page_and_completes_the_address(self):
        self.assertIn("Text of the page.", self.run_all(":webread", url="example.com"))
        self.assertIn(["POST", "/api/v1/tools/web_read_url", {"url": "https://example.com"}], [json.loads(line) for line in self.log.read_text().splitlines()])

    def test_ask_and_answer(self):
        typed = self.run_all(":webask", question="What is the capital of France?")
        self.assertIn("Paris is the capital", typed)
        self.assertNotIn("I have the facts", typed)
        self.assertIn("Paris is the capital", self.run_all(":webanswer"))
        self.assertIn("the agent has a question for you", self.run_all(":webask", question="please ask"))
        self.assertIn("the task failed", self.run_all(":webask", question="please fail"))

    def test_problems_are_told(self):
        self.assertEqual(self.run_all(":websearch", query=" "), "[Automatio: nothing was typed in the form.]")
        self.assertIn("This API key is not valid", self.run_all(":websearch", key="wrong", query="x"))
        self.assertIn("Add credits at", self.run_all(":websearch", key="poor-key", query="x"))

    def test_the_key_is_checked_and_saved(self):
        for file in self.work.glob("home*/automatio-espanso/api-key"):
            file.unlink()
        self.assertIn(":webkey", self.run_all(":websearch", key=None, query="x"))
        self.assertIn("not valid", self.run_all(":webkey", key=None, KEY="wrong"))
        self.assertIn("the key is saved", self.run_all(":webkey", key=None, KEY=" test-key "))
        for file in self.work.glob("home*/automatio-espanso/api-key"):
            self.assertEqual(file.read_text(), "test-key")
            if os.name != "nt":
                self.assertEqual(file.stat().st_mode & 0o777, 0o600)

    def test_a_long_task_is_picked_up_later(self):
        sys.path.insert(0, str(ROOT / "package"))
        import automatio
        os.environ.update(XDG_CONFIG_HOME=str(self.work / "slow"), APPDATA=str(self.work / "slow"), ESPANSO_WEB_QUESTION="still working")
        automatio.API, automatio.END = f"http://127.0.0.1:{self.port}/api/v1", time.monotonic() + 10
        automatio.save("api-key", "test-key")
        self.assertIn(":webanswer", automatio.ask())
        self.assertIn(":webanswer", automatio.answer())


if __name__ == "__main__":
    unittest.main(verbosity=2)

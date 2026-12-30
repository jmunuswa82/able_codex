import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from able_codex.core import Check, inventory, load_checks, resolve_file, run_command, scan, verify, write_report
from able_codex.agents import advise, build_prompt
from able_codex.cli import main
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        (self.root / "code.py").write_text("print('hello')\n", encoding="utf-8")

    def test_inventory_excludes(self):
        (self.root / ".env").write_text("private", encoding="utf-8")
        (self.root / ".git").mkdir()
        (self.root / ".git" / "config").write_text("private", encoding="utf-8")
        rows, truncated = inventory(self.root)
        self.assertEqual([x["path"] for x in rows], ["code.py"])
        self.assertFalse(truncated)

    def test_inventory_limit(self):
        (self.root / "second.py").touch()
        self.assertTrue(inventory(self.root, 1)[1])

    def test_path_traversal(self):
        for path in ("../other", "/outside", ".env", ".git/config", "secret.txt"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                resolve_file(self.root, path)

    def test_symlink_rejected(self):
        try:
            (self.root / "link.py").symlink_to(self.root / "code.py")
        except OSError:
            self.skipTest("Symlink unsupported")
        with self.assertRaises(ValueError):
            resolve_file(self.root, "link.py")
        self.assertNotIn("link.py", [x["path"] for x in inventory(self.root)[0]])

    def test_large_file_rejected(self):
        (self.root / "huge.py").write_bytes(b"x" * (128 * 1024 + 1))
        with self.assertRaises(ValueError):
            resolve_file(self.root, "huge.py")

    def test_scan_reports_rule_not_value(self):
        fake = "x" * 20
        (self.root / "bad.py").write_text("api_key = " + repr(fake), encoding="utf-8")
        result = scan(self.root)
        self.assertEqual(result["findings"][0]["path"], "bad.py")
        self.assertNotIn(fake, json.dumps(result))

    def test_scan_clean(self):
        self.assertEqual(scan(self.root)["findings"], [])

    def test_load_checks_and_python_resolution(self):
        path = self.root / "able.toml"
        path.write_text('[[checks]]\nname="unit"\ncommand=["{python}", "-V"]\n', encoding="utf-8")
        self.assertEqual(load_checks(path)[0].command[0], sys.executable)

    def test_config_empty_or_invalid(self):
        path = self.root / "able.toml"
        for config in ("", '[[checks]]\nname="x"\ncommand="bad"', '[[checks]]\nname="x"\ncommand=["a"]\ntimeout=0', '[[checks]]\nname="x"\ncommand=["a"]\nrequired=false'):
            with self.subTest(config=config):
                path.write_text(config, encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_checks(path)

    def test_duplicate_check_names(self):
        row = '[[checks]]\nname="x"\ncommand=["a"]\n'
        path = self.root / "able.toml"
        path.write_text(row + row, encoding="utf-8")
        with self.assertRaises(ValueError):
            load_checks(path)

    def test_command_pass(self):
        result = run_command((sys.executable, "-c", "print('ok')"), self.root, 5)
        self.assertEqual(result["status"], "PASS")
        self.assertNotIn("output", result)

    def test_command_fail(self):
        result = run_command((sys.executable, "-c", "raise SystemExit(3)"), self.root, 5)
        self.assertEqual((result["status"], result["returncode"]), ("FAIL", 3))

    def test_command_missing(self):
        self.assertEqual(run_command(("able-impossible-executable-43219",), self.root, 5)["status"], "BLOCKED")

    def test_command_timeout(self):
        self.assertEqual(run_command((sys.executable, "-c", "import time;time.sleep(5)"), self.root, 1)["status"], "TIMEOUT")

    def test_stdin_and_output_bound(self):
        result = run_command((sys.executable, "-c", "import sys;print(sys.stdin.read())"), self.root, 5, prompt="abcdefgh", capture=True, output_limit=4)
        self.assertEqual(result["output"], "abcd")
        self.assertTrue(result["output_truncated"])

    def test_verify_required_and_optional(self):
        good = Check("good", (sys.executable, "-c", "pass"))
        bad = Check("bad", (sys.executable, "-c", "raise SystemExit(1)"))
        optional = Check("optional", bad.command, required=False)
        self.assertEqual(verify(self.root, [good, bad])["status"], "FAIL")
        self.assertEqual(verify(self.root, [good, optional])["status"], "PASS")

    def test_report_round_trip(self):
        file = self.root / ".able" / "report.json"
        write_report(file, {"status": "PASS"})
        self.assertEqual(json.loads(file.read_text()), {"status": "PASS"})
        self.assertEqual(list(file.parent.iterdir()), [file])

    def test_prompt_budget_and_selection(self):
        prompt, meta = build_prompt(self.root, "Review", "reviewer", ["code.py"], 1000)
        self.assertIn("hello", prompt)
        self.assertEqual(meta["included_files"], ["code.py"])
        self.assertLessEqual(meta["input_bytes"], 1000)

    def test_prompt_omits_large_context(self):
        (self.root / "big.py").write_text("x" * 3000)
        prompt, meta = build_prompt(self.root, "Review", "reviewer", ["big.py"], 1000)
        self.assertEqual(meta["omitted_files"], ["big.py"])
        self.assertLessEqual(len(prompt.encode("utf-8")), 1000)

    def test_prompt_rejects_detected_secret(self):
        (self.root / "bad.py").write_text("password = " + repr("z" * 32))
        with self.assertRaises(ValueError):
            build_prompt(self.root, "Review", "reviewer", ["bad.py"])

    def test_dry_run_never_calls_provider(self):
        with patch("able_codex.agents.run_command") as execute:
            result = advise(self.root, "Review", ["tester", "reviewer"], [], "dry-run", 1000, 5)
            execute.assert_not_called()
        self.assertEqual(result["status"], "NOT_RUN")
        self.assertEqual(len(result["roles"]), 2)

    def test_provider_requires_consent(self):
        with patch("able_codex.agents.run_command") as execute, self.assertRaises(ValueError):
            advise(self.root, "Review", ["tester"], [], "claude", 1000, 5)
        execute.assert_not_called()

    def test_provider_adapter_isolated_and_opt_in(self):
        for provider in ("claude", "codex"):
            with self.subTest(provider=provider), patch("able_codex.agents.run_command", return_value={"status": "PASS"}) as execute:
                result = advise(self.root, "Review", ["tester"], ["code.py"], provider, 1000, 5, True)
                self.assertEqual(result["status"], "PASS")
                command, cwd, timeout = execute.call_args.args
                self.assertEqual(command[0], provider)
                self.assertNotEqual(cwd, self.root)
                self.assertIn("hello", execute.call_args.kwargs["prompt"])
                self.assertFalse(execute.call_args.kwargs["capture"])

    def test_provider_failure_propagates(self):
        with patch("able_codex.agents.run_command", return_value={"status": "BLOCKED"}):
            self.assertEqual(advise(self.root, "Review", ["release"], [], "codex", 1000, 5, True)["status"], "FAIL")

    def test_cli_init_preserves_existing(self):
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            self.assertEqual(main(["--root", str(self.root), "init"]), 0)
            self.assertEqual(main(["--root", str(self.root), "init"]), 2)

    def test_cli_verify_requires_consent(self):
        with redirect_stderr(StringIO()):
            self.assertEqual(main(["--root", str(self.root), "verify"]), 2)

    def test_cli_verify_failed_required_exit(self):
        (self.root / "able.toml").write_text('[[checks]]\nname="fail"\ncommand=["{python}", "-c", "raise SystemExit(1)"]\n')
        with redirect_stdout(StringIO()):
            self.assertEqual(main(["--root", str(self.root), "verify", "--allow-exec"]), 1)

    def test_cli_report(self):
        path = self.root / "report.json"
        with redirect_stdout(StringIO()):
            status = main(["--root", str(self.root), "advise", "--role", "tester", "--task", "review", "--report", str(path)])
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(path.read_text())["status"], "NOT_RUN")


if __name__ == "__main__":
    unittest.main()

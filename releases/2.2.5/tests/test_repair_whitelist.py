import pathlib
import runpy
import subprocess
import tempfile
import unittest

tool = runpy.run_path(str(pathlib.Path(__file__).resolve().parents[1] / "repair-whitelist.py"))


class WhitelistRepairTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = pathlib.Path(temp.name)
        (self.root / "root").mkdir()
        self.prefix = b"domain:old-local.example\n"
        self.rules = b"domain:epsonconnect.com\n"
        for name, content in (("INIT", b"# TGEEK-ADFIX-V1\n"), ("RULE", b""),
                              ("CUSTOM", self.rules), ("TRUSTED", self.prefix + b"\n" + self.rules)):
            path = self.root / tool[name]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        self.rule = self.root / tool["RULE"]

    def test_rc3_empty_whitelist_recovery(self):
        self.assertIn("未修改规则", tool["repair"](self.root, check=True))
        self.assertEqual(self.rule.read_bytes(), b"")
        self.assertIn("未重启服务", tool["repair"](self.root))
        self.assertEqual(self.rule.read_bytes(), self.prefix + tool["START"] + b"\n" + tool["END"] + b"\n")
        backup, = (self.root / "root").glob("*/whitelist.txt")
        self.assertEqual(backup.read_bytes(), b"")
        self.assertIn("已经完整", tool["repair"](self.root))

    def test_refuses_unclassified_existing_rules(self):
        original = b"domain:unclassified.example\n"
        self.rule.write_bytes(original)
        with self.assertRaisesRegex(ValueError, "原有优先级"):
            tool["repair"](self.root)
        self.assertEqual(self.rule.read_bytes(), original)

    def test_refuses_partial_marker_or_mismatched_snapshot(self):
        self.rule.write_bytes(tool["START"] + b"\n")
        with self.assertRaisesRegex(ValueError, "残缺"):
            tool["repair"](self.root)
        self.rule.write_bytes(b"")
        (self.root / tool["CUSTOM"]).write_bytes(b"domain:different.example\n")
        with self.assertRaisesRegex(ValueError, "无法精确对应"):
            tool["repair"](self.root)
        self.assertEqual(self.rule.read_bytes(), b"")

    def test_busy_lock_leaves_files_untouched(self):
        (self.root / tool["LOCK"]).mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "正在执行"):
            tool["repair"](self.root)
        self.assertEqual(self.rule.read_bytes(), b"")

class InstallerMarkerPlanTests(unittest.TestCase):
    def test_upgrade_and_stock_preflight_route_without_writes(self):
        setup = pathlib.Path(__file__).resolve().parents[1] / "setup.sh"
        plan = setup.read_text().split("check_marker_plan(){", 1)[1].split("\n}", 1)[0]
        for managed in (0, 1):
            with self.subTest(managed=managed):
                shell = (
                    f"managed={managed}\nCORE=core.sh\n"
                    'grep() { [ "$managed" -eq 1 ]; };\n'
                    "python3() { printf '%s\\n' \"python3 $*\"; };\n"
                    "sh() { printf '%s\\n' \"sh $*\"; };\n"
                    "check_marker_plan(){" + plan + "\n}\ncheck_marker_plan\n"
                )
                output = subprocess.run(["sh"], input=shell, text=True, capture_output=True, check=True).stdout
                expected = ("python3 ./repair-whitelist.py --check\nsh core.sh dry-run --pending-marker-repair\n"
                            if managed else "sh core.sh dry-run\n")
                self.assertEqual(output, expected)

    def test_install_repairs_after_checks_before_core_update(self):
        setup = (pathlib.Path(__file__).resolve().parents[1] / "setup.sh").read_text()
        repair = setup.index(" python3 ./repair-whitelist.py\n")
        self.assertLess(setup.index("同名端口管理器归属未知"), repair)
        self.assertLess(repair, setup.index('sh "$CORE" "$MODE"'))

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_SKILL_DIR = REPO_ROOT / "skills" / "smart-router"


def write_skill(base: Path, name: str, description: str, triggers: list[str] | None = None) -> None:
    sdir = base / name
    sdir.mkdir(parents=True, exist_ok=True)
    trig_block = ""
    if triggers:
        trig_block = "triggers:\n" + "".join(f"  - {t}\n" for t in triggers)
    (sdir / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: {description}\n{trig_block}---\n\n# {name}\n",
        encoding="utf-8",
    )


class TestSmartRouter(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.core_dir = self.home / ".agents" / "skills"
        self.lib_dir = self.home / ".agents" / "skills-library"
        self.mcp_dir = self.home / ".gemini" / "antigravity" / "mcp"
        self.core_dir.mkdir(parents=True)
        self.lib_dir.mkdir(parents=True)
        self.mcp_dir.mkdir(parents=True)

        # Copy smart-router into isolated core dir
        self.router_dir = self.core_dir / "smart-router"
        shutil.copytree(SRC_SKILL_DIR, self.router_dir)
        self.router_script = self.router_dir / "scripts" / "router.py"

        # Seed Core skills
        write_skill(
            self.core_dir,
            "debugging-and-error-recovery",
            "Guides systematic root-cause debugging for crashes, bugs, errors, and failing tests.",
            ["debug", "fix bug"],
        )
        write_skill(
            self.core_dir,
            "test-driven-development",
            "Drives development with failing unit tests first using red-green-refactor.",
            ["tdd", "unit test"],
        )
        write_skill(
            self.core_dir,
            "audit-security",
            "Security audit for OWASP vulnerabilities, auth flaws, and secret leaks.",
            ["audit security"],
        )
        write_skill(
            self.core_dir,
            "frontend-ui-engineering",
            "Builds accessible, responsive frontend UI components and layouts.",
            ["frontend ui"],
        )

        # Seed Library skills (including a pair for ambiguity testing)
        write_skill(
            self.lib_dir,
            "cloudflare-workers",
            "Deploy and manage Cloudflare Workers and Wrangler bindings.",
            ["cloudflare worker", "wrangler"],
        )
        write_skill(
            self.lib_dir,
            "alpha-cache-guide",
            "Configure distributed redis cache clusters and eviction policies.",
            ["redis cache"],
        )
        write_skill(
            self.lib_dir,
            "beta-cache-guide",
            "Configure distributed redis cache clusters and eviction policies.",
            ["redis cache"],
        )

        # Seed MCP schema directory for chrome-devtools
        cd_dir = self.mcp_dir / "chrome-devtools"
        cd_dir.mkdir(parents=True)
        for tool in ("list_console_messages", "list_network_requests", "take_screenshot"):
            (cd_dir / f"{tool}.json").write_text("{}", encoding="utf-8")

        # Seed Codex .system folder to verify preservation during sync
        (self.home / ".codex" / "skills" / ".system").mkdir(parents=True)

        self.env = os.environ.copy()
        self.env["SMART_ROUTER_HOME"] = str(self.home)

        # Build initial index
        self._run_cli("index")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(self.router_script), *args],
            env=self.env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )

    def test_no_route_trivial_query(self) -> None:
        res = json.loads(self._run_cli("route", "hello what is 2+2").stdout)
        self.assertEqual(res["decision"], "NO_ROUTE")
        self.assertIsNone(res["primary"])
        self.assertEqual(res["tool_routing"]["recommended_tier"], "TIER_0_REASONING")

    def test_direct_route_debug_intent_guard(self) -> None:
        res = json.loads(self._run_cli("route", "fix login crash error").stdout)
        self.assertEqual(res["decision"], "DIRECT_ROUTE")
        self.assertEqual(res["primary"]["name"], "debugging-and-error-recovery")
        self.assertEqual(res["tool_routing"]["recommended_tier"], "TIER_1_NATIVE")

    def test_vietnamese_query_and_tool_tier_expansion(self) -> None:
        res_bug = json.loads(self._run_cli("route", "sửa lỗi đăng nhập bị hỏng").stdout)
        self.assertEqual(res_bug["decision"], "DIRECT_ROUTE")
        self.assertEqual(res_bug["primary"]["name"], "debugging-and-error-recovery")
        self.assertEqual(res_bug["tool_routing"]["recommended_tier"], "TIER_1_NATIVE")

        res_deploy = json.loads(self._run_cli("route", "triển khai cloudflare worker").stdout)
        self.assertEqual(res_deploy["primary"]["name"], "cloudflare-workers")
        self.assertEqual(res_deploy["primary"]["tier"], "library")
        self.assertEqual(res_deploy["tool_routing"]["recommended_tier"], "TIER_2_CLI")

    def test_ambiguous_decision_state(self) -> None:
        res = json.loads(self._run_cli("route", "configure distributed redis cache clusters").stdout)
        self.assertEqual(res["decision"], "AMBIGUOUS")
        top_names = {c["name"] for c in res["candidates"][:2]}
        self.assertEqual(top_names, {"alpha-cache-guide", "beta-cache-guide"})

    def test_mcp_tier_recommendation(self) -> None:
        res = json.loads(
            self._run_cli("route", "inspect browser console errors and network devtools").stdout
        )
        self.assertEqual(res["tool_routing"]["recommended_tier"], "TIER_3_MCP")
        self.assertEqual(res["tool_routing"]["mcp"], "chrome-devtools")

    def test_multi_intent_and_text_format(self) -> None:
        res = json.loads(
            self._run_cli("route", "fix login crash", "write unit tests").stdout
        )
        self.assertIn("plan", res)
        self.assertEqual(len(res["plan"]), 2)
        unique_names = {c["name"] for c in res["unique_skills"]}
        self.assertIn("debugging-and-error-recovery", unique_names)
        self.assertIn("test-driven-development", unique_names)

        txt = self._run_cli("route", "fix login crash", "write unit tests", "--format", "text").stdout
        self.assertIn("UNIQUE SKILLS TO LOAD:", txt)
        self.assertIn("DECISION: DIRECT_ROUTE", txt)

    def test_sync_adapters_and_promote_demote(self) -> None:
        sync_out = json.loads(self._run_cli("sync").stdout)
        agents = {item["agent"]: item for item in sync_out}
        self.assertEqual(set(agents.keys()), {"antigravity", "claude-code", "codex", "opencode"})

        # Verify links created and Codex .system preserved
        self.assertTrue((self.home / ".claude" / "skills" / "smart-router" / "SKILL.md").exists())
        self.assertTrue((self.home / ".codex" / "skills" / ".system").is_dir())
        self.assertTrue((self.home / ".config" / "opencode" / "skills" / "smart-router" / "SKILL.md").exists())

        # Promote from library -> core, then demote back -> library
        self._run_cli("promote", "cloudflare-workers")
        self.assertTrue((self.core_dir / "cloudflare-workers" / "SKILL.md").exists())
        self.assertTrue((self.home / ".claude" / "skills" / "cloudflare-workers" / "SKILL.md").exists())

        self._run_cli("demote", "cloudflare-workers")
        self.assertTrue((self.lib_dir / "cloudflare-workers" / "SKILL.md").exists())
        self.assertFalse((self.home / ".claude" / "skills" / "cloudflare-workers").exists())


if __name__ == "__main__":
    unittest.main()

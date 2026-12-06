import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[3]


class GenerateDocsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.upstream = self.root / "external/feather-docs/content/_guides"
        self.upstream.mkdir(parents=True)
        self.output = self.root / "src/assets/docs"
        self.output.mkdir(parents=True)
        shutil.copytree(ROOT / "contrib/docs/overrides", self.root / "contrib/docs/overrides")

    def write_upstream(self, name, body):
        (self.upstream / name).write_text(
            '---\ntitle: "Upstream guide"\nnav_title: "Upstream"\ncategory: "help"\n---\n'
            + body
        )

    def generate(self):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "contrib/docs/generate.py")],
            cwd=self.root, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def assert_fork_contacts(self, document):
        urls = [urlsplit(url) for url in re.findall(r"\]\(([^)]+)\)", document)]
        self.assertTrue(any(
            url.hostname == "github.com" and url.path == "/mdws-org/wowlet/issues"
            for url in urls
        ), "Bug reports must go to this fork's tracker")
        for url in urls:
            address = url.geturl().lower()
            self.assertNotIn("feather", address, "Support must not route to Feather")
            self.assertNotIn("wowne.ro", address, "Support must not route to Wownero")
            self.assertNotIn("wownero.org", address, "Support must not route to Wownero")
            self.assertNotIn("/wownero/", address, "Support must not route to Wownero")
            self.assertNotIn("oftc.net", address, "Support must not route to Wownero's IRC")

    def test_support_override_survives_regeneration(self):
        self.write_upstream("report_an_issue.md", "Upstream support contacts")
        self.write_upstream("accounts.md", "An upstream guide without an override")
        (self.output / "stale.md").write_text("Obsolete generated guide")
        for body in ("Upstream support contacts", "Changed upstream support contacts"):
            self.write_upstream("report_an_issue.md", body)
            self.generate()
            support = (self.output / "report_an_issue.md").read_text()
            self.assert_fork_contacts(support)
            self.assertNotIn(body, support)
            self.assertRegex(support, r"(?m)^\[nav_title\]: # \(.+\)$")
            self.assertRegex(support, r"(?m)^\[category\]: # \(.+\)$")
            self.assertIn("An upstream guide without an override", (self.output / "accounts.md").read_text())
            self.assertFalse((self.output / "stale.md").exists())

    def test_readme_and_security_contacts_agree_with_bundled_help(self):
        advisories = "https://github.com/mdws-org/wowlet/security/advisories/new"
        readme = (ROOT / "README.md").read_text()
        support = readme.split("## Report a problem\n", 1)[1].split("\n## ", 1)[0]
        self.assert_fork_contacts(support)
        policy = (ROOT / "SECURITY.md").read_text()
        self.assertIn(advisories, policy)
        self.assertNotIn("wownero@wownero.org", policy)
        self.assertNotIn("featherwallet.org", policy)
        help_page = (ROOT / "contrib/docs/overrides/report_an_issue.md").read_text()
        self.assertIn(advisories, help_page)

if __name__ == "__main__":
    unittest.main()

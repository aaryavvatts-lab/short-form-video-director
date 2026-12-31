"""Discovery and dependency detection against temporary skill folders."""
import json, os, tempfile, unittest
from pathlib import Path
from helpers import ENV, put
import lib
from classify import classify


class Discovery(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.old_root, self.old_env = lib.ROOT, os.environ.pop("SKILLS_DIR", None)
        lib.ROOT = self.root / "director"
        put(self.root, "skills/rain-animator/SKILL.md", "---\nname: rain-animator\ndescription: >\n  Animate rain scenes\n  as video.\n---\nbody")
        put(self.root, "skills/empty-folder/notes.txt", "x")
        put(self.root, "plugin/skills/cut/SKILL.md", "---\nname: cut\ndescription: \"Edit video clips\"\n---\n")
        put(self.root, "plugins.json", {"plugins": {"kit@market": [{"installPath": str(self.root / "plugin")}]}})
        put(self.root, "director/local/config.json", {"skill_dirs": [str(self.root / "skills")], "plugin_manifest": str(self.root / "plugins.json")})

    def tearDown(self):
        lib.ROOT = self.old_root
        if self.old_env is not None:
            os.environ["SKILLS_DIR"] = self.old_env
        self.tmp.cleanup()

    def test_plugins_and_folded_descriptions(self):
        found = lib.installed_skills()
        self.assertEqual(sorted(found), ["kit:cut", "rain-animator"])
        self.assertEqual(found["rain-animator"]["description"], "Animate rain scenes as video.")

    def test_colon_alone_is_not_installed(self):
        self.assertEqual(lib.status({"name": "nope:nothing"}, lib.installed_skills(), ENV)[0], "not_installed")

    def test_new_skill_is_classified_without_router_changes(self):
        c = classify("rain-animator", 0, "Animate rain scenes as video.")
        self.assertIn("animation", c["stages"])


class Dependencies(unittest.TestCase):
    ENTRY = {"name": "x", "requires": ["node", "blender"]}  # both must be present

    def test_missing_and_present(self):
        self.assertEqual(lib.status(self.ENTRY, {"x"}, ENV)[0], "unavailable")
        self.assertEqual(lib.status(self.ENTRY, {"x"}, dict(ENV, blender=True))[0], "available")

    def test_old_versions_fail(self):
        self.assertFalse(lib.usable(dict(ENV, node="20.1.0"), "node"))
        self.assertFalse(lib.usable(dict(ENV, ffmpeg="4.4"), "ffmpeg"))

    def test_key_is_configured_not_proven(self):
        self.assertEqual(lib.status({"name": "x", "requires": ["FAL_KEY"]}, {"x"}, dict(ENV, FAL_KEY=True))[0], "configured")

    def test_keys_are_never_returned(self):
        os.environ["FAL_KEY"] = "secret-value"
        try:
            self.assertNotIn("secret-value", json.dumps(lib.environment()))
        finally:
            del os.environ["FAL_KEY"]

    def test_risky_skills_need_approval(self):
        self.assertEqual(lib.status({"name": "post-scheduler"}, {"post-scheduler"}, ENV)[0], "requires_approval")


class Install(unittest.TestCase):
    def test_refuses_to_install_onto_its_own_source(self):
        import shutil, subprocess
        from helpers import ROOT
        with tempfile.TemporaryDirectory() as t:
            here = Path(t) / "short-form-video-director"
            shutil.copytree(ROOT, here, ignore=shutil.ignore_patterns("local", ".git", "__pycache__"))
            p = subprocess.run(["bash", str(here / "install.sh"), t], capture_output=True, text=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertTrue((here / "SKILL.md").exists())

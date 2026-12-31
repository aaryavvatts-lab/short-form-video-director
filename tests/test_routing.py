"""Unit tests: request parsing and router, with an explicit fake machine."""
import unittest
from helpers import ENV, ROOT
import json, lib, request, route

CATALOG = json.loads((ROOT / "data" / "skills.json").read_text())


def records(env=ENV, missing=()):
    """Catalog records as if every skill but `missing` were installed."""
    installed = {r["name"] for r in CATALOG} - set(missing)
    out = []
    for r in CATALOG:
        r = dict(r)
        r["status"], r["status_reason"] = lib.status(r, installed, env)
        out.append(r)
    return out


def plan(text, env=ENV, **kw):
    return route.plan(text, env=env, records=records(env), **kw)


class Duration(unittest.TestCase):
    def test_forms(self):
        for text, want in [("45 seconds", 45), ("a 45-second video", 45), ("forty five seconds", 45),
                           ("1.5 minutes", 90), ("one and a half minutes", 90), ("2 minutes", 120),
                           ("half a minute", 30), ("a minute", 60), ("1 minute 30 seconds", 90),
                           ("1m 15s", 75), ("0:45 long", 45), ("12.5 sec", 12.5), ("30s", 30)]:
            self.assertEqual(request.duration(text)[0], want, text)

    def test_range(self):
        self.assertEqual(request.duration("a 10-15 second reel"), (12.5, (10.0, 15.0)))
        self.assertEqual(request.duration("20 to 30 seconds")[0], 25)

    def test_3d_is_not_a_duration(self):
        self.assertIsNone(request.duration("3D printing in the 21st century")[0])

    def test_invalid(self):
        for text in ("-5 second video", "0 seconds", "2 seconds", "10 minutes", "30-10 seconds"):
            with self.assertRaises(request.RequestError, msg=text):
                request.duration(text)


class Styles(unittest.TestCase):
    def test_topic_words_do_not_pick_the_style(self):
        r = request.interpret("Make a 45-second 2D cartoon about the history of 3D printing")
        self.assertEqual((r["style"], r["topic"]), ("cartoon-2d", "the history of 3D printing"))
        r = request.interpret("A 20 second kinetic typography reel about the Cartoon Network story")
        self.assertEqual(r["style"], "typography")

    def test_trailing_style(self):
        r = request.interpret("A 30 second video about volcanoes in low poly")
        self.assertEqual((r["style"], r["topic"]), ("low-poly", "volcanoes"))

    def test_explicit_preference_wins(self):
        self.assertEqual(request.interpret("30s 3D cartoon about bees", style="cartoon-2d")["style"], "cartoon-2d")

    def test_many_styles(self):
        for text, style in [("30s 2D cartoon science explainer", "cartoon-2d"), ("45s faceless story", "faceless"),
                            ("60s 3D educational video", "3d"), ("30s motion graphics short", "motion-graphics"),
                            ("30s documentary about canals", "documentary"), ("30s mixed media piece", "mixed-media"),
                            ("30s manim animation of primes", "math"), ("30s stickman sketch", "stickman")]:
            self.assertEqual(request.interpret(text)["style"], style, text)

    def test_silent(self):
        self.assertFalse(request.interpret("20s reel about rain with no narration")["narrated"])


class Router(unittest.TestCase):
    def names(self, p):
        return [n for s in p["stages"].values() for n in [s["primary"]] + s["supporting"] + s["fallback"] if n]

    def test_only_usable_skills_are_selected(self):
        status = {r["name"]: r["status"] for r in records()}
        for text in ("30s cartoon about rain", "60s 3D video about cells", "20s kinetic typography reel"):
            for n in self.names(plan(text)):
                self.assertIn(status[n], lib.USABLE, n)

    def test_relevance(self):
        self.assertIn(plan("A 30 second cartoon about rain")["stages"]["animation"]["primary"],
                      {"cartoon-shorts", "short-animation-skill", "story-animator", "hyperframes"})
        self.assertIn(plan("A 30 second 3D video about rain")["stages"]["animation"]["primary"], {"lowpoly-shorts", "threejs-impl-animation"})
        self.assertNotEqual(plan("A 45 second video about why humans dream")["stages"]["animation"]["primary"], "lowpoly-shorts")

    def test_transparent_and_deterministic(self):
        a, b = plan("30s explainer about tides"), plan("30s explainer about tides")
        self.assertEqual(a, b)
        s = a["stages"]["animation"]
        for key in ("why", "rejected", "availability", "requires", "inputs", "outputs"):
            self.assertIn(key, s)

    def test_blender_missing(self):
        p = plan("A 30 second Blender animation of a rocket")
        self.assertEqual(p["engine"], "hyperframes")
        self.assertTrue(any("Blender" in w for w in p["warnings"]))
        self.assertFalse(any(n.startswith("blender") for n in self.names(p)))

    def test_no_voice_key(self):
        p = plan("A 30 second narrated video with a cloud voice")
        self.assertNotEqual(p["stages"]["voiceover"]["primary"], "text-to-speech")
        self.assertIn("local_fallback", p["stages"]["voiceover"])

    def test_missing_primary_falls_back(self):
        first = plan("30s cartoon about rain")["stages"]["animation"]["primary"]
        p = route.plan("30s cartoon about rain", env=ENV, records=records(missing=[first]))
        self.assertNotEqual(p["stages"]["animation"]["primary"], first)
        self.assertTrue(p["stages"]["animation"]["primary"])

    def test_no_runtime_warns(self):
        env = dict(ENV, hyperframes=None, node=None)
        p = plan("30s cartoon about rain", env=env)
        self.assertIsNone(p["engine"])
        self.assertTrue(any("approval" in w for w in p["warnings"]))

    def test_missing_length_is_asked(self):
        self.assertTrue(plan("make a video about sleep")["questions"])


class RequestRegressions(unittest.TestCase):
    def test_silent_topic_keeps_narration(self):
        for text in ("30s video about why silent letters exist", "30s video about life without a voice"):
            self.assertTrue(request.interpret(text)["narrated"], text)
        self.assertFalse(request.interpret("a 30s silent reel about snow")["narrated"])

    def test_decades_are_not_lengths(self):
        self.assertIsNone(request.duration("Make a video about 90s music")[0])
        self.assertEqual(request.duration("a video about the 1980s, 45 seconds")[0], 45)
        self.assertEqual(request.duration("a 90s video")[0], 90)

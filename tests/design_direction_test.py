#!/usr/bin/env python3
"""The design-direction lists hang together, and the brief check catches fake alternatives."""

from __future__ import annotations

import copy
import importlib.util
import unittest
from pathlib import Path

import yaml

SKILL = Path(__file__).resolve().parents[1] / "design-direction"
spec = importlib.util.spec_from_file_location(
    "direction", SKILL / "scripts/direction.py"
)
assert spec and spec.loader
direction = importlib.util.module_from_spec(spec)
spec.loader.exec_module(direction)


class Lists(unittest.TestCase):
    def setUp(self):
        self.languages = direction.load("visual-languages.yaml")
        self.patterns = direction.load("patterns.yaml")
        self.contexts = direction.load("contexts.yaml")

    def test_every_entry_is_complete(self):
        language = {"feeling", "breaks_when", *direction.AXES} - {"language"}
        tables = {
            "language": (self.languages, language),
            "pattern": (self.patterns, {"job", "use_when", "not_when", "watch"}),
            "domain": (
                self.contexts["domains"],
                {"first", "protect", "patterns", "avoid", "languages"},
            ),
            "role": (self.contexts["roles"], {"sees", "density", "device"}),
        }
        for kind, (table, wanted) in tables.items():
            for name, entry in table.items():
                with self.subTest(kind=kind, name=name):
                    self.assertEqual(set(entry), wanted)
                    self.assertTrue(all(entry.values()))

    def test_domains_point_at_real_entries_and_no_pattern_is_orphaned(self):
        used = set()
        for name, entry in self.contexts["domains"].items():
            with self.subTest(domain=name):
                self.assertLessEqual(set(entry["languages"]), set(self.languages))
                self.assertLessEqual(set(entry["patterns"]), set(self.patterns))
                self.assertGreaterEqual(len(entry["languages"]), 3)
            used |= set(entry["patterns"])
        self.assertEqual(used, set(self.patterns))


class Suggest(unittest.TestCase):
    def test_outside_language_is_never_a_usual_one_and_is_stable(self):
        languages = direction.load("visual-languages.yaml")
        for name, entry in direction.load("contexts.yaml")["domains"].items():
            pick = direction.outsider(languages, entry["languages"], name)
            self.assertNotIn(pick, entry["languages"])
            self.assertEqual(
                pick, direction.outsider(languages, entry["languages"], name)
            )

    def test_two_roles_get_their_own_screens(self):
        text = direction.suggest("erp", ["accountant", "warehouse"], "")
        self.assertIn("own first screen", text)
        self.assertIn("exact figures", text)

    def test_unknown_domain_asks_instead_of_failing(self):
        text = direction.suggest("beekeeping", ["beekeeper"], "")
        self.assertIn(direction.QUESTIONS[0], text)


class Check(unittest.TestCase):
    def setUp(self):
        text = (SKILL / "references/brief-example.yaml").read_text(encoding="utf-8")
        self.brief = yaml.safe_load(text)

    def problems(self, **changes):
        return "\n".join(direction.check({**copy.deepcopy(self.brief), **changes}))

    def test_example_passes(self):
        self.assertEqual(self.problems(), "")

    def test_recolour_is_not_an_alternative(self):
        first = self.brief["directions"][0]
        coat = {
            **first,
            "name": "Coat",
            "colour": "red",
            "type": "mono",
            "motion": "fast",
            "density": "high",
        }
        found = self.problems(directions=[first, coat], rejected={"Coat": "worse"})
        self.assertIn("two coats", found)

    def test_choice_may_not_repeat_a_sibling(self):
        twin = {**self.brief["directions"][0], "name": "our other site"}
        self.assertIn("repeats the sibling", self.problems(siblings=[twin]))

    def test_choice_and_reasons(self):
        self.assertIn("not one of the directions", self.problems(chosen="Nothing"))
        self.assertIn("was not chosen", self.problems(rejected={}))
        self.assertIn("missing: why", self.problems(why=""))

    def test_references_need_a_principle_and_a_fault(self):
        self.assertIn("needs 3 references", self.problems(references=[]))
        weak = [{"name": "x", "principle": "y"}] * 3
        self.assertIn("its fault", self.problems(references=weak))

    def test_empty_values_and_punctuation_are_not_differences(self):
        first = self.brief["directions"][0]
        empty = {**first, "name": "New", "layout": [], "imagery": {}, "colour": False}
        self.assertIn(
            "missing layout, colour, imagery", self.problems(directions=[first, empty])
        )
        dotted = {
            **first,
            "name": "New",
            "layout": first["layout"] + ".",
            "colour": "blue",
        }
        dotted["type"] = "slab"
        self.assertIn("two coats", self.problems(directions=[first, dotted]))
        self.assertNotEqual(direction.norm("ก่า"), direction.norm("กา"))

    def test_same_reference_three_times_is_one(self):
        same = [{"name": "x", "principle": "y", "fault": "z"}] * 3
        self.assertIn("its own name", self.problems(references=same))

        linked = [{**same[0], "name": n, "url": "https://example.com/"} for n in "abc"]
        self.assertIn("share a url", self.problems(references=linked))

    def test_hyphens_are_not_differences(self):
        self.assertEqual(
            direction.norm("side-bar, close ups"), direction.norm("sidebar closeups")
        )

    def test_number_ranges_and_url_case_are_differences(self):
        self.assertNotEqual(direction.norm("1-2 cards"), direction.norm("12 cards"))
        self.assertEqual(direction.norm("1,000px"), direction.norm("1000px"))
        same = direction.same_page("https://Example.com/A/")
        self.assertEqual(same, direction.same_page("https://example.com/A"))
        upper, lower = (
            direction.same_page(f"https://a.co?sku={x}") for x in ("ABC", "abc")
        )
        self.assertNotEqual(upper, lower)
        text = {"principle": "y", "fault": "z"}
        urls = (
            "https://example.com/A",
            "https://example.com/a",
            "https://example.com/b",
        )
        refs = [{**text, "name": f"work {i}", "url": url} for i, url in enumerate(urls)]
        self.assertEqual(self.problems(references=refs), "")

    def test_sibling_must_be_described_to_be_compared(self):
        twin = {k: v for k, v in self.brief["directions"][0].items() if k != "imagery"}
        self.assertIn("fill in all of", self.problems(siblings=[twin]))

    def test_explanations_must_be_text(self):
        self.assertIn("missing: why", self.problems(why="  "))
        yes = dict.fromkeys(self.brief["rejected"], True)
        self.assertIn("was not chosen", self.problems(rejected=yes))
        self.assertIn("say what stays", self.problems(scope="extend", stays=True))

    def test_a_direction_is_not_both_chosen_and_rejected(self):
        both = {**self.brief["rejected"], self.brief["chosen"]: "too slow"}
        self.assertIn("both chosen and rejected", self.problems(rejected=both))

    def test_accents_typed_two_ways_are_one_name(self):
        self.assertEqual(direction.norm("Caf\u00e9"), direction.norm("Cafe\u0301"))

    def test_every_role_needs_its_first_screen(self):
        found = self.problems(roles=["operator", "learner"])
        self.assertIn("say what learner sees", found)
        self.assertNotIn("say what operator sees", found)

    def test_malformed_entry_is_not_dropped(self):
        extra = [*self.brief["directions"], "a fourth one"]
        self.assertIn("every entry must be a mapping", self.problems(directions=extra))

    def test_extend_needs_one_direction_and_what_stays(self):
        one = {
            "scope": "extend",
            "directions": self.brief["directions"][:1],
            "references": [],
        }
        self.assertIn("say what stays", self.problems(**one))
        self.assertEqual(self.problems(**one, stays="logo, type and colours"), "")

    def test_own_language_and_domain_are_allowed(self):
        own = copy.deepcopy(self.brief["directions"])
        own[0]["language"] = "salt-glaze, written for this studio"
        self.assertEqual(self.problems(directions=own, domain="pottery"), "")

    def test_broken_shapes_are_reported_not_raised(self):
        broken: list[object] = [None, [], "text", {}]
        broken.append({"directions": "x", "siblings": 3, "rejected": []})
        for bad in broken:
            self.assertTrue(direction.check(bad))


if __name__ == "__main__":
    unittest.main()

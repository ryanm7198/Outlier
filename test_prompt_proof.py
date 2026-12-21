#!/usr/bin/env python3
"""python test_prompt_proof.py   Checks that a bad question cannot get past prompt_proof.py."""
import copy
import os
import tempfile
import unittest

import prompt_proof as pp
import server

BIRDS = ["Robin", "Blackbird", "Pigeon", "Sparrow", "Magpie", "Swan", "Duck", "Crow", "Owl", "Kestrel", "Wren", "Dunnock"]
TRAPS = ["Bat", "Penguin", "Butterfly", "Ostrich", "Dodo", "Squirrel", "Emu", "Toucan", "Dragonfly"]


class ProofTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        old = pp.PROOFS
        pp.PROOFS = self.dir.name
        self.addCleanup(setattr, pp, "PROOFS", old)
        old_match = server.match
        self.addCleanup(setattr, server, "match", old_match)
        server.match = lambda pid, raw: next(
            (g[0] for g in pp.groups(self.p) if server.norm(raw) in map(server.norm, g)), None)
        self.p = {"id": "t-birds", "text": "Name a wild British bird", "answers": list(BIRDS)}
        self.p["answers"][2] = ["Pigeon", "Wood pigeon"]
        sheet = pp.make_sheet(self.p, TRAPS, 1)
        verdicts = {n: "no" if x["name"] in TRAPS else "yes" for n, x in sheet["items"].items()}
        self.proof = {
            "text": self.p["text"], "rule": "Birds that live wild in Britain. Zoo animals and escaped pets do not count.",
            "kind": "closed", "recheck": "never", "traps": TRAPS, "rejected": {},
            "sources": [{"url": "https://www.rspb.org.uk/birds", "names": BIRDS},
                        {"url": "https://en.wikipedia.org/wiki/B", "names": BIRDS}],
            "guesses": [BIRDS, BIRDS], "judges": [pp.score(sheet, verdicts, TRAPS), pp.score(sheet, verdicts, TRAPS)]}

    def faults(self):
        pp.write_proof("t-birds", self.proof)
        return " / ".join(pp.check(self.p)[0])

    def test_good_question_passes(self):
        self.assertEqual(self.faults(), "")

    def test_no_proof(self):
        self.assertIn("no proof", " ".join(pp.check(self.p)[0]))

    def test_missing_answer_from_source_or_helper(self):
        self.proof["sources"][0]["names"] = BIRDS + ["Puffin"]
        self.assertIn("MISSING 'Puffin'", self.faults())
        self.proof["rejected"]["Puffin"] = "test reason"
        self.assertEqual(self.faults(), "")
        self.proof["guesses"][1] = BIRDS + ["Goose"]
        self.assertIn("MISSING 'Goose'", self.faults())

    def test_open_question_needs_a_gap_search(self):
        self.proof["kind"] = "open"
        self.assertIn("gap search", self.faults())
        self.proof["gaps"] = {str(i): [] for i in range(6)}
        self.proof["gap_rounds"] = [4]
        self.assertIn("run another", self.faults())
        self.proof["gap_rounds"] = [4, 0]
        self.assertEqual(self.faults(), "")
        self.proof["gaps"]["Seaside"] = ["Puffin"]
        self.assertIn("MISSING 'Puffin' (from the gap search, Seaside)", self.faults())

    def test_wrong_answer_accepted(self):
        self.p["answers"].append("Penguin")
        self.assertIn("WRONG ANSWER ACCEPTED: 'Penguin'", self.faults())

    def test_judges_disagree(self):
        one, two = (j["answers"]["Owl"] for j in self.proof["judges"])
        two["says"] = "unsure"      # a loose fit stays
        self.assertEqual(self.faults(), "")
        two["says"] = "no"
        self.assertIn("the judges said yes and no to 'Owl'", self.faults())
        self.proof["settled"] = {"Owl": "it is a bird"}
        self.assertIn("yes and no", self.faults())
        self.proof["settled"] = {"Owl": "it is a bird: https://www.rspb.org.uk/owl"}
        self.assertEqual(self.faults(), "")
        self.proof["settled"] = {}
        one["says"] = two["says"] = "unsure"
        self.assertIn("unsure and unsure", self.faults())

    def test_one_judge_is_not_enough(self):
        self.proof["judges"].pop()
        self.assertIn("two separate judges", self.faults())

    def test_careless_judge(self):
        sheet = pp.make_sheet(self.p, TRAPS, 1)
        self.proof["judges"][1] = pp.score(sheet, {n: "yes" for n in sheet["items"]}, TRAPS)
        self.assertIn("missed too many traps", self.faults())

    def test_answer_or_other_name_slipped_in_later(self):
        self.p["answers"][0] = ["Robin", "Bullfinch"]
        self.assertIn("never saw", self.faults())
        self.p["answers"][0] = "Robin"
        self.p["answers"].append("Jay")
        self.assertIn("UNCHECKED 'Jay'", self.faults())
        self.proof["later"] = {"Jay": ["https://en.wikipedia.org/a", "https://simple.wikipedia.org/b"]}
        self.assertIn("different sites", self.faults())
        self.proof["later"] = {"Jay": ["https://en.wikipedia.org/a", "https://www.rspb.org.uk/b"]}
        self.assertEqual(self.faults(), "")

    def test_two_pages_of_one_site_are_one_source(self):
        self.proof["sources"][0]["url"] = "https://simple.wikipedia.org/x"
        self.assertIn("two different sites", self.faults())

    def test_unproven_answer(self):
        self.proof["sources"][0]["names"] = BIRDS[1:]
        self.assertIn("UNPROVEN 'Robin'", self.faults())

    def test_reworded_question(self):
        self.p["text"] = "Name a bird"
        self.assertIn("wording changed", self.faults())

    def test_shapes_the_audits_kept_finding(self):
        def lint(text, *answers):
            return " / ".join(pp.lint({"id": "x", "text": text, "answers": list(answers)}))
        self.assertIn("leftover", lint("Name a player", ["Juanito", "1954)"]))
        self.assertIn("same answer twice", lint("Name a dish", "Toad in the hole", "Toad in the Holes"))
        self.assertIn("same answer twice", lint("Name a town", "York", "York (city)"))
        self.assertIn("begin with S", lint("Name clothing beginning with S", ["Shirt", "Boater"]))
        self.assertIn("alphabetical", lint("Name a bird", *sorted(BIRDS)))

    def test_recheck_date(self):
        self.proof["recheck"] = "2020-01-01"
        pp.write_proof("t-birds", self.proof)
        self.assertIn("another look", " ".join(pp.check(self.p)[1]))


if __name__ == "__main__":
    unittest.main()

"""Endings of verbs in typed answers: python test_verbs.py"""
import unittest

import server

server.load_prompts()


class Verbs(unittest.TestCase):
    def takes(self, pid, typed, answer):
        self.assertEqual(server.match(pid, typed), answer, f"{typed!r} on {pid}")

    def refuses(self, pid, *typed):
        for t in typed:
            self.assertIsNone(server.match(pid, t), f"{t!r} on {pid}")

    def test_other_endings_count_when_the_prompt_is_about_doing(self):
        for typed, answer in (("eating", "Eat"), ("ate", "Eat"), ("cried", "Cry"), ("arguing", "Argue"), ("bowl", "Bowling"), ("to eat", "Eat")):
            self.takes("d7m-rainy-day", typed, answer)
        self.takes("fmbc-sports", "swim", "Swimming")
        self.takes("fmbb-hobby", "bake", "Baking")
        self.takes("fb-misc-dog", "digging", "Dig")

    def test_steal_and_talk(self):
        steal = server.match("n50c-steal", "nick")
        for w in ("nicking", "nicked"):
            self.takes("n50c-steal", w, steal)
        natter = server.match("n50c-talk", "natter")
        for w in ("nattering", "nattered"):
            self.takes("n50c-talk", w, natter)

    def test_things_are_left_alone(self):
        for pid, p in server.PROMPTS.items():
            if not p["verbs"]:
                self.assertEqual(server.verb_forms(pid, "eating"), [])
        for pid in ("n50c-cut", "n50c-crazy", "n50c-spins"):
            self.assertFalse(server.PROMPTS[pid]["verbs"], pid)
        self.refuses("n50c-crazy", "crack")
        self.refuses("n50c-cut", "smoke")

    def test_a_past_form_kept_as_an_answer_is_its_own_word(self):
        self.refuses("n50c-die", "kill")

    def test_look_alikes(self):
        self.assertNotIn("rat", server.verb_bases("rating"))
        self.assertNotIn("cod", server.verb_bases("coding"))
        self.assertNotIn("discus", server.verb_bases("discussed"))
        self.assertEqual(server.verb_forms("d7m-rainy-day", "moped"), [])
        self.assertEqual(server.verb_forms("d7m-rainy-day", "booking"), [])

    def test_which_prompts(self):
        n = sum(p["verbs"] for p in server.PROMPTS.values())
        self.assertTrue(60 <= n <= 140, n)

    def test_empty(self):
        for t in ("", "to", " "):
            self.refuses("d7m-rainy-day", t)


if __name__ == "__main__":
    unittest.main(verbosity=0)

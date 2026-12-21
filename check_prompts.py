#!/usr/bin/env python3
"""Validate question files.  python check_prompts.py [file ...]   (no args = every prompts-*.json)

Checks JSON shape, unique ids across all files, valid tags, a minimum number of answers,
that no spelling (name or alias) inside one question points at two different answers, and that
"rhymes with" questions only hold single words (hyphens are fine, spaces are not) and none of their "wrong" words.
Questions newer than proofs/older-ids.txt must also pass prompt_proof.py; NEW_PROMPTS.md explains how.
"""
import glob
import json
import os
import sys

import prompt_proof
import server
from server import ERAS, MIN_ANSWERS, ONE_WORD, norm

ROOT = os.path.dirname(os.path.abspath(__file__))
WANT = 12   # new questions should have at least this many answers


def read(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        data = {"cat": "general", "prompts": data}
    return data


def main():
    every = sorted(glob.glob(os.path.join(ROOT, "prompts-*.json")))
    targets = [os.path.abspath(a) for a in sys.argv[1:]] or every
    with open(os.path.join(ROOT, "aliases.json"), encoding="utf-8") as f:
        shared = json.load(f)
    tags, owner, problems, loaded = {}, {}, [], {}
    for path in every:
        try:
            loaded[path] = read(path)
        except (ValueError, OSError) as e:
            if path in targets:
                problems.append(f"{os.path.basename(path)}: cannot parse: {e}")
            continue
        data = loaded[path]
        for group in data.get("filters", []):
            tags.setdefault(data["cat"], set()).update(t[0] for t in group["tags"])
        for p in data.get("prompts", []):
            if p.get("id") in owner and path in targets:
                problems.append(f"{p['id']}: id already used in {os.path.basename(owner[p['id']])}")
            owner.setdefault(p.get("id"), path)

    total = 0
    for path in targets:
        data = loaded.get(path)
        if not data:
            continue
        name = os.path.basename(path)
        for p in data["prompts"]:
            pid = p.get("id", "?")
            total += 1
            if not p.get("text") or not isinstance(p.get("answers"), list):
                problems.append(f"{name} {pid}: needs text and answers")
                continue
            bad = set(p.get("tags", [])) - tags.get(data["cat"], set())
            if bad:
                problems.append(f"{name} {pid}: unknown tags {sorted(bad)}")
            if data["cat"] != "general" and not p.get("tags"):
                problems.append(f"{name} {pid}: needs tags")
            answers = [[a] if isinstance(a, str) else a for a in p["answers"]]
            if len(answers) < MIN_ANSWERS:
                problems.append(f"{name} {pid}: only {len(answers)} answers, will be skipped by the game")
            elif len(answers) < WANT:
                print(f"note  {name} {pid}: {len(answers)} answers (aim for {WANT}+)")
            if p.get("eras"):   # per-answer decades for era versions of a broad question
                names = {a[0] for a in answers}
                if "{era}" not in p.get("eraText", ""):
                    problems.append(f"{name} {pid}: eras needs an eraText containing {{era}}")
                if set(p.get("tags", [])) & set(ERAS):
                    problems.append(f"{name} {pid}: a question with eras must not carry era tags itself")
                for n, es in p["eras"].items():
                    if n not in names:
                        problems.append(f"{name} {pid}: eras names '{n}', which is not an answer")
                    elif not es or set(es) - set(ERAS):
                        problems.append(f"{name} {pid}: bad decades for '{n}': {es}")
                undated = len(names - set(p["eras"]))
                if undated:
                    print(f"note  {name} {pid}: {undated} answers have no decade")
            if ONE_WORD.search(p["text"]):
                for s in (s for a in answers for s in a if len(s.split()) > 1):
                    problems.append(f"{name} {pid}: '{s}' is more than one word; rhyming questions take single words only")
                ruled_out = {norm(w) for w in p.get("wrong", [])}
                for s in (s for a in answers for s in a if norm(s) in ruled_out):
                    problems.append(f"{name} {pid}: '{s}' is in the question's wrong list (it doesn't rhyme, or just repeats the word)")
            keys = {}
            for a in answers:   # canonical names first, exactly as the game does
                keys.setdefault(norm(a[0]), a[0])
            for a in answers:
                if keys.get(norm(a[0])) != a[0]:
                    problems.append(f"{name} {pid}: '{a[0]}' duplicates '{keys[norm(a[0])]}'")
                for alias in a[1:] + shared.get(a[0], []):
                    k = norm(alias)
                    if not k:
                        problems.append(f"{name} {pid}: empty alias on '{a[0]}'")
                    elif keys.setdefault(k, a[0]) != a[0]:
                        problems.append(f"{name} {pid}: alias '{alias}' of '{a[0]}' also matches '{keys[k]}'")
    let_off = prompt_proof.older()
    new = [(os.path.basename(path), p) for path in targets if path in loaded for p in loaded[path]["prompts"]
           if p.get("id") not in let_off and p.get("text") and isinstance(p.get("answers"), list)]
    if new:
        server.load_prompts()
        for name, p in new:
            wrong, notes = prompt_proof.check(p)
            problems += [f"{name} {p['id']}: {w}" for w in wrong]
            for n in notes:
                print(f"note  {name} {p['id']}: {n}")
    for line in problems:
        print("ERROR", line)
    print(f"{total} questions checked, {len(problems)} errors")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()

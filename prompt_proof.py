#!/usr/bin/env python3
"""The proof every new question needs before it can go in the game. The steps are in NEW_PROMPTS.md.

  python prompt_proof.py check [id ...]              check proofs (no ids = every question that needs one)
  python prompt_proof.py sheet ID OUT.json           write the sheet both judges work from: answers and traps, shuffled
  python prompt_proof.py judged ID SHEET ONE TWO     store both judges' verdicts: {"1": "yes", "2": "no", ...}
  python prompt_proof.py add ID "Answer" URL URL     record the two sources for an answer added later

Questions listed in proofs/older-ids.txt were written before this existed and are let off. Never add to that list.

proofs/<id>.json holds:
  text      the question exactly as judged
  rule      what counts and what does not, including the awkward cases
  kind      "closed" (a finite list that can be looked up) or "open" (slang, foods, things in a kitchen)
  sources   [{"url": ..., "names": [every name that page gives]}, ...] from at least two different sites
  guesses   [[...], [...]] what two helpers wrote after seeing only the question
  gaps      {"section": [names found missing]} from a helper who saw the merged list and searched it section by
            section (each decade, channel, country, variety, brand...). Open questions need at least 6 sections.
  gap_rounds  how many new answers each gap search added, e.g. [94, 21, 3]. Open questions repeat the search, with a
            fresh helper each time, until one adds no more than 5% of the list.
  traps     tempting wrong answers, at least 8
  rejected  {"name": "why it does not count"} for anything in sources or guesses that was left out
  judges    filled in by the judged command: one fair judge, one trying to prove each answer wrong
  settled   {"answer": "why it stays, with a web address"} where the judges disagreed and it was looked up
  recheck   "never", or the date (YYYY-MM-DD) the list could next go out of date
"""
import datetime
import json
import os
import random
import re
import sys
from urllib.parse import urlparse

import server

ROOT = os.path.dirname(os.path.abspath(__file__))
PROOFS = os.path.join(ROOT, "proofs")
MIN_TRAPS = 8
MIN_SECTIONS = 6
MIN_GUESSES = 15    # fewer than this from a blind helper is not a real attempt, unless the whole list is short
NEEDED = ("text", "rule", "kind", "sources", "guesses", "traps", "rejected", "judges", "recheck")


def older():
    with open(os.path.join(PROOFS, "older-ids.txt"), encoding="utf-8") as f:
        return set(f.read().split())


def proof_path(pid):
    return os.path.join(PROOFS, pid + ".json")


def read_proof(pid):
    with open(proof_path(pid), encoding="utf-8") as f:
        return json.load(f)


def write_proof(pid, proof):
    with open(proof_path(pid), "w", encoding="utf-8", newline="\n") as f:
        json.dump(proof, f, ensure_ascii=False, indent=1)
        f.write("\n")


def groups(p):
    return [[a] if isinstance(a, str) else list(a) for a in p["answers"]]


def site(url):
    """en.wikipedia.org and simple.wikipedia.org are one site, and so are www.bbc.co.uk and news.bbc.co.uk."""
    parts = (urlparse(url).hostname or "").lower().split(".")
    keep = 3 if len(parts) > 2 and len(parts[-1]) == 2 and len(parts[-2]) <= 3 else 2
    return ".".join(parts[-keep:])


def twin_key(name):
    """Names that share this are probably the same thing listed twice: word order, plurals, brackets, joining words."""
    words = server.norm(re.sub(r"\(.*?\)", " ", name)).split()
    words = [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words]
    return " ".join(sorted(w for w in words if w not in ("the", "a", "an", "of", "and"))) or server.norm(name)


def lint(p):
    """Faults that need no outside knowledge. These are the shapes the answer checks kept finding."""
    out, seen = [], {}
    distinct = {server.norm(x) for x in p.get("distinct", [])}
    letter = re.search(r"\b(?:beginning|starting|begins|starts) with (?:the letter )?['\"]?([A-Z])\b", p["text"])
    names = [g[0] for g in groups(p)]
    for g in groups(p):
        for s in g:
            if s.count("(") != s.count(")") or re.search(r"\(\s*\)|\b(disambiguation|born \d{4})\b", s):
                out.append(f"'{s}' looks like a leftover piece of a page title")
            if letter and server.norm(s) and server.norm(s)[0] != letter.group(1).lower():
                out.append(f"'{s}' does not begin with {letter.group(1)}")
        k = twin_key(g[0])
        if k in seen and server.norm(g[0]) not in distinct:
            out.append(f"'{g[0]}' and '{seen[k]}' look like the same answer twice (if not, list one in \"distinct\")")
        seen.setdefault(k, g[0])
    keys = [server.norm(n) for n in names]
    if len(keys) >= 12 and sum(a <= b for a, b in zip(keys, keys[1:])) >= 0.9 * (len(keys) - 1):
        out.append("answers are in alphabetical order; they must run from most to least obvious")
    return out


def check(p, today=None):
    """Return (problems, notes) for one new question. server.load_prompts() must have run."""
    pid, notes = p["id"], []
    if not os.path.exists(proof_path(pid)):
        return ["has no proof. New questions need one: see NEW_PROMPTS.md"], notes
    try:
        proof = read_proof(pid)
    except ValueError as e:
        return [f"proof cannot be read: {e}"], notes
    missing = [k for k in NEEDED if k not in proof]
    if missing:
        return [f"proof is missing {', '.join(missing)}"], notes
    out = lint(p)
    if proof["text"] != p["text"]:
        out.append("the question's wording changed after it was judged, so it must be judged again")
    if len(proof["rule"]) < 40:
        out.append("the rule must say what counts and what does not")
    if proof["kind"] not in ("open", "closed"):
        out.append("kind must be open or closed")
    if len({site(s["url"]) for s in proof["sources"]} - {""}) < 2:
        out.append("needs sources from at least two different sites")
    if len(proof["guesses"]) < 2:
        out.append("needs two blind guess lists")
    short = min(MIN_GUESSES, len(p["answers"]) * 3 // 4)
    if any(len(g) < short for g in proof["guesses"]):
        out.append(f"a blind guess list has fewer than {short} names")

    gaps = proof.get("gaps", {})
    if proof["kind"] == "open" and len(gaps) < MIN_SECTIONS:
        out.append(f"open questions need a gap search over at least {MIN_SECTIONS} sections (an empty list is fine)")

    rounds = proof.get("gap_rounds", [])
    if proof["kind"] == "open" and (not rounds or rounds[-1] > 0.05 * len(p["answers"])):
        out.append("the last gap search still found plenty (or was not recorded): run another with a fresh helper")

    # 1. No gaps: every name a source or a blind helper came up with is an answer, or is turned down with a reason.
    rejected = {server.norm(k): why for k, why in proof["rejected"].items()}
    for label, names in [(s["url"], s["names"]) for s in proof["sources"]] + \
                        [("a blind helper", g) for g in proof["guesses"]] + \
                        [(f"the gap search, {k}", g) for k, g in gaps.items()]:
        for n in names:
            hit = server.match(pid, n)
            why = rejected.get(server.norm(n))
            if not hit and not why:
                out.append(f"MISSING '{n}' (from {label}): add it, or say in rejected why it does not count")
            elif hit and why:
                out.append(f"'{n}' is rejected ({why}) but the game accepts it as '{hit}'")

    # 2. Nothing wrong gets in: the traps must miss.
    if len(proof["traps"]) < MIN_TRAPS:
        out.append(f"needs at least {MIN_TRAPS} traps")
    for t in proof["traps"]:
        hit = server.match(pid, t)
        if hit:
            out.append(f"WRONG ANSWER ACCEPTED: '{t}' counts as '{hit}'")

    # 3. Every answer is backed up, and passed by a judge who proved they were paying attention.
    backing = {}
    for s in proof["sources"]:
        for n in s["names"]:
            backing.setdefault(server.match(pid, n), set()).add(site(s["url"]))
    for i, g in enumerate(proof["guesses"]):
        for n in g:
            backing.setdefault(server.match(pid, n), set()).add(f"blind helper {i}")
    for g in gaps.values():
        for n in g:
            backing.setdefault(server.match(pid, n), set()).add("blind helper gaps")
    later = proof.get("later", {})
    settled, judges = proof.get("settled", {}), proof["judges"]
    if len(judges) != 2:
        out.append("needs two separate judges")
    for i, j in enumerate(judges, 1):
        caught, fooled = j.get("traps_caught", 0), j.get("traps_missed", [])
        if caught < MIN_TRAPS or len(fooled) > 0.15 * (caught + len(fooled)):
            out.append(f"judge {i} missed too many traps ({', '.join(fooled) or 'none were set'}): judge it again")
    for g in groups(p):
        name = g[0]
        got = backing.get(name, set())
        real = {x for x in got if not x.startswith("blind helper")}
        if name in later:
            if len({site(u) for u in later[name]} - {""}) < 2:
                out.append(f"'{name}' was added later and needs two sources from different sites")
            continue
        verdicts = [j["answers"][name] for j in judges if name in j.get("answers", {})]
        if len(verdicts) < len(judges) or not verdicts:
            out.append(f"UNCHECKED '{name}': the judges have not seen it. Judge it, or use: "
                       f"python prompt_proof.py add {pid} \"{name}\" URL URL")
            continue
        says = [v["says"] for v in verdicts]
        # One yes and one unsure is a loose but true fit, and those stay in. Anything worse has to be looked up.
        if ("no" in says or "yes" not in says) and "http" not in settled.get(name, ""):
            out.append(f"the judges said {' and '.join(says)} to '{name}': take it out, or look it up and put why in settled")
        new = [a for a in g[1:] if any(a not in v["saw"] for v in verdicts)]
        if new:
            out.append(f"'{name}' now also accepts {new}, which the judges never saw")
        enough = len(real) >= 2 if proof["kind"] == "closed" else (len(real) >= 1 or len(got) >= 2)
        if not enough:
            out.append(f"UNPROVEN '{name}': needs " + ("two sites" if proof["kind"] == "closed"
                                                       else "one site, or two of the helpers"))
    if proof["recheck"] != "never":
        try:
            if datetime.date.fromisoformat(proof["recheck"]) <= (today or datetime.date.today()):
                notes.append(f"list was due another look on {proof['recheck']}")
        except ValueError:
            out.append("recheck must be never or a date like 2027-01-31")
    return out, notes


def all_prompts():
    import glob
    for path in sorted(glob.glob(os.path.join(ROOT, "prompts-*.json"))):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        yield from (data if isinstance(data, list) else data["prompts"])


def make_sheet(p, traps, seed=None):
    """Answers and traps mixed together. The judges are told only that right and wrong are mixed."""
    items = [{"name": g[0], "also": g[1:]} for g in groups(p)] + [{"name": t, "also": []} for t in traps]
    random.Random(seed).shuffle(items)
    return {"question": p["text"], "items": {str(i): x for i, x in enumerate(items, 1)}}


def score(sheet, verdicts, traps):
    traps = set(traps)
    gaps = [n for n in sheet["items"] if verdicts.get(n) not in ("yes", "no", "unsure")]
    if gaps:
        raise SystemExit(f"no verdict for {len(gaps)} items, e.g. {gaps[:5]}")
    answers, missed, caught = {}, [], 0
    for n, x in sheet["items"].items():
        if x["name"] in traps:
            if verdicts[n] == "yes":
                missed.append(x["name"])
            else:
                caught += 1
        else:
            answers[x["name"]] = {"says": verdicts[n], "saw": x["also"]}
    return {"on": datetime.date.today().isoformat(), "traps_caught": caught, "traps_missed": missed, "answers": answers}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("check", "sheet", "judged", "add"):
        raise SystemExit(__doc__)
    cmd, args = sys.argv[1], sys.argv[2:]
    prompts = {p["id"]: p for p in all_prompts()}
    if cmd == "check":
        server.load_prompts()
        ids = args or sorted(set(prompts) - older())
        bad = 0
        for pid in ids:
            problems, notes = check(prompts[pid]) if pid in prompts else (["no such question"], [])
            bad += bool(problems)
            print(f"{'FAIL' if problems else 'ok  '} {pid}")
            for line in problems + ["note: " + n for n in notes]:
                print("     ", line)
        print(f"{len(ids)} checked, {bad} failed")
        sys.exit(1 if bad else 0)
    pid = args[0]
    proof = read_proof(pid)
    if cmd == "sheet":
        with open(args[1], "w", encoding="utf-8") as f:
            json.dump({**make_sheet(prompts[pid], proof["traps"]), "rule": proof["rule"]}, f, ensure_ascii=False, indent=1)
    elif cmd == "judged":
        sheet, *verdicts = [json.load(open(a, encoding="utf-8")) for a in args[1:4]]
        proof["judges"] = [score(sheet, v, proof["traps"]) for v in verdicts]
        write_proof(pid, proof)
    else:
        proof.setdefault("later", {})[args[1]] = args[2:]
        write_proof(pid, proof)


if __name__ == "__main__":
    main()

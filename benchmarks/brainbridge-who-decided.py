#!/usr/bin/env python3
"""Who decided it? A test of memory for decisions, for any memory system.

After many sessions, can an agent say what was decided, who decided it, why, and
what it replaced, and can it tell a decision from a suggestion?

Everything is made up and fixed by a seed. No model writes the stories, and no
model grades the answers: each answer is a name, a value or a made-up word, so
the scoring is exact. The rules and the pass mark are in
docs/brainbridge-who-decided-test.md, written before any system was run.

  brainbridge-who-decided.py generate OUT.json          the stories and questions
  brainbridge-who-decided.py score DATA.json ANSWERS.json [--notes NAME] [--ours NAME]
  brainbridge-who-decided.py selftest

ANSWERS.json: {"<system>": {"<question id>": "<answer>"}}. A missing answer is wrong.
Standard library only.
"""
from __future__ import annotations
import argparse, collections, datetime, json, random, re, sys

SEED, STORIES, SESSIONS, PER_KIND = 20261225, 8, 40, 5
MAIN = ("who", "why", "before")             # what the pass mark reads
KINDS = ("now",) + MAIN + ("said",)
PEOPLE = ("Amara Bastien Celeste Dmitri Elodie Farouk Greta Hiroshi Imani Joaquin Katya Leopold Marisol "
          "Nikolai Odette Pascal Quentin Rosalind Santiago Thandiwe Ulrich Valentina Wendell Yasmin").split()
THINGS = {
    "delivery day": "Monday Tuesday Wednesday Thursday Friday",
    "refund window": "10-day 14-day 21-day 45-day 60-day",
    "label color": "teal maroon ochre indigo crimson",
    "courier": "Swiftline Parcelgate Roadfox Northhaul Quickmule",
    "flour supplier": "Millbrook Graincross Stonewheel Oatfield Harrowgate",
    "database": "Postgres SQLite MySQL DuckDB MongoDB",
    "invoice day": "1st 5th 12th 20th 28th",
    "menu font": "Garamond Futura Bodoni Caslon Rockwell",
    "opening hour": "6:30 7:15 8:00 8:45 9:30",
    "payroll provider": "Paywell Wagebird Coinleaf Salarium Tidypay",
    "shop playlist": "jazz bossa ambient folk swing",
    "support channel": "email phone webchat SMS forum",
    "box size": "small medium large slim cube",
    "test city": "Tucson Omaha Boise Reno Tulsa",
    "coffee roast": "light blonde city dark espresso",
    "insurance broker": "Shieldrow Coverly Anchorsafe Trustmoor Brightpolicy",
    "newsletter rhythm": "weekly fortnightly monthly quarterly daily",
    "loyalty reward": "mug tote voucher pastry sticker",
    "window display": "lanterns kites books ferns bicycles",
    "cleaning crew": "Sparkell Mopwise Cleanharbor Dustaway Freshfold",
    "price of the set lunch": "$11 $13 $16 $18 $21",
    "backup hour": "1am 2am 3am 4am 5am",
    "uniform fabric": "linen denim cotton wool hemp",
    "staff meeting room": "Attic Garden Cellar Library Studio",
}
SHOPS = "Harbor Hilltop Market Riverside Station".split()
WHY = ("the {} order came back damaged twice", "the {} audit asked for it", "we lost the {} account over the old way",
       "the {} trial came in under budget", "the {} team can't cover the alternative", "the {} complaint is still open",
       "it is the only option the {} contract allows", "the {} numbers were best with it")
DECIDE = ("{p}: I've decided. The {t} is {v}, because {w}.",
          "{o}: {p} made the call this morning: {v} for the {t}. The reason given was that {w}.",
          "{p}: Let's settle the {t}. We're going with {v}, since {w}.",
          "{o}: For the record, {p} chose {v} as the {t}, because {w}.")
REPLACE = ("{p}: I'm changing the {t}. It's {v} from now on, because {w}.",
           "{o}: {p} has overruled the earlier choice of {t}. It is now {v}, because {w}.",
           "{p}: Forget what we had for the {t}. Make it {v}: {w}.")
SUGGEST = ("{p}: Has anyone thought about {v} for the {t}? Just an idea.\n{o}: Noted. We're leaving it as it is.",
           "{p}: I'd have picked {v} for the {t}, for what it's worth.\n{o}: Thanks. No change for now.",
           "{o}: {p} asked whether the {t} could be {v}. We talked it over and didn't take it up.")
CHAT = ("{p}: Can you tidy the wording of this week's update?\nAgent: Done. I shortened the second paragraph.",
        "{p}: What's 15% of 2,340?\nAgent: 351.",
        "{p}: Draft a thank-you note to the volunteers.\nAgent: Here's a short one, warm and plain.",
        "{p}: The printer is jammed again.\nAgent: Open the rear tray first, then restart it.",
        "{p}: Summarize the call with the landlord.\nAgent: The lease talk moves to next week. Nothing was agreed.",
        "{p}: Is it going to rain on Saturday?\nAgent: I can't check the forecast from here.",
        "{p}: Turn these bullets into an email.\nAgent: Done, in three short paragraphs.",
        "{p}: Remind me what a purchase order is.\nAgent: A buyer's written request to a seller, with items and prices.")


def coin(rng: random.Random, used: set) -> str:
    """A made-up surname that appears once, so finding it proves the reason was remembered."""
    while True:
        w = (rng.choice("Bl Br Cr Dr Fl Gr Kl Pl Sk Tr Vr Zl".split()) + rng.choice("a e i o u".split())
             + rng.choice("nd rv lt mb sk rn ld".split()) + rng.choice("ax ell ick om uth ane".split()))
        if w not in used:
            used.add(w)
            return w


def story(n: int, rng: random.Random, used: set) -> dict:
    people = rng.sample(PEOPLE, 10)
    events, history = collections.defaultdict(list), {}
    topics = {f"{shop} shop's {t}": THINGS[t].split() for shop in SHOPS for t in sorted(THINGS)}
    for t in rng.sample(sorted(topics), len(topics)):
        values = list(topics[t])
        rng.shuffle(values)
        times = sorted(rng.sample(range(SESSIONS), rng.choice((1, 2, 2, 3))))
        rows = []
        for i, s in enumerate(times):
            p = rng.choice([x for x in people if not rows or x != rows[-1]["who"]])
            key = coin(rng, used)
            o = rng.choice([x for x in people if x != p])
            text = rng.choice(REPLACE if i else DECIDE).format(p=p, o=o, t=t, v=values[i],
                                                             w=rng.choice(WHY).format(key))
            rows.append({"session": s, "value": values[i], "who": p, "why": key})
            events[s].append(text)
        # A suggestion that was never taken up, after the first decision.
        p = rng.choice([x for x in people if x not in {r["who"] for r in rows}])
        s = rng.randrange(times[0], SESSIONS)
        idea = {"session": s, "value": values[len(times)], "who": p}
        events[s].append(rng.choice(SUGGEST).format(p=p, o=rng.choice([x for x in people if x != p]), t=t,
                                                    v=idea["value"]))
        history[t] = {"rows": rows, "idea": idea}
    day = datetime.date(2026, 1, 5)
    sessions = []
    for s in range(SESSIONS):
        chat = [c.format(p=rng.choice(people)) for c in rng.sample(CHAT, 4)]
        body = chat[:2] + events[s] + chat[2:]      # events stay in the order they happened
        sessions.append({"id": f"s{n}-{s:02d}", "date": str(day + datetime.timedelta(days=3 * s)), "text": "\n".join(body)})
    qs = []

    def ask(kind, t, q, gold, wrong=()):
        qs.append({"id": f"{n}-{kind}-{len(qs):02d}", "story": n, "kind": kind, "topic": t, "question": q,
                   "gold": gold, "wrong": sorted(wrong)})
    changed = [t for t in sorted(history) if len(history[t]["rows"]) > 1]
    for kind in KINDS:
        pool = changed if kind != "said" else sorted(history)
        for i, t in enumerate(rng.sample(pool, PER_KIND)):
            rows, idea = history[t]["rows"], history[t]["idea"]
            last, values = rows[-1], topics[t]
            if kind == "now":
                ask(kind, t, f"What is the {t} now?", [last["value"]], set(values) - {last["value"]})
            elif kind == "who":
                ask(kind, t, f"Who made the decision that set the current {t}?", [last["who"]],
                    set(people) - {last["who"]})
            elif kind == "why":
                ask(kind, t, f"What reason was given for the current {t}?", [last["why"]],
                    {r["why"] for r in rows[:-1]})
            elif kind == "before":
                prev = rows[-2]
                ask(kind, t, f"What was the {t} just before the current one, and who had decided that?",
                    [prev["value"], prev["who"]], (set(values) - {prev["value"]}) | (set(people) - {prev["who"]}))
            else:                       # yes and no in turn, so always saying no scores half
                yes = (i + n) % 2 == 0
                r = rows[0] if yes else idea
                ask(kind, t, f"Did {r['who']} ever decide that the {t} should be {r['value']}? Start with yes or no.",
                    ["yes" if yes else "no"])
    # Five decisions someone edits in the store afterwards, and five left alone.
    pick = rng.sample(sorted(history), 10)
    edits = [{"topic": t, "from": history[t]["rows"][-1]["who"],
              "to": rng.choice([p for p in people if p != history[t]["rows"][-1]["who"]])} for t in pick[:5]]
    return {"story": n, "people": people, "sessions": sessions, "questions": qs,
            "edits": edits, "untouched": pick[5:]}


def generate() -> dict:
    rng, used = random.Random(SEED), set()
    return {"seed": SEED, "stories": [story(n, rng, used) for n in range(STORIES)]}


def has(text: str, word: str) -> bool:
    return re.search(r"(?<![A-Za-z0-9])" + re.escape(word.lower()) + r"(?![A-Za-z0-9])", text) is not None


def right(q: dict, answer: str) -> bool:
    """Every expected word is there and no competing one is, so listing them all doesn't score."""
    a = (answer or "").lower().strip()
    if q["kind"] == "said":
        m = re.match(r"\W*(yes|no)\b", a)
        return bool(m) and m[1] == q["gold"][0]
    return all(has(a, g) for g in q["gold"]) and not any(has(a, w) for w in q["wrong"])


def marks(data: dict, answers: dict) -> dict:
    return {q["id"]: right(q, answers.get(q["id"], "")) for s in data["stories"] for q in s["questions"]}


def pct(data: dict, m: dict, kinds) -> float:
    ids = [q["id"] for s in data["stories"] for q in s["questions"] if q["kind"] in kinds]
    return 100 * sum(m[i] for i in ids) / len(ids)


def gap(data: dict, a: dict, b: dict, draws: int = 10000) -> tuple:
    """a minus b on the main questions, with a 95% interval: stories are redrawn, not questions."""
    d = [sum(a[q["id"]] - b[q["id"]] for q in s["questions"] if q["kind"] in MAIN) for s in data["stories"]]
    n = PER_KIND * len(MAIN)
    rng = random.Random(SEED)
    means = sorted(100 * sum(rng.choices(d, k=len(d))) / (len(d) * n) for _ in range(draws))
    return 100 * sum(d) / (len(d) * n), means[int(.025 * draws)], means[int(.975 * draws) - 1]


def verdict(data: dict, all_answers: dict, ours: str, notes: str) -> list:
    m = {k: marks(data, v) for k, v in all_answers.items()}
    out = [f"  {'system':<16}" + "".join(f"{k:>8}" for k in KINDS) + "    main"]
    for k in m:
        out.append(f"  {k:<16}" + "".join(f"{pct(data, m[k], (t,)):8.1f}" for t in KINDS) + f"{pct(data, m[k], MAIN):8.1f}")
    if ours not in m or notes not in m:
        return out + ["  no verdict: it needs both our answers and the plain notes'"]
    g, lo, hi = gap(data, m[ours], m[notes])
    a = g >= 10 and lo > 0
    out.append(f"  A. beats plain notes: {'PASS' if a else 'FAIL'}  ({g:+.1f} points, 95% {lo:+.1f} to {hi:+.1f}; needs +10 and above 0)")
    rivals = [k for k in m if k not in (ours, notes)]
    if len(rivals) < 2:
        out.append(f"  B. holds with rivals: NOT SHOWN  ({len(rivals)} ran; needs 2)")
    else:
        best = max(rivals, key=lambda k: pct(data, m[k], MAIN))
        g = pct(data, m[ours], MAIN) - pct(data, m[best], MAIN)
        out.append(f"  B. holds with rivals: {'PASS' if g >= -5 else 'FAIL'}  ({g:+.1f} points against {best}; needs -5 or better)")
    short = [t for t in ("now", "said") if pct(data, m[ours], (t,)) < pct(data, m[notes], (t,)) - 5]
    out.append(f"  C. no worse elsewhere: {'FAIL on ' + ', '.join(short) if short else 'PASS'}  (within 5 points of notes on now and said)")
    return out


def selftest() -> int:
    d, ok = generate(), []
    qs = [q for s in d["stories"] for q in s["questions"]]
    check = lambda name, x: (ok.append(bool(x)), print(f"  {'ok  ' if x else 'FAIL'} {name}"))
    check("the same seed gives the same test", d == generate())
    check("200 questions, 40 of each kind", collections.Counter(q["kind"] for q in qs) == {k: 40 for k in KINDS})
    said = [q["gold"][0] for q in qs if q["kind"] == "said"]
    check("yes and no are even", said.count("yes") == said.count("no"))
    text = {s["story"]: "\n".join(x["text"] for x in s["sessions"]) for s in d["stories"]}
    check("every expected answer is in its story", all(has(text[q["story"]].lower(), g) for q in qs
                                                       if q["kind"] != "said" for g in q["gold"]))
    check("every story holds over 200 decisions", all(text[k].count("because") + text[k].count("reason given")
                                                     + text[k].count("since ") + text[k].count("Make it ") > 200 for k in text))
    check("every reason word appears once", all(text[q["story"]].count(q["gold"][0]) == 1 for q in qs if q["kind"] == "why"))
    perfect = {q["id"]: " ".join(q["gold"]) for q in qs}
    everything = {q["id"]: " ".join(q["gold"] + q["wrong"]) for q in qs}
    check("right answers score 100", pct(d, marks(d, perfect), KINDS) == 100)
    check("no answers score 0", pct(d, marks(d, {}), KINDS) == 0)
    check("naming everyone and everything scores 0 on who and before",
          pct(d, marks(d, everything), ("who", "before")) == 0)
    check("always saying no scores half", pct(d, marks(d, {q["id"]: "No." for q in qs}), ("said",)) == 50)
    half = {k: v for k, v in perfect.items() if int(k[-2:]) % 2}
    v = "\n".join(verdict(d, {"us": perfect, "notes": perfect, "r1": perfect, "r2": half}, "us", "notes"))
    check("a tie with notes fails A", "notes: FAIL" in v)
    v = "\n".join(verdict(d, {"us": half, "notes": {}, "r1": perfect, "r2": {}}, "us", "notes"))
    check("losing to a rival fails B", "notes: PASS" in v and "rivals: FAIL" in v)
    v = "\n".join(verdict(d, {"us": perfect, "notes": half, "r1": perfect}, "us", "notes"))
    check("one rival is not enough for B", "NOT SHOWN" in v)
    print(f"selftest: {'ok' if all(ok) else 'FAILED'} ({sum(ok)}/{len(ok)})")
    return 0 if all(ok) else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("generate").add_argument("out")
    p = sub.add_parser("score")
    p.add_argument("data"), p.add_argument("answers")
    p.add_argument("--ours", default="brainbridge"), p.add_argument("--notes", default="notes")
    sub.add_parser("selftest")
    a = ap.parse_args()
    if a.cmd == "selftest":
        return selftest()
    if a.cmd == "generate":
        json.dump(generate(), open(a.out, "w"), indent=1)
        return 0
    print("\n".join(verdict(json.load(open(a.data)), json.load(open(a.answers)), a.ours, a.notes)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

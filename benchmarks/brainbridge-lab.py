#!/usr/bin/env python3
"""BrainBridge Lab: does an idea about how brains remember make this memory better?

Brain science gives ideas, not proof that they help software. So every idea
here is written as a prediction that can fail, and is run the same way:

  1. THE MOMENTS. When an entry was written, its author often linked an older
     entry ([[name]]) or replaced one (supersedes). Each is a moment when we
     know which older memory belonged in mind. The new entry, with its links
     removed, is the cue. Only entries alive at that moment can be recalled.
  2. THE BASELINE. The rare-word match BrainBridge already uses.
  3. THE IDEA. The baseline's score plus weight * the idea's signal.
  4. THE PLACEBO. The same idea with its signal shuffled among the entries, so
     it has the same numbers and none of the meaning. Tuned just as hard.
  5. THE VERDICT. The weight is chosen on half the moments and scored on the
     other half, then the halves trade places. KEEP needs a gain over the
     baseline AND over the placebo whose interval stays above zero. The
     interval is widened for the number of ideas tried at once, so trying more
     ideas makes each harder to keep. HARM is the reverse. Else UNPROVEN.
  6. MORE THAN ONE BRAIN. A gain that lives in a single brain is that owner's
     habit, not a law of memory. KEEP also needs a gain in at least two brains
     of 15 moments or more, and clear harm in none; else ONE BRAIN. The first
     idea to win here, activation, failed this: one author linked the same few
     entries whatever the subject, and in the next brain it did damage.

Two cues: `whole`, everything the new entry says, and `said`, only the words a
person is quoted as saying in it. The second is closer to a real message, and
harder.

What it can't show: the authors were agents, and an agent links what it had
just written, so ideas that favour the recent are flattered. `--apart 24`
hides everything written in the day before, which takes that away. An idea
that wins here has earned a trial with a person, nothing more.

  brainbridge-lab.py run [--owners a,b] [--json FILE]   on brains you may read
  brainbridge-lab.py confirm IDEA WEIGHT --except a,b   one idea, untuned, on brains
                                                        it was not found on
  brainbridge-lab.py ideas                              the register, triaged
  brainbridge-lab.py selftest                           on a made-up brain

No model, no network. It writes nothing to any brain and prints only counts
and scores, never what an entry says.
"""
from __future__ import annotations

import argparse, datetime as dt, hashlib, importlib.util, json, math, os, random, re, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
IDEAS = HERE / "brainbridge-lab-ideas.json"
LINK = re.compile(r"\[\[([^\]]+)\]\]")
WEIGHTS = (0.0, 0.05, 0.1, 0.2, 0.4, 0.8, 1.6)
SHAMS = 5            # shuffles per placebo; one alone can be lucky
BOOT = 2000
WORDS_KEPT = 12      # a cue is a whole entry, so more of its rare words count than a chat message's four


def load_brainbridge():
    path = Path(os.environ.get("BRAINBRIDGE_PY") or next(p for p in (HERE / "brainbridge.py", HERE.parent / "brainbridge.py") if p.exists()))
    spec = importlib.util.spec_from_file_location("brainbridge", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["brainbridge"] = module
    spec.loader.exec_module(module)
    return module


# Common words, and the few that turn up in nearly every entry of the brains run 1 read, a name among them.
STOP = frozenset("""a an and are as at be been but by can could did do does for from had has have he her his how i if in into is it
its me my no not of on or our she so than that the their them then there these they this to was we were what when where which who
why will with would you your erik agent session source saved why how apply""".split())


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9][a-z0-9'-]{2,}", text.lower()) if w not in STOP}


def said(e: dict) -> str:
    """The words in quotation marks: what a person said, as the entry's author copied it."""
    return " ".join(re.findall(r"[\"“]([^\"”]{8,})[\"”]", f"{e['text']} {e.get('source') or ''}"))


def when(e: dict) -> float:
    return dt.datetime.fromisoformat(e["at"].replace("Z", "+00:00")).timestamp()


# ── The moments ────────────────────────────────────────────────────────────

class Brain:
    """One brain's entries in the order written, with what each one points back to."""

    def __init__(self, records: list[dict], default_name, cue: str = "whole", apart: float = 0.0):
        self.entries = sorted((r for r in records if r.get("text") and not r.get("amends") and not r.get("retires")
                               and r.get("visibility") != "private" and not r.get("between")), key=when)
        self.at = [when(e) for e in self.entries]
        self.apart = apart * 3600
        place: dict[str, int] = {}
        for i, e in enumerate(self.entries):
            for key in (e.get("name"), default_name(e), e["id"]):
                if key:
                    place[key] = i
        self.words, self.cue, self.back, self.replaced = [], [], [], {}
        for i, e in enumerate(self.entries):
            self.words.append(words(LINK.sub(" ", f"{e.get('title', '')} {e.get('hook') or ''} {e['text']}")))
            self.cue.append(self.words[-1] if cue == "whole" else words(LINK.sub(" ", said(e))))
            targets = {place[n.strip()] for n in LINK.findall(e["text"]) if n.strip() in place}
            old = place.get(e.get("supersedes") or "")
            if old is not None:
                targets.add(old)
                self.replaced[old] = i
            self.back.append({t for t in targets if t < i})
        for r in records:                            # a retired entry stops being recallable when it was retired
            if r.get("retires") in place:
                j = place[r["retires"]]
                self.replaced.setdefault(j, next((k for k, t in enumerate(self.at) if t >= when(r)), len(self.entries)))

    def alive(self, i: int) -> list[int]:
        return [j for j in range(i) if self.replaced.get(j, i) >= i and self.at[j] < self.at[i] - self.apart]


class Moment:
    """Entry `i` being written: what could be recalled, what should be, and how the baseline ranks it."""

    def __init__(self, brain: Brain, i: int, order: int = 0):
        self.brain, self.i, self.pool = brain, i, brain.alive(i)
        self.want = brain.back[i] & set(self.pool)
        df: dict[str, int] = {}
        for j in self.pool:
            for w in brain.words[j]:
                df[w] = df.get(w, 0) + 1
        n = len(self.pool)
        scale = math.log(n + 1) or 1.0
        rare = {w: max(0.0, math.log((n + 1) / (df[w] + 0.5)) / scale) for w in brain.cue[i] if w in df}
        self.base = [sum(sorted((rare[w] for w in brain.words[j] & rare.keys()), reverse=True)[:WORDS_KEPT]) for j in self.pool]
        top = max(self.base, default=0) or 1.0
        self.base = [b / top for b in self.base]
        self.key = f"{brain.entries[i]['id']}"
        self.order = order

    def seeds(self, k: int = 5) -> list[tuple[int, float]]:
        order = sorted(range(len(self.pool)), key=lambda x: -self.base[x])[:k]
        return [(self.pool[x], self.base[x]) for x in order if self.base[x] > 0]


# ── The ideas that can run here. Each gives every entry in the pool a number. ─

def activation(m: Moment) -> list[float]:
    """Base-level activation: every use of a memory adds to it and fades as a power of time (ACT-R, decay 0.5)."""
    b, now, out = m.brain, m.brain.at[m.i], []
    uses: dict[int, list[float]] = {j: [b.at[j]] for j in m.pool}
    for k in range(m.i):
        for t in b.back[k]:
            if t in uses:
                uses[t].append(b.at[k])
    for j in m.pool:
        out.append(math.log(sum(max(now - u, 60.0) ** -0.5 for u in uses[j])))
    return out


def recency(m: Moment) -> list[float]:
    """Newer first and nothing else: what activation has to beat to be more than recency."""
    return [math.log(max(m.brain.at[m.i] - m.brain.at[j], 60.0) ** -0.5) for j in m.pool]


def frequency(m: Moment) -> list[float]:
    """How often a memory was used before now, whenever that was."""
    n = {j: 0 for j in m.pool}
    for k in range(m.i):
        for t in m.brain.back[k]:
            if t in n:
                n[t] += 1
    return [math.log1p(n[j]) for j in m.pool]


def spreading(m: Moment) -> list[float]:
    """Spreading activation: what the cue wakes, wakes what it is linked to, shared among its links."""
    near: dict[int, set[int]] = {}
    for k in range(m.i):
        for t in m.brain.back[k]:
            near.setdefault(k, set()).add(t)
            near.setdefault(t, set()).add(k)
    got: dict[int, float] = {}
    for seed, s in m.seeds():
        for j in near.get(seed, ()):
            got[j] = got.get(j, 0.0) + s / len(near[seed])
    return [got.get(j, 0.0) for j in m.pool]


def contiguity(m: Moment) -> list[float]:
    """Temporal context: a memory brings back what was laid down around it, fading over hours."""
    b, seeds = m.brain, m.seeds()
    return [sum(s * math.exp(-abs(b.at[j] - b.at[x]) / (6 * 3600)) for x, s in seeds if x != j) for j in m.pool]


HEAT = re.compile(r"[A-Z]{4,}[^a-z]*[A-Z]{4,}|!{1,}|\b(wrong|never|always|stop|again|why (did|do|are|is|would)|hate|love|angry|"
                  r"furious|damn|fuck\w*|shit\w*|insane|ridiculous|terrible|perfect|exactly)\b")


def salience(m: Moment) -> list[float]:
    """Emotional salience: what was said with heat, in the person's own quoted words, is kept nearer."""
    out = []
    for j in m.pool:
        out.append(min(3, len(HEAT.findall(said(m.brain.entries[j])))) / 3)
    return out


def surprise(m: Moment) -> list[float]:
    """Prediction error: a memory that corrected an older one was a surprise, and is kept nearer."""
    return [1.0 if m.brain.entries[j].get("supersedes") or m.brain.entries[j]["kind"] == "lesson" else 0.0 for j in m.pool]


SIGNALS = {f.__name__: f for f in (activation, recency, frequency, spreading, contiguity, salience, surprise)}


# ── Scoring ────────────────────────────────────────────────────────────────

def unit(xs: list[float]) -> list[float]:
    lo, hi = min(xs, default=0.0), max(xs, default=0.0)
    return [0.0] * len(xs) if hi <= lo else [(x - lo) / (hi - lo) for x in xs]


def score(m: Moment, extra: list[float] | None, w: float) -> tuple[float, float]:
    """(reciprocal rank of the first right memory, whether one is in the top two, which is all a message is given)."""
    total = [b + (w * x if extra else 0.0) for b, x in zip(m.base, extra or m.base)]
    best = max(total[k] for k, j in enumerate(m.pool) if j in m.want)
    # Ties go against us: a memory that only draws level has not been picked out.
    ahead = sum(1 for k, j in enumerate(m.pool) if j not in m.want and total[k] >= best)
    return 1.0 / (ahead + 1), float(ahead < 2)


def half(key: str) -> str:
    return "tune" if int(hashlib.sha256(key.encode()).hexdigest(), 16) % 2 else "test"


def interval(d: list[float], rnd: random.Random, tries: int = 0) -> tuple[float, float, float]:
    n, tail = len(d), 0.05 / (tries or len(SIGNALS)) / 2         # Bonferroni: one chance in twenty across all the ideas together
    means = sorted(sum(d[rnd.randrange(n)] for _ in range(n)) / n for _ in range(BOOT))
    return sum(d) / n, means[int(BOOT * tail)], means[min(BOOT - 1, int(BOOT * (1 - tail)))]


def tuned(moments: list[Moment], signals: list[list[float]]) -> tuple[list[float], list[tuple[float, float]]]:
    """Each half scored with the weight that did best on the other: the two weights, and every moment's score."""
    grid = [[score(m, s, w) for w in WEIGHTS] for m, s in zip(moments, signals)]
    side = [half(m.key) for m in moments]
    pick = {h: max(range(len(WEIGHTS)), key=lambda k: (sum(g[k][0] for g, x in zip(grid, side) if x != h), -k)) for h in ("tune", "test")}
    return [WEIGHTS[pick["test"]], WEIGHTS[pick["tune"]]], [g[pick[x]] for g, x in zip(grid, side)]


def run_idea(name: str, moments: list[Moment], plain: list[tuple[float, float]]) -> dict:
    raw = [unit(SIGNALS[name](m)) for m in moments]
    w, real = tuned(moments, raw)
    rnd = random.Random(f"placebo:{name}")
    sham_sum = [0.0] * len(real)
    for _ in range(SHAMS):
        shuffled = [rnd.sample(s, len(s)) for s in raw]
        for k, (rr, _) in enumerate(tuned(moments, shuffled)[1]):
            sham_sum[k] += rr / SHAMS
    rnd = random.Random(f"interval:{name}")
    over = interval([a[0] - b[0] for a, b in zip(real, plain)], rnd)
    placebo = interval([a[0] - s for a, s in zip(real, sham_sum)], rnd)
    each = across(moments, [a[0] - b[0] for a, b in zip(real, plain)])
    verdict = ("HARM" if over[2] < 0 else "UNPROVEN" if not (over[1] > 0 and placebo[1] > 0) else "KEEP" if holds(each) else "ONE BRAIN")
    return {"idea": name, "weight": w, "mrr": sum(r for r, _ in real) / len(real), "top2": sum(t for _, t in real) / len(real),
            "gain": over, "over_placebo": placebo, "brains": each, "verdict": verdict}


BRAIN_MIN = 15


def across(moments: list[Moment], gains: list[float]) -> list[tuple[int, float, float, float]]:
    """(moments, gain, low, high) for each brain with enough of them, largest first. Brains are never named."""
    by: dict[int, list[float]] = {}
    for m, g in zip(moments, gains):
        by.setdefault(m.order, []).append(g)
    return [(len(g), *interval(g, random.Random(len(g)), tries=1))
            for g in sorted(by.values(), key=len, reverse=True) if len(g) >= BRAIN_MIN]


def holds(each: list[tuple[int, float, float, float]]) -> bool:
    return sum(gain > 0 for _, gain, _, _ in each) >= 2 and not any(high < 0 for *_, high in each)


def lab(brains: list[Brain]) -> dict:
    moments = usable(brains)
    test = [m for m in moments if half(m.key) == "test"]
    if len(test) < 20 or len(moments) - len(test) < 20:
        raise SystemExit(f"Only {len(moments)} usable moments. A verdict on fewer than 20 in each half would be noise.")
    plain = [score(m, None, 0.0) for m in moments]
    chance = sum(sum(1 / (k + 1) for k in range(len(m.pool))) / len(m.pool) for m in moments) / len(moments)
    return {"entries": sum(len(b.entries) for b in brains), "moments": len(moments),
            "baseline": {"mrr": sum(r for r, _ in plain) / len(plain), "top2": sum(t for _, t in plain) / len(plain), "chance_mrr": chance},
            "results": [run_idea(n, moments, plain) for n in SIGNALS]}


def confirm(brains: list[Brain], name: str, weight: float) -> dict:
    """One idea, one weight, both named before looking, on brains that had no part in choosing them. Nothing is tuned."""
    moments = usable(brains)
    if len(moments) < 40:
        raise SystemExit(f"Only {len(moments)} usable moments. A confirmation on fewer than 40 would be noise.")
    raw = [unit(SIGNALS[name](m)) for m in moments]
    plain, real = [score(m, None, 0.0) for m in moments], [score(m, s, weight) for m, s in zip(moments, raw)]
    rnd = random.Random(f"confirm:{name}")
    sham = [sum(score(m, rnd.sample(s, len(s)), weight)[0] for _ in range(SHAMS)) / SHAMS for m, s in zip(moments, raw)]
    over = interval([a[0] - b[0] for a, b in zip(real, plain)], rnd, tries=1)
    placebo = interval([a[0] - b for a, b in zip(real, sham)], rnd, tries=1)
    each = across(moments, [a[0] - b[0] for a, b in zip(real, plain)])
    return {"idea": name, "weight": weight, "moments": len(moments), "top2_before": sum(t for _, t in plain) / len(plain),
            "top2_after": sum(t for _, t in real) / len(real), "gain": over, "over_placebo": placebo, "brains": each,
            "verdict": "CONFIRMED" if over[1] > 0 and placebo[1] > 0 and holds(each) else "NOT CONFIRMED"}


def usable(brains: list[Brain]) -> list[Moment]:
    return [m for n, b in enumerate(brains) for i in range(len(b.entries)) if b.back[i] for m in [Moment(b, i, n)]
            if b.cue[i] and m.want and len(m.pool) >= 10]


def show(r: dict) -> str:
    b = r["baseline"]
    out = [f"{r['entries']} entries, {r['moments']} moments, each scored with weights tuned on the other half.",
           f"Baseline: the right memory is in the top two {b['top2']:.1%} of the time (MRR {b['mrr']:.3f}; chance about {b['chance_mrr']:.3f}).", "",
           "| idea | verdict | in the top two | gain in MRR (interval) | over its placebo | weights | gain in each brain |", "|---|---|---|---|---|---|---|"]
    for x in sorted(r["results"], key=lambda x: -x["gain"][0]):
        g, p = x["gain"], x["over_placebo"]
        out.append(f"| {x['idea']} | {x['verdict']} | {x['top2']:.1%} | {g[0]:+.3f} ({g[1]:+.3f} to {g[2]:+.3f}) | "
                   f"{p[0]:+.3f} ({p[1]:+.3f} to {p[2]:+.3f}) | {' / '.join(map(str, x['weight']))} | "
                   + ", ".join(f"{gain:+.2f} of {n}" for n, gain, _, _ in x["brains"]) + " |")
    return "\n".join(out)


# ── The harness on a brain where the truth is known ────────────────────────

def made_up(kind: str, n: int = 160, seed: int = 7) -> list[dict]:
    """A brain whose links follow one rule, so the harness must find that idea and no other."""
    rnd = random.Random(seed)
    vocab = [f"word{k:03d}" for k in range(120)]
    start = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
    out: list[dict] = []
    for i in range(n):
        text = " ".join(rnd.sample(vocab, 9))
        if i > 12:
            j = rnd.randrange(max(0, i - 4), i) if kind == "recent" else rnd.randrange(i)
            text += f" {' '.join(rnd.sample(out[j]['text'].split()[:9], 2))} [[e{j}]]"
        out.append({"id": f"{seed:08x}{i:024x}", "name": f"e{i}", "kind": "fact", "text": text, "title": "",
                    "at": (start + dt.timedelta(hours=5 * i)).isoformat()})
    return out


def selftest() -> int:
    bad = 0

    def ok(name: str, good: bool) -> None:
        nonlocal bad
        bad += not good
        print(("ok   " if good else "FAIL ") + name)

    name = lambda e: e["name"]
    recent = {x["idea"]: x for x in lab([Brain(made_up("recent", seed=k), name) for k in (1, 2)])["results"]}
    ok("links to the newest: recency is kept", recent["recency"]["verdict"] == "KEEP")
    ok("links to the newest: heat, which nothing has, is not", recent["salience"]["verdict"] == "UNPROVEN")
    even = {x["idea"]: x for x in lab([Brain(made_up("anything", seed=k), name) for k in (1, 2)])["results"]}
    one = {x["idea"]: x for x in lab([Brain(made_up("recent", seed=1), name), Brain(made_up("anything", 60, seed=2), name)])["results"]}
    ok("a gain in one brain alone is not kept", not holds([(40, .2, .1, .3), (20, -.1, -.2, -.01)]) and one["recency"]["verdict"] != "HARM")
    ok("links to anything: nothing is kept", not [x for x in even.values() if x["verdict"] == "KEEP"])
    ok("confirm: a real idea is confirmed", confirm([Brain(made_up("recent", seed=k), name) for k in (1, 2)], "recency", 0.4)["verdict"] == "CONFIRMED")
    ok("confirm: an empty one is not", confirm([Brain(made_up("anything", seed=k), name) for k in (1, 2)], "recency", 0.4)["verdict"] == "NOT CONFIRMED")
    b = Brain(made_up("recent"), name)
    ok("a cue never holds the names it linked", not any("e1" in w or "[[" in w for w in b.words))
    ok("nothing from the future is recallable", all(j < i for i in range(len(b.entries)) for j in b.alive(i)))
    old = made_up("anything", 30)
    old[20]["supersedes"] = old[5]["id"]
    b = Brain(old, name)
    ok("a replaced entry is recallable until it is replaced, and not after", 5 in b.alive(20) and 5 not in b.alive(21))
    old[7]["text"] += ' He said "bring back the blue heron" today.'
    ok("the said cue holds only what was quoted", Brain(old, name, "said").cue[7] == {"bring", "back", "blue", "heron"})
    ok("what was just written is out of play when asked", Brain(old, name, apart=24).alive(20)[-1] == 15)
    old[6]["visibility"] = "private"
    ok("private entries are never read", len(Brain(old, name).entries) == 29)
    m = Moment(b, 25)
    ok("a tie counts against the memory", score(m, [0.0] * len(m.pool), 1.0)[0] <= 1.0)
    try:
        lab([Brain(made_up("recent", 20), name)])
        ok("too few moments: no verdict", False)
    except SystemExit:
        ok("too few moments: no verdict", True)
    ideas = json.loads(IDEAS.read_text())["ideas"]
    ok("every signal is in the register", set(SIGNALS) <= {i.get("signal") for i in ideas})
    ok("every idea names its source, prediction and how it could fail",
       all(i.get("source") and i.get("prediction") and i.get("fails_if") for i in ideas))
    print("selftest:", "ok" if not bad else f"{bad} failed")
    return 1 if bad else 0


def register() -> str:
    d = json.loads(IDEAS.read_text())
    out = []
    for lane in ("testable now", "needs a person", "needs a build", "set aside"):
        out.append(f"\n{lane.upper()}")
        out += [f"  {i['name']}: {i['idea']}\n      evidence in brains: {i['evidence']}. Predicts: {i['prediction']}"
                for i in d["ideas"] if i["lane"] == lane]
    return "\n".join(out).strip()


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--as", dest="me")
    r.add_argument("--owners", help="comma-separated; default: every brain you may read")
    r.add_argument("--cue", choices=("whole", "said"), default="whole")
    r.add_argument("--apart", type=float, default=24.0, help="hours: what was written more recently is out of play (default 24)")
    r.add_argument("--json", type=Path)
    sub.add_parser("ideas"); sub.add_parser("selftest")
    c = sub.add_parser("confirm")
    c.add_argument("idea", choices=sorted(SIGNALS))
    c.add_argument("weight", type=float)
    c.add_argument("--as", dest="me")
    c.add_argument("--except", dest="skip", default="", help="comma-separated: the brains the idea was found on")
    c.add_argument("--cue", choices=("whole", "said"), default="said")
    c.add_argument("--apart", type=float, default=24.0)
    a = p.parse_args()
    if a.cmd == "selftest":
        return selftest()
    if a.cmd == "ideas":
        print(register())
        return 0
    bb = load_brainbridge()
    me = a.me or bb.acting_handle()
    if not me:
        raise SystemExit("Say who is asking: --as your.handle")
    if a.cmd == "confirm":
        skip = {o for o in a.skip.split(",") if o}
        fresh = [o for o in bb.owners() if o not in skip and bb.can(me, o)]
        r = confirm([Brain(bb.load(o), bb.default_name, a.cue, a.apart) for o in fresh], a.idea, a.weight)
        g, q = r["gain"], r["over_placebo"]
        print(f"{r['verdict']}: {r['idea']} at weight {r['weight']}, {len(fresh)} brains it was not found on, {r['moments']} moments.\n"
              f"Right memory in the top two: {r['top2_before']:.1%} before, {r['top2_after']:.1%} with it.\n"
              f"Gain in MRR {g[0]:+.3f} ({g[1]:+.3f} to {g[2]:+.3f}); over its placebo {q[0]:+.3f} ({q[1]:+.3f} to {q[2]:+.3f}).\n"
              "In each brain: " + ", ".join(f"{x:+.2f} of {n}" for n, x, _, _ in r["brains"]))
        return 0
    asked = a.owners.split(",") if a.owners else bb.owners()
    may = [o for o in asked if bb.can(me, o)]            # a brain is read only under a grant, for a test as for anything
    if a.owners and len(may) < len(asked):
        raise SystemExit(f"{me} has no read grant on: {', '.join(sorted(set(asked) - set(may)))}")
    result = lab([Brain(bb.load(o), bb.default_name, a.cue, a.apart) for o in may])
    print(f"{len(may)} brains read. Cue: {a.cue}. Hidden: the last {a.apart:g} hours.\n" + show(result))
    if a.json:
        a.json.write_text(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

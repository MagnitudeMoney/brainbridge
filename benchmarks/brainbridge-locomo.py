#!/usr/bin/env python3
"""BrainBridge on LoCoMo: very long-term memory, across months of conversation.

LoCoMo (Maharana et al., ACL 2024; github.com/snap-research/locomo) is ten
conversations between two people, each about 300 turns over up to 35 sessions
spread across months, with about 1,986 questions. Every question names the
turns that hold its answer ("D3:12" = session 3, turn 12). People who build
long-horizon agents say it tracks real behaviour better than LongMemEval does.

Two stages, the same as brainbridge-longmemeval.py, and they share its code:

  retrieval  No model at all. Each conversation's turns are saved as
             BrainBridge entries (one per turn: the speaker, the session date
             and the turn id in the source; a shared photo is saved as its
             caption), in a throwaway store. BrainBridge's own recall() is asked
             for each content word of the question, and entries are ranked by
             how many words they matched. Scored with LoCoMo's evidence labels,
             turn by turn: what share of a question's evidence turns are in the
             top k entries (LoCoMo's own "recall" measure), and was at least
             one there. Free, deterministic, every question.

  qa         A model sees the question and the top entries recall found, and
             answers with LoCoMo's own prompts (a temporal question is told to
             use the conversation dates; an adversarial one picks between the
             answer and "Not mentioned in the conversation"). Scored two ways:
               F1  LoCoMo's token F1, per category as their evaluation.py does
                   it. Their tokens are Porter-stemmed with nltk; ours are
                   stemmed the same way only if nltk is installed, and the
                   output says which.
               J   a model judge, yes or no, as most memory products now
                   report LoCoMo. Ours is Claude, through headless `claude -p`.

Categories, as LoCoMo's evaluation code reads them:
  1 multi-hop   2 temporal   3 open-domain   4 single-hop   5 adversarial
ALL is categories 1 to 4. Category 5 asks about things never said; it is
reported on its own line, as most published LoCoMo results leave it out.

Data: data/locomo10.json from github.com/snap-research/locomo (2.8 MB).
Licensed CC BY-NC 4.0 by its authors: pass its path; it is never copied into
a repo, and no part of it is published, only scores.

  benchmarks/brainbridge-locomo.py retrieval locomo10.json [--out results.json]
  benchmarks/brainbridge-locomo.py qa locomo10.json --sample 100 [--model claude-sonnet-5-5]
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import random
import re
import string
import sys
from pathlib import Path

# The LongMemEval harness sets up the throwaway store and loads brainbridge into
# it; this one reuses that store, its recall ranking and its model call.
_spec = importlib.util.spec_from_file_location(
    "bb_lme", Path(__file__).resolve().parent / "brainbridge-longmemeval.py")
lme = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lme)
bb = lme.bb

CATS = {1: "multi-hop", 2: "temporal", 3: "open-domain", 4: "single-hop", 5: "adversarial"}
NOT_MENTIONED = "Not mentioned in the conversation"


# ── the data ────────────────────────────────────────────────────────────────

def sessions(conv: dict) -> list[tuple[int, str, list[dict]]]:
    """(number, date, turns) for every session, in order."""
    out = []
    for k, v in conv.items():
        m = re.fullmatch(r"session_(\d+)", k)
        if m and isinstance(v, list):
            out.append((int(m.group(1)), conv.get(f"{k}_date_time", ""), v))
    return sorted(out, key=lambda s: s[0])


def evidence(qa: dict) -> list[str]:
    """The evidence turn ids. A few are written "D8:6; D9:17" in one string."""
    out = []
    for ev in qa.get("evidence") or []:
        out += re.findall(r"D\d+:\d+", str(ev))
    return list(dict.fromkeys(out))


def gold(qa: dict) -> str:
    """The answer. Adversarial questions keep theirs as adversarial_answer."""
    a = qa.get("answer", qa.get("adversarial_answer", ""))
    return str(a)


def load(path: Path, conv: str | None) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [s for s in data if not conv or s["sample_id"] == conv]


def owner_for(sample_id: str) -> str:
    return "locomo.c" + re.sub(r"[^a-z0-9]", "", sample_id.lower())


def turn_text(t: dict) -> str:
    text = t.get("text") or ""
    if t.get("blip_caption"):
        text = f"{text} [shares a photo: {t['blip_caption']}]".strip()
    return f"{t.get('speaker', '?')}: {text or '(empty)'}"


def ingest(sample: dict) -> tuple[str, int]:
    """Save every turn of one conversation as an entry. Returns the owner and
    how many turns were refused."""
    owner = owner_for(sample["sample_id"])
    refused, rows = 0, []
    for n, date, turns in sessions(sample["conversation"]):
        for t in turns:
            try:
                e = bb.make_entry(owner, "fact", turn_text(t),
                                  f"{t.get('speaker', '?')}, session {n} turn {t.get('dia_id')}, {date}",
                                  records=[])
            except bb.BridgeError:          # e.g. text that looks like a credential
                refused += 1
                continue
            e["_dia"], e["_session"], e["_date"] = t.get("dia_id"), n, date
            rows.append(json.dumps(e))
    bb.store_file(owner).write_text("\n".join(rows) + "\n")
    return owner, refused


# ── retrieval ───────────────────────────────────────────────────────────────

KS = (1, 5, 10, 30)


def cmd_retrieval(data: list[dict], out: Path | None) -> list[dict]:
    rows = []
    for s in data:
        owner, refused = ingest(s)
        every = [json.loads(l)["_dia"] for l in bb.store_file(owner).read_text().splitlines() if l]
        for i, qa in enumerate(s["qa"]):
            gold_turns = set(evidence(qa))
            if not gold_turns:
                continue                        # nothing to find
            hits = lme.retrieve(owner, qa["question"])
            dias = [e["_dia"] for e in hits]
            gold_sess = {g.split(":")[0] for g in gold_turns}
            rows.append({
                "conv": s["sample_id"], "q": i, "category": qa.get("category"),
                "evidence": sorted(gold_turns), "found": len(hits), "refused": refused,
                **{f"recall@{k}": len(gold_turns & set(dias[:k])) / len(gold_turns) for k in KS},
                **{f"any@{k}": bool(gold_turns & set(dias[:k])) for k in KS},
                "session@10": bool(gold_sess & {d.split(":")[0] for d in dias[:10] if d}),
                "chance@10": len(gold_turns & set(random.Random(f"{s['sample_id']}/{i}")
                                                  .sample(every, min(10, len(every))))) / len(gold_turns),
            })
        bb.store_file(owner).unlink()
        print(f"  {s['sample_id']}: {len(every)} turns, {sum(1 for r in rows if r['conv'] == s['sample_id'])} questions",
              file=sys.stderr)
    report_retrieval(rows)
    if out:
        out.write_text(json.dumps(rows, indent=1))
    return rows


def report_retrieval(rows: list[dict]) -> None:
    def pct(rs, key):
        return 100 * sum(r[key] for r in rs) / len(rs)

    def line(label, rs):
        if not rs:
            return
        rec = "  ".join(f"{pct(rs, f'recall@{k}'):5.1f}" for k in KS)
        print(f"  {label:<16}{len(rs):>5}  {rec}   {pct(rs, 'any@10'):5.1f}   {pct(rs, 'session@10'):6.1f}"
              f"   {pct(rs, 'chance@10'):5.1f}")

    print("\n  evidence turns found in the top k entries (%), BrainBridge recall, no dreamer, no model")
    print(f"  {'category':<16}{'n':>5}  " + "  ".join(f"{'@' + str(k):>5}" for k in KS)
          + "   any@10  sess@10  chance@10")
    for c, name in CATS.items():
        if c != 5:
            line(f"{c} {name}", [r for r in rows if r["category"] == c])
    line("ALL (1-4)", [r for r in rows if r["category"] in (1, 2, 3, 4)])
    line("5 adversarial", [r for r in rows if r["category"] == 5])
    print("\n  @k: the share of a question's evidence turns among the top k entries (LoCoMo's recall).")
    print("  any@10: at least one evidence turn in the top 10. sess@10: a turn from an evidence session.")
    print("  chance@10: ten turns picked at random, the floor any memory should beat.")
    print(f"  turns refused as secrets: {sum({r['conv']: r['refused'] for r in rows}.values())}")


# ── qa: answer and score ────────────────────────────────────────────────────

try:
    from nltk.stem import PorterStemmer         # what LoCoMo's own F1 uses
    STEM, STEMMED = PorterStemmer().stem, True
except Exception:                               # stdlib only: unstemmed, and said so
    STEM, STEMMED = (lambda w: w), False


def normalize(s: str) -> str:
    """LoCoMo's normalize_answer: lower, no punctuation, no a/an/the/and."""
    s = s.replace(",", "").lower()
    s = "".join(ch for ch in s if ch not in set(string.punctuation))
    s = re.sub(r"\b(a|an|the|and)\b", " ", s)
    return " ".join(s.split())


def f1_score(pred: str, truth: str) -> float:
    p = [STEM(w) for w in normalize(pred).split()]
    t = [STEM(w) for w in normalize(truth).split()]
    same = sum((collections.Counter(p) & collections.Counter(t)).values())
    if not same:
        return 0.0
    precision, recall = same / len(p), same / len(t)
    return 2 * precision * recall / (precision + recall)


def f1_locomo(pred: str, truth: str, category: int) -> float:
    """Per category, as LoCoMo's eval_question_answering scores it."""
    if category == 5:
        low = pred.lower()
        return 1.0 if ("no information available" in low or "not mentioned" in low) else 0.0
    if category == 3:
        truth = truth.split(";")[0].strip()
    if category == 1:                           # partial credit per comma-separated sub-answer
        preds = [p.strip() for p in pred.split(",")]
        truths = [t.strip() for t in truth.split(",")]
        return sum(max(f1_score(p, t) for p in preds) for t in truths) / len(truths)
    return f1_score(pred, truth)


QA_PROMPT = ("Based on the above context, write an answer in the form of a short phrase for the following "
             "question. Answer with exact words from the context whenever possible.\n\nQuestion: {} Short answer:")
QA_PROMPT_CAT_5 = "Based on the above context, answer the following question.\n\nQuestion: {} Short answer:"

JUDGE = """Your task is to label an answer to a question as CORRECT or WRONG. You will be given a question \
asked about a long conversation between two people, a gold answer, and a generated answer. Be generous: \
if the generated answer touches on the same topic or refers to the same time period as the gold answer, \
count it CORRECT, even if it is longer or phrased differently. A date or period in another format is \
CORRECT if it is the same date or period.

Question: {q}
Gold answer: {a}
Generated answer: {r}

Reply with one word: CORRECT or WRONG."""


def question_for(qa: dict, rng: random.Random) -> tuple[str, str]:
    """The prompt LoCoMo asks, and the template it goes in."""
    if qa.get("category") == 2:
        return qa["question"] + " Use DATE of CONVERSATION to answer with an approximate date.", QA_PROMPT
    if qa.get("category") == 5:
        opts = [NOT_MENTIONED, gold(qa)]
        if rng.random() < 0.5:
            opts.reverse()
        return qa["question"] + f" Select the correct answer: (a) {opts[0]} (b) {opts[1]}. ", QA_PROMPT_CAT_5
    return qa["question"], QA_PROMPT


def choose(data: list[dict], n: int | None, seed: int = 11) -> list[tuple[dict, int]]:
    """(conversation, question index) pairs: all, or a sample stratified by category."""
    pairs = [(s, i) for s in data for i, _ in enumerate(s["qa"])]
    if not n or n >= len(pairs):
        return pairs
    rng = random.Random(seed)
    by = collections.defaultdict(list)
    for p in pairs:
        by[p[0]["qa"][p[1]].get("category")].append(p)
    out = []
    for c, ps in sorted(by.items(), key=lambda kv: str(kv[0])):
        out += rng.sample(ps, max(1, round(n * len(ps) / len(pairs))))
    return out[:n]


def cmd_qa(data: list[dict], n: int | None, model: str, top: int, out: Path | None) -> list[dict]:
    rows, owners = [], {}
    rng = random.Random(7)
    for s, i in choose(data, n):
        if s["sample_id"] not in owners:
            owners[s["sample_id"]], _ = ingest(s)
        owner, qa = owners[s["sample_id"]], s["qa"][i]
        hits = lme.retrieve(owner, qa["question"])[:top]
        hits.sort(key=lambda e: (e["_session"], e["_dia"] or ""))      # in conversation order
        mem = "\n".join(f"DATE: {e['_date']} | {e['_dia']} | {e['text'][:2000]}" for e in hits)
        asked, tmpl = question_for(qa, rng)
        answer = lme.ask(f"Memories recalled from BrainBridge, each with the DATE of CONVERSATION it came from:"
                         f"\n\n{mem}\n\n" + tmpl.format(asked), model)
        answer = answer.replace("(a)", "").replace("(b)", "").strip()
        cat = qa.get("category")
        truth = NOT_MENTIONED if cat == 5 else gold(qa)
        grade = lme.ask(JUDGE.format(q=qa["question"], a=truth, r=answer), model)
        rows.append({"conv": s["sample_id"], "q": i, "category": cat, "answer": answer, "gold": truth,
                     "f1": f1_locomo(answer, truth, cat), "correct": grade.strip().upper().startswith("CORRECT")})
        print(f"  {len(rows)} {CATS.get(cat, cat)!s:<12} F1 {rows[-1]['f1']:.2f}  J {'yes' if rows[-1]['correct'] else 'no'}",
              file=sys.stderr)
        if out:
            out.write_text(json.dumps(rows, indent=1))
    for o in owners.values():
        bb.store_file(o).unlink()
    report_qa(rows, model)
    return rows


def report_qa(rows: list[dict], model: str) -> None:
    def line(label, rs):
        if rs:
            print(f"  {label:<16}{len(rs):>5}  {100 * sum(r['f1'] for r in rs) / len(rs):5.1f}"
                  f"  {100 * sum(r['correct'] for r in rs) / len(rs):5.1f}")
    print(f"\n  LoCoMo answers, model {model}; F1 {'Porter-stemmed as LoCoMo' if STEMMED else 'UNSTEMMED (no nltk)'};"
          f" J judged by {model}")
    print(f"  {'category':<16}{'n':>5}  {'F1':>5}  {'J':>5}")
    for c, name in CATS.items():
        if c != 5:
            line(f"{c} {name}", [r for r in rows if r["category"] == c])
    line("ALL (1-4)", [r for r in rows if r["category"] in (1, 2, 3, 4)])
    line("5 adversarial", [r for r in rows if r["category"] == 5])


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("stage", choices=["retrieval", "qa"])
    p.add_argument("data", type=Path)
    p.add_argument("--conv", help="only this conversation (sample_id)")
    p.add_argument("--sample", type=int, help="qa: this many questions, stratified by category")
    p.add_argument("--model", default="claude-sonnet-5-5")
    p.add_argument("--top", type=int, default=30, help="entries handed to the model in qa")
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    data = load(a.data, a.conv)
    if a.stage == "retrieval":
        cmd_retrieval(data, a.out)
    else:
        cmd_qa(data, a.sample, a.model, a.top, a.out)


if __name__ == "__main__":
    main()

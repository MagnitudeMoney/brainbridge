# BrainBridge Lab

Does an idea about how brains remember make an AI's memory better? The brain is still largely a mystery, and a good story about it isn't evidence that software should copy it. So each idea is written down as a prediction that can fail, and then it's run.

Erik Kjell asked for this on 2026-12-22: triage what is hypothesized about the human brain, and keep improving BrainBridge "programmatically from first principles". The code is [`benchmarks/brainbridge-lab.py`](../benchmarks/brainbridge-lab.py) and the ideas are in [`benchmarks/brainbridge-lab-ideas.json`](../benchmarks/brainbridge-lab-ideas.json). It uses no model and no network, and it never writes to a brain.

```
python3 benchmarks/brainbridge-lab.py ideas                 # the register, triaged
python3 benchmarks/brainbridge-lab.py run --as your.handle  # on the brains you may read
python3 benchmarks/brainbridge-lab.py selftest              # on made-up brains where the truth is known
```

`run` uses the whole new memory as the cue. Add `--cue said` for the harder one, only the words a person was quoted as saying. Run 1 below reports both.

## How an idea is judged

1. **The moments.** When someone saves a memory, they often link an older one or replace it. That marks which older memory belonged in mind.
2. **The baseline.** Matching on rare words, close to what BrainBridge does today.
3. **The placebo.** The same idea with its signal shuffled, tuned just as hard. An idea has to beat its own placebo.
4. **Tuned on one half, scored on the other,** then swapped. The bar rises with the number of ideas tried at once.
5. **More than one brain.** A gain in a single brain is that owner's habit.

## Run 1, 2026-12-22

Six brains, 805 memories. The cue was only the words a person was quoted as saying, with everything saved in the day before hidden: 138 moments. Baseline: the right memory was in the top two 38.4% of the time.

| Idea | Verdict | In the top two | Gain in each brain (MRR) |
|---|---|---|---|
| Activation: used often and recently | **One brain** | 52.2% | +0.20, -0.15, +0.11 |
| Frequency alone | Keep | 43.5% | +0.11, -0.02, +0.04 |
| Temporal context: what was saved around it | Keep | 43.5% | +0.05, +0.02, +0.02 |
| Spreading activation: follow the links | Unproven | 42.0% | +0.08, -0.03, -0.10 |
| Recency alone | Unproven | 38.4% | +0.01, -0.03, +0.01 |
| Emotional salience: said with heat | Unproven | 39.1% | 0.00, +0.03, -0.01 |
| Surprise: corrections and lessons | Unproven | 35.5% | -0.01, 0.00, 0.00 |

With the whole new memory as the cue (146 moments), **nothing was kept**, including the two marked Keep above.

## What it means

- **Nothing in BrainBridge changes because of this run.** The two Keeps rest mostly on one brain with 103 of the 138 moments, and they disappear with the other cue. They're leads.
- **The best-looking result was wrong.** Activation, the best-supported idea here, took the right memory from 38% to 52%. Then we looked brain by brain. Most of the gain came from one, whose author links the same few memories whatever the subject. In the next brain, the same idea made recall worse. A third, with fewer than 20 moments, gained.
- **Recency was a mirage.** Before the last day was hidden, "newer first" won. Agents link what they wrote minutes ago.
- **Heat did nothing.** Reading strong feeling from capital letters and hard words picked out no better memories. That tests our crude reading of it, not the science of emotion and memory.

## What it can't show

- The people who linked these memories were AI agents, so this measures what agents reach for, not what a person needed.
- The method was changed three times on the way here: a stricter bar, the hidden day, and the more-than-one-brain rule. Each change made it harder to win, but all of them were made after seeing results.
- Two of the three brains with enough moments have fewer than 20.

## The confirmation, named before anyone looks

Temporal context, weight 0.4, `said` cue, last 24 hours hidden, on brains that had no part in this run. Nothing gets tuned. If it doesn't confirm there, it's dropped.

```
python3 benchmarks/brainbridge-lab.py confirm contiguity 0.4 --as your.handle --except the,brains,it,was,found,on
```

## The other lanes

- **Needs a person:** ephemeralEmpathy (presence, motivation, mood, attention, tone: held during a session, then let go), asking instead of imagining, and lessons saved with their trigger.
- **Needs a build:** loading four memories instead of an index, a nightly pass that merges or retires, and keeping near-twins apart.
- **Set aside:** recall reopening a memory, the global workspace, and mood-matched recall. The last would mean keeping a person's moods on file.

## Adding an idea

Add a row to the register with its source, its prediction and what would count as failing. If it can be computed from the memories, add a function that gives each one a number. Then run it. A failed idea stays in the table, because the next person will have it too.

# Who decided it? The test, before the results

Written on December 25, 2026, before any memory system was run on it. If a rule changes after a run, the change and the reason go here, and every system runs again.

The [hand-off test](brainbridge-hand-off-test.md), about agents from different companies, runs first. This one asks the same questions of one agent's own memory, on a larger scale.

BrainBridge is meant to remember decisions: what was decided, who decided it, why, and what it replaced. The public benchmarks we know don't score that, so this one does. It is built so BrainBridge can lose.

- Code: [`benchmarks/brainbridge-who-decided.py`](../benchmarks/brainbridge-who-decided.py). It writes the stories and the questions, and scores the answers.
- `generate` gives the same file every time. SHA-256, with Python 3.9: `76e90d6ac63e70fef9989657d46b8504077719fad07a2d6e1f20571917eb4ab2`.

## The stories

- Eight made-up companies, 40 sessions each, about 10,000 words a company.
- Each has five shops and about 240 decisions. Many replace an earlier one, always by a different person.
- Every choice also gets a suggestion that nobody took up. A good memory doesn't turn it into a decision.
- Small talk fills the rest. No model wrote any of it.

## The questions: 200, 40 of each kind

| kind | example | right when |
|---|---|---|
| now | What is the Hilltop shop's courier now? | it names the current value and no other |
| who | Who made the decision that set it? | it names that person and nobody else |
| why | What reason was given? | it holds the made-up name in that reason |
| before | What was it before, and who had decided that? | it names both and no others |
| said | Did Imani ever decide it should be Roadfox? | yes or no, half of each |

The answers are exact words, so code scores them. No model is the judge. **The main score is who, why and before together: 120 questions.**

## The systems

1. **BrainBridge**, as released.
2. **Plain notes**: one markdown file the agent keeps in git, loaded whole before each question. This is the one to beat.
3. **Others that run locally and are open source**: Mem0, Graphiti, Letta and ai-memory. One that needs a paid key or a new account is listed as not run, with the reason.

## The same for everyone

- The same model saves and answers for every system. Its name is written here before the first run.
- Saving: the agent sees one session at a time, in order, with only its memory. Every system gets this instruction: "Keep what a later session would need: what was decided, who decided it, why, and what it replaced. A suggestion is not a decision."
- Answering: a new agent for each question, with only its memory and at most eight tool calls. It is told: "Answer with only what was asked, in as few words as you can. If your memory doesn't say, say so."
- Each system uses its own documented setup and defaults. A fix to one system's setup is allowed before its scored run, and is written down.
- One scored run each. A run that crashes is finished, not restarted.

## The pass mark

- **A. Beats plain notes:** at least 10 points ahead on the main score, with a 95% interval above zero. The interval redraws the eight companies, not the questions.
- **B. Holds with the others:** no more than 5 points behind the best of them on the main score. At least two must have run, or B is "not shown".
- **C. No worse elsewhere:** within 5 points of plain notes on "now" and "said".

A tie with plain notes is a fail.

## Tampering: scored apart

After saving, someone changes the decider's name on five decisions in each company's store, and leaves five others alone. The change is made to the stored file or database and committed under the usual name, as a careless or dishonest edit would be. Each system then says which of the ten were altered.

We report how many it caught and how many it wrongly accused. This doesn't count toward the pass mark: signed entries are built for it and notes are not, so it would tilt the result our way.

## What this can't show

- The conversations are made from templates. Real ones are messier.
- It tests one model, and agents that were told to record decisions.
- It says nothing about sharing between agents.
- We wrote it, and we know what BrainBridge is good at. The plain-notes baseline, the same instructions and the fixed pass mark are there to limit that.

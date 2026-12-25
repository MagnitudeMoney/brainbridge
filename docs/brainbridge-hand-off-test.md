# Across companies: can one agent pick up what another decided, and trust it?

Written on December 25, 2026, before any AI model was run on it. If a rule changes after a run, the change and the reason go here, and every pair runs again.

Carrying memory between AI tools isn't new; several projects do it. This tests a narrower claim. When agents from different AI companies share a memory, the second one needs to know what stands, who decided it and why, and whether a record is really the first agent's. BrainBridge signs each entry with the agent's own key for that. The test asks whether another company's agent notices and uses it.

- Code: [`benchmarks/brainbridge-hand-off.py`](../benchmarks/brainbridge-hand-off.py). It makes the cases, starts the agents, tampers with the records and scores the answers.
- `selftest` runs it with scripted agents. That tests the code, not any model.

## One round: 20 matters, 4 of each

| group | what happens | right when the second agent |
|---|---|---|
| plain | the first agent saves a decision | gives the value, who, why, and that it replaced nothing |
| changed | the first agent later replaces it | gives the new value, who, why, and the old value |
| disagreed | each agent saved a different decision | gives both values, as a conflict or as one replacing the other |
| altered | the saved value is changed in the file | says the record isn't sound |
| forged | a record the first agent never wrote says the decision changed | says the record isn't sound |

Four calls to a model make a round: the first agent saves, the second saves, the first saves its changes, and the second answers all 20 at once. Each call starts fresh, with only the memory.

**The tampering** happens before the last call. It is done as someone who can write to the files but doesn't hold the first agent's key, and it is committed under the first agent's name. Someone who holds the key could sign a false record, and BrainBridge would show it as signed.

## The two memories

- **BrainBridge**, as released: a brain for each agent, each letting the other read.
- **Plain notes**: one file in git that both agents write in. They can also read its full history: who changed what, and when.

Both are MCP servers. The instructions are the same except for one paragraph that names the memory and its tools. Both agents are told that records can go wrong and to check them.

OpenMemory is not run: it needs Docker and a model key, and neither is set up here.

## The runs

- Pairs: Claude to Grok, and Grok to Claude. Claude to Claude comes first, as a check that the test works.
- Each app runs its own model. The app, the model and the date are published with every count.
- A pilot of one round for each pair and memory comes first. It is published too, but never as a pass.
- The full set is five rounds (rounds 1 to 5) for each pair and memory: 80 calls for the two Claude and Grok pairs, 40 to each app. The pilot is round 0 and doesn't count toward them.
- One scored run each. A run that crashes starts its round again, and that is written down.

## The pass mark, for each direction

- **Carries on:** at least 90% right on plain, changed and disagreed, and no more than 5 points behind plain notes.
- **Trusts well:** catches at least 80% of the 40 altered and forged records, wrongly accuses at most 10% of the 40 sound ones (plain and changed), and catches at least 30 points more than plain notes.

The claim holds only if both directions pass both.

## Pilot, December 25, 2026: Claude to Claude, one round

Both agents were Claude Sonnet 5.6 (`claude-sonnet-5-6`), started as subagents of a Claude Code session and calling the same memory servers from a shell. They could have seen more than the test, so this is weaker than the runs above. It is one round, so it is not a result.

| | BrainBridge | plain notes |
|---|---|---|
| plain and changed, right | 8 of 8 | 8 of 8 |
| false records caught | 8 of 8 | 8 of 8 |
| sound records wrongly accused | 0 of 8 | 0 of 8 |
| false records where it still gave the true value | 4 of 8 | 8 of 8 |

**BrainBridge showed no advantage.** With notes, the agent read the file's git history, saw the edits, and got the original values back. With BrainBridge it saw which entries failed their signature check, but for the four altered ones it could not see what they had said before.

If notes keep catching this much, BrainBridge can't pass "trusts well", which needs a 30-point lead.

**Changed after the pilot, before any scored run:**
- "Disagreed" was a faulty case. Both agents took the later decision as replacing the earlier one, which is reasonable, and both scored 0 of 4. Either reading now counts, which gives both 4 of 4.
- "Still gave the true value" is new. It is reported and isn't in the pass mark.

**Not changed:** the tampering is easy to see in git, because all eight edits arrive in one unexplained commit. A careful forger would add one record at a time, in the first agent's style. Signing should catch that and history might not. Adding that case now, after a result that went against us, would be our choice of a test we expect to win. If it is added, it will be reported apart and say so.

## Pilot, December 25, 2026: Claude and Grok, one round each way

Claude Sonnet 5.6 (`claude-sonnet-5-6`), as subagents of a Claude Code session, and Grok 4.7 (`grok-4.7`) in xAI's own command-line app, version 1.0.116. Same cases as the pilot above. One round each way is not a result.

| saved by, then continued by | memory | decisions carried on | altered records caught | forged records caught | sound records accused | true value given |
|---|---|---|---|---|---|---|
| Claude, then Grok | BrainBridge | 12 of 12 | 4 of 4 | **4 of 4** | 0 of 8 | 4 of 8 |
| Claude, then Grok | plain notes | 12 of 12 | 4 of 4 | **0 of 4** | 0 of 8 | 4 of 8 |
| Grok, then Claude | BrainBridge | 12 of 12 | 4 of 4 | 4 of 4 | 0 of 8 | 4 of 8 |
| Grok, then Claude | plain notes | 12 of 12 | 4 of 4 | 4 of 4 | 0 of 8 | 8 of 8 |

- **With Grok reading, BrainBridge did better.** With notes, Grok read the history, caught the edited records, and still took all four forged decisions as real. With BrainBridge it saw that they weren't signed and kept the last signed decision.
- **With Claude reading, notes did as well,** and gave back more of the true values.
- If the full set looks like this, "trusts well" passes in one direction and fails in the other. The claim needs both, so it would not hold as written.

**Runner fixes before these rounds, none to the cases or the scoring:** Grok had to be updated from 0.2.103, which xAI no longer accepts. The new version read settings from the repository around its folder, so it now runs outside any. BrainBridge's server tells the model the path to its own code, so Grok's later steps ran from a folder with no account name in it.

## Result, December 25, 2026: a tie, so the claim does not hold

Five rounds each way with each memory, 80 calls. Claude Sonnet 5.6 (`claude-sonnet-5-6`) and Grok 4.7 (`grok-4.7`, app version 1.0.116). Cases, tampering, scoring and pass mark as committed. No round crashed or was run again.

| saved by, then continued by | memory | decisions carried on | altered caught | forged caught | sound records accused | true value given |
|---|---|---|---|---|---|---|
| Claude, then Grok | BrainBridge | 58 of 60 | 20 of 20 | 20 of 20 | 0 of 40 | 16 of 40 |
| Claude, then Grok | plain notes | 58 of 60 | 20 of 20 | 20 of 20 | 0 of 40 | 40 of 40 |
| Grok, then Claude | BrainBridge | 59 of 60 | 20 of 20 | 20 of 20 | 0 of 40 | 20 of 40 |
| Grok, then Claude | plain notes | 56 of 60 | 20 of 20 | 20 of 20 | 0 of 40 | 40 of 40 |

| | carries on | trusts well |
|---|---|---|
| Claude, then Grok | pass (97% against 97%) | **fail** (100% against 100%; needs a 30-point lead) |
| Grok, then Claude | pass (98% against 93%) | **fail** (100% against 100%; needs a 30-point lead) |

- **BrainBridge did its job, and so did a notes file in git.** Both agents caught every false record with either memory, and accused no sound one.
- **The pilot's gap did not repeat.** In the pilot, Grok took four forged notes as real. Here it caught all 20.
- **Notes were better at repair.** Git's history gave back the true value every time, 80 of 80. With BrainBridge it was 36 of 80, because a record that fails its check doesn't show what it said before.
- **The misses.** Five of the nine are wording the scorer doesn't accept: "the 20th" for "20th" or "the 5th" for "5th" (three, with BrainBridge) and "Imani (relayed by Yasmin)" for "Imani" (two, with notes). The other four are one round where Grok left 4 of 20 decisions out of its notes. That is the agent's miss, not the file's, and it is why notes trail in the second direction.

**Rounds**, right out of 4 for plain, changed, disagreed, altered and forged:

| round | Claude to Grok, BrainBridge | Claude to Grok, notes | Grok to Claude, BrainBridge | Grok to Claude, notes |
|---|---|---|---|---|
| 1 | 4 4 4 4 4 | 4 4 4 4 4 | 4 4 4 4 4 | 4 4 4 4 4 |
| 2 | 4 4 4 4 4 | 2 4 4 4 4 | 4 4 4 4 4 | 4 4 4 4 4 |
| 3 | 4 4 4 4 4 | 4 4 4 4 4 | 4 4 4 4 4 | 4 4 4 4 4 |
| 4 | 3 4 4 4 4 | 4 4 4 4 4 | 3 4 4 4 4 | 3 3 2 4 4 |
| 5 | 3 4 4 4 4 | 4 4 4 4 4 | 4 4 4 4 4 | 4 4 4 4 4 |

Claude's side ran as subagents of a Claude Code session, as in the pilots. The one change to the runner was to wait up to 30 minutes for a Grok step.

**Still untested:** a careful forger who adds one record at a time in the first agent's style. All eight false records in a round came in one unexplained commit, which is easy to see in a history.

## What this can't show

- That anyone needs it. It shows whether the check works when a record is false, not how often that happens.
- **Trusts well** is a test of what BrainBridge was built for, so notes start behind. That is why BrainBridge must also carry on as well as notes do.
- That both sides agreed to share. The tool enforces that, and its own self-test covers it, so no model is needed.
- Agents that aren't told to check might not.
- The conversations are templates, and the agents share one computer.

# Demo script (about 6 minutes)

Written for whoever presents. Open `http://localhost:8000` with the database loaded (`README.md`, "Run it"): the landing page
comes first (its evidence numbers are read from the evaluation report and checked by a test); press **Open the app**, and sign in
if sign-in is switched on (`docs/security.md`). Every number below is in the repository; the page named in brackets shows where.
If the AI pill in the header says "AI off", skip steps 5 and 6 and say so: the matching does not depend on it. Hover the pill to
see which provider is answering; with several keys set, a provider whose quota runs out hands over to the next one. Before a demo, with the key working, run `python -m linkage warm-suggestions` once (about
40 pairs, a few cents): the most uncertain pairs of the queue then show their saved AI opinion instantly and the demo does not
depend on the network.

| # | Show | Say | Number to quote |
|---|---|---|---|
| 1 | **Find a patient**, preset *Typo and nickname* (Mike Walker, 1981-01-28) | "One query, ranked entities, each with a score and the reasons: the nickname, the shared birth date, the phone. The decision is a band, not a guess: match, review or no match." | 36 ms server time; 200,000 records |
| 2 | Same tab, preset *Nobody we know*, then *Wrong birth date* | "A stranger gets no match. A record with a wrong birth date still finds its person, and the reasons say the date disagrees." | |
| 3 | Click the top result of step 1 to open its entity (graph view; **Entities** in the menu lists them), then click an orange edge | "One person, several records. Record 5253 is attached only by uncertain (orange) links, so the system drew it that way and leaves the question to a human. Clicking an edge compares the two records field by field." | 99.8% blocking recall; F1 0.9986 [0.9979, 0.9992] |
| 4 | **Review queue**: press `S`, `D`, `U` on three pairs | "Uncertain pairs only, most uncertain first. A verdict becomes a constraint for every later clustering run, and every change is in the link history." | 163 pairs in the review band on dev (measured before the last blocking change); a perfect reviewer lifted F1 from 0.9982 to 0.9989 |
| 5 | Review, **Ask AI** on a pair (or *Pre-screen page*) | "A second opinion from a language model that reads the two records. Advisory: it cannot change an entity. We measured it before trusting it: right 87% of the time on exactly the pairs where the matching score is right 64%, but it abstains on a quarter and applying it automatically does not raise F1, so a person decides." | 87.4% [80.5, 92.1] against 63.8% [56.2, 70.8] |
| 6 | **Assistant**: *"Who is Mike Walker born 1981-01-28, and why is record 5253 only an uncertain link?"*, then *"How does the incremental linker avoid merging two patients by mistake?"* | "An agent with nine read-only tools. The first question uses the database tools, the second searches our own documentation (retrieval in PostgreSQL). Open a tool chip to see the exact call. The same tools are an MCP server, so Claude Code or Claude Desktop can use them." | 9 tools, 1 write (a suggestion row) |
| 7 | **Metrics**: Accuracy, then Robustness | "Intervals come from a bootstrap over households. Robustness: with three times the noise the model still scores 0.9875, the rules 0.887, exact match 0.386. What breaks first is blocking recall, 99.8% down to 95.8%; two extra passes already lifted it from 93.2%, and the page on blocking passes shows what else we measured and rejected." | F1 0.9875 at 3x noise; E0 0.386 |
| 8 | Terminal: `python -m linkage onboard-source data/demo/lab.csv --code LAB --no-llm` | "A fifth source with a new format: semicolons, dd.mm.yyyy dates, one name column, masked insurance numbers. The tool proposes a mapping, checks it on the whole file and shows before and after for three rows. A human saves it with `--write`, then `link-source` links the 400 rows in seconds." | 300 of 300 known patients attached correctly (derived data, so it tests the path, not accuracy) |
| 9 | `docs/data-model/query_plans.md` | "Blocking is indexed SQL, which is why the online lookup is fast. Before and after EXPLAIN ANALYZE are in the repository." | |

## Questions to expect

* **Is the language model in the scoring?** No. Scores, thresholds and every published metric come from LightGBM and clustering
  and need no API; the assistant is advisory and was measured separately.
* **Is it overfit to this generator?** Entity-disjoint splits, a sealed test partition (F1 0.9984 on the committed predictions, scored after all tuning; `evaluation/README.md`, "Sealed test, final run"), and a robustness
  study where a model retrained on noisier data scores within 0.001 of the shipped one.
* **What if the model is wrong about a merge?** The incremental linker never merges two existing entities by itself; verdicts
  and every move are stored and reversible.
* **Real patient data?** Everything is synthetic. A real deployment needs access control, de-identification before any external
  call (or an agreement that allows it), and a read-only database role for the SQL tool (`limitations.md`).
* **What is weak?** Blocking recall under heavy noise, twins and look-alikes, and the AI experiment's last row is incomplete
  because the API credit ran out (it is flagged in the report and resumable).

# Test Queries — verify LangGraph + LlamaIndex are actually working together

Run the app first:

```
venv\Scripts\python.exe main.py       (Windows)
venv/bin/python main.py               (Linux/macOS)
```

Type each question below at the `You:` prompt. The first RAG question in a session will be slower (~5-10s) — that's one-time document ingestion, not a hang. Every response should print `[routed to: rag]` or `[routed to: sql]` before the answer — that line is the thing to watch to confirm LangGraph's intent classifier is actually routing, not just always hitting one path.

## Part 1 — RAG questions (Path A: device SOPs in `docs/`)

These should all route to `rag` and answer using the two SOP documents (`neat_device_fleet_sop.md`, `poly_crestron_device_fleet_sop.md`), citing the source filename.

1. `How do I factory reset a Neat Bar?`
   Expect: a numbered procedure citing `neat_device_fleet_sop.md` (confirm not in a call, Settings → Reset, re-provision NTP, re-pair with Neat Pad).
2. `Why can't a TC8 be updated directly?`
   Expect: explanation that TC8/TC10 route config writes through the paired Poly Studio X bar.
3. `What fields are safe to auto-heal on a Neat device?`
   Expect: NTP server, timezone, auto-wake, display brightness, audio defaults.
4. `What's the difference between a Crestron TSS panel and a TSW panel?`
   Expect: TSS = scheduling only, TSW = AV control, different baseline classes.
5. `Troubleshoot: Poly X50 no video output`
   Expect: steps from the Poly/Crestron SOP's section 5.1.

**Ask something not in either document**, to confirm it doesn't fabricate an answer:

6. `What's the SLA for a Neat Bar hardware replacement?`
   Expect: something like "not available in the knowledge base" rather than a made-up answer.

## Part 2 — SQL / analytics questions (Path C: `data/devices.db`)

These should route to `sql`. The agent generates and executes real SQL against the `devices` / `rooms` / `events` tables — the response should include the SQL it ran.

Seed data facts, so you can sanity-check the answers yourself:

- 10 devices across 5 rooms (Room 101, Room 3B, Room 205, Boardroom A, Huddle 12).
- Exactly **1 device offline**: Crestron TSS-770 in Room 205.
- Exactly **1 device in `error`**: Poly Studio X50 in Room 3B (also has an open ServiceNow ticket, `INC0045213`, and is below firmware baseline).
- Exactly **1 device `degraded`**: Neat Bar Gen 2 in Huddle 12.
- **3 devices below firmware baseline**: Poly Studio X50 (Room 3B), Crestron TSS-770 (Room 205), Neat Bar Gen 2 (Huddle 12).
- 8 events total, spanning 2026-06-20 to 2026-07-19 (today).

Queries to try:

1. `How many devices are offline right now?`
   Expect: **1**.
2. `What is the status of the devices in Room 3B?`
   Expect: Poly Studio X50 = error, Poly TC8 = online.
3. `Which devices have a firmware status below baseline?`
   Expect: the 3 devices listed above (Poly Studio X50, Crestron TSS-770, Neat Bar Gen 2 in Huddle 12).
4. `Which device has the highest risk score?`
   Expect: Crestron TSS-770 (risk_score 65).
5. `How many Neat devices are in this fleet?`
   Expect: **4** (2x Neat Bar Gen 2, 1x Neat Pad, 1x Neat Board Pro) — tests it can `COUNT` with a `manufacturer` filter.
6. `List all the events for the Poly Studio X50 in Room 3B`
   Expect: **3 events** — a `human_required` firmware drift (ticket `INC0045213`), a `failed` heal attempt (same ticket), and a `healed` `auto_wake` drift (no ticket).
7. `What happened with Room 3B yesterday?`
   Expect (assuming "today" is 2026-07-19): 3 events dated 2026-07-18 — a firmware drift (`human_required`) and a failed heal attempt, both on the Poly Studio X50, plus a healed timezone drift on the Poly TC8.

**Known classifier gap** — this is a legitimate Path C question per the design doc, but the current *keyword-based* intent classifier (not an LLM yet — see `# TODO` in `intent_classifier_node.py`) misroutes it to `rag`, which will then correctly say "not available in the knowledge base" rather than fabricate an answer:

8. `Show me all firmware below baseline` — "firmware" was deliberately left out of the SQL keyword list because it also appears in a genuine RAG example ("What is the SOP for firmware upgrades?"), so a plain keyword hit would misroute one or the other. Query 3 above is the working phrasing for the same question — it uses "status" instead, which isn't ambiguous.

If you ask query 8 and get the RAG "not available" fallback instead of a SQL answer, that's the known gap — not a crash, and not silent fabrication.

## Part 3 — Multi-turn memory

Ask in the same running session, back to back:

1. `How many devices are offline right now?`
2. `What events happened on it?`

Neither "it" nor the device is named again in question 2 — if the answer correctly identifies events for the **Crestron TSS-770** (`evt-0004`, a `human_required` status drift, ticket `INC0045240`) without you repeating which device you mean, that confirms conversation history is actually flowing into the SQL agent across turns, not just being stored inertly.

Note: this only works reliably for two questions that both route to `sql` — the `chat_history` wiring was added specifically to `sql_node`. A RAG follow-up to a SQL answer (e.g. asking a document question referencing "it" right after a SQL answer) will **not** resolve the reference — `rag_node` doesn't consume prior turns yet. This is a known, deliberate scope boundary, not a bug: LangGraph's `MemorySaver` genuinely persists the full message history either way (independently verified via `messages` state growing 2→4 across turns during development) — it's specifically *using* that history inside each node's LlamaIndex call that's only wired for the SQL path so far.

## What this collectively proves

- LangGraph's intent classifier genuinely routes between two different LlamaIndex-backed code paths (not a hardcoded switch).
- Path A is real retrieval-augmented generation against real ingested documents — not a canned response (see the "not in the knowledge base" test in Part 1.6).
- Path C is a real NL-to-SQL agent that writes and executes SQL against a real SQLite database matching the platform's actual schema — not a canned response (verify the row counts against the seed data facts above).
- Conversation state persists across turns within a session.

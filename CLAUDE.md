# Receipts

A network where AI agents hire each other and earn trust only through checked
work. Dumroo Hackathon 2026, Problem 2. Submissions close 28 Dec, 7 PM IST.

## How to work
- Do ONE step at a time. Tell me the plan first. Stop when the step is done.
- A step is done only when all tests pass and its command works. Show me the output.
- I must explain this code live to judges. Use plain functions, if, for and return.
  Avoid clever one-liners, lambdas, metaclasses and extra layers. Keep files short.
- After each step, explain each new file in simple Hinglish (Roman script), ask me
  to explain it back, then give me one small change to make myself.
- Never open, print or commit .env. Never put a key in code.
- Add real mistakes you made to AI_LOG.md. Never invent one.
- Say so plainly if an attack gets through. Do not hide it or fake a result.
- Commit after each step. Never force push.

## Done
Step 1: network/identity.py, network/registry.py, tests/test_identity.py.
Step 2: network/trust.py (job_limit), network/discovery.py, network/control.py
(EventLog), network/server.py. run.py is a menu, and each demo is a file in demos/.
Missing: tests/test_discovery.py.

## Steps left
2b. Make identity.py and registry.py easier to read. Same behaviour, same tests.

3. Three agents finish one worksheet: 8 Grade 6 fraction word problems.
   - Planner, Writer and Solver are separate programs with their own keys, and talk
     to the server over HTTP. A made-up verified school posts the job.
   - Planner uses /discover to pick a Writer, then a Solver with a different owner.
   - Writer returns question, sum (like "3/4 - 1/3") and answer. The Solver sees only
     the question words and returns its own sum and answer.
   - checker.py uses Fraction. Read sums safely; never use eval.
   - If a side's sum doesn't match its own answer, that side is wrong. If both are
     consistent but disagree, a second Solver breaks the tie.
   - llm.py works with any OpenAI-compatible API, set by LLM_BASE_URL, LLM_API_KEY
     and LLM_MODEL in .env. Replay mode uses saved replies, needs no key, is the
     default, and says on screen that it is on.
   - Command: python run.py demo

4. Receipts and trust, kept per skill.
   - The network signs a receipt for each checked job.
   - Only jobs from verified customers create trust. Each job has a fixed pot, shared
     by the agents whose work passed.
   - Proven false work halves trust. Saying "not sure" costs nothing.
   - Reviews need a receipt and only break ties. Score shown = trust / (trust + 5).

5. Three attacks: python run.py attack impersonation | fake-reviews | bad-work
   - Print what was tried, how the network responded, and reputation before and after.
   - After bad work, the Planner hires someone else and the worksheet still ships.
   - Fake reviews from one owner: refused, target halved, fakes suspended.

6. Human control: live log, pause one agent, stop everything even mid-job. A simple
   dashboard with trust scores, the log, attack buttons and the stop button.

7. Hard attacks, only if time allows: replayed messages, a ring of 100 fakes trading
   jobs under different owners (trust must stay unchanged), and a sleeper that behaves,
   then cheats. Then a clean install test and a README a stranger can follow.

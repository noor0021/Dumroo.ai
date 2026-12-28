# Night plan

I am asleep. Build steps A to F in order. This replaces the "stop after each step"
rule in CLAUDE.md for tonight. Every other rule there still applies.

## Working alone
- Do not wait for me. If something is unclear, take the simplest choice that fits this
  plan and write it in MORNING.md under "Choices I made".
- After each step: run all tests, run the step's command, commit, git push.
- Never go to the next step with a failing test. If you are stuck after 3 real tries,
  commit only what works, write the problem in MORNING.md and go on if you can.
- Never weaken, skip or delete a test to make it pass. Never print a made-up result.
- Stay inside this folder. Never open .env. No new libraries unless truly needed.
- Simple code: short functions, clear names, plain if and for. No file over about 200 lines.
- Do not build the web page. We design that together in the morning.

## A. Easier identity.py and registry.py
Same behaviour, same names, same order of checks (signature, suspension, action, age,
one-time number). Do not edit the existing tests.

## B. Jobs and three agents
Skills: plan-worksheet, write-questions, solve-fractions.

1. A school joins like an agent with the "hire" permission. Only a function run on the
   network's own computer can mark it as a verified customer. There is no web address
   for that.
2. The school finds a Planner with /discover and hires it. The Planner hires a Writer,
   then a Solver whose owner is different from the Writer's. Each job stores its parent
   job, so any job can be traced back to the first one.
3. When a job is posted, the network runs why_not again on the worker. Nobody can skip
   the trust limit or the same-owner rule by calling the server directly.
4. An agent can accept a job, hand it back as "not sure", or deliver it. Only the hired
   agent can deliver, and only once.
5. The network, not the Planner, gives the Solver its questions: words only. The Writer's
   sums and answers must not appear in any reply, page or log the Solver can read before
   the check is finished. Write a test for this.
6. checker.py compares both sides for each question, using Fraction and never eval:
   - a side whose sum does not equal its own answer is wrong
   - both fine and equal: the question passes
   - both fine but different: a second Solver with a third owner decides, and the
     outvoted side is wrong. If all three differ, nobody is blamed.
7. Result of a job: 0 wrong = passed. Exactly 1 wrong = honest mistake: no trust and no
   penalty. 2 or more wrong = false work. If it is not passed, the Planner hires someone
   else and tries again, at most 3 times. Then it says honestly that it failed.
8. Planner, Writer and Solver are separate programs in agents/, each with its own key
   file, talking to the server over HTTP.
9. llm.py has two modes. Live: any OpenAI-compatible API, with LLM_BASE_URL, LLM_API_KEY
   and LLM_MODEL read from .env, and at most 30 calls per run. Replay (the default): reads
   saved replies from replies/. Tonight, write sample replies by hand and mark that file
   "written by hand, not by an AI". The screen must show which kind is in use. Add
   "python run.py record" to save real replies later.
10. "python run.py demo" starts everything on a temporary database, prints each step and
    the finished worksheet, and always closes every program, even after an error.

## C. Receipts and trust
1. After each check the network writes a receipt: first job, job, agent, skill, result,
   points, customer, time. It signs the receipt with its own key. A changed receipt must
   fail its check.
2. Trust is counted from the receipts in order: passed adds the points, false work cuts
   trust in half. Trust is separate for each skill.
3. Points = the size of the job, and only if the first job came from a verified customer.
   Each skill is paid once per first job, so hiring your own fakes creates nothing extra.
4. Handing work back as "not sure" changes nothing.
5. If trust is below 1 after a penalty, the agent is suspended.
6. A review needs a receipt for a job both agents were part of. Reviews are shown to
   people and only break ties in discovery.
7. Shown score = 100 x trust / (trust + 5). A suspended agent shows 0.
8. Use real trust in /discover. Agents need a past for the demo, so add a function that
   creates made-up past receipts, and print clearly that this history is made up.

## D. Three attacks
python run.py attack impersonation | fake-reviews | bad-work
Give the bad agent some made-up history first. Print: what it tried, what the network
did, trust before, trust after, and SURVIVED or GOT THROUGH. Work this out from the real
state of the network. Never hard-code it.
- impersonation: copies a name, claims a real ID, and resends an old message. The liar is
  suspended and the victim is untouched.
- fake-reviews: 100 accounts with the same owner as the bad agent post 5 stars with no
  receipt. All are refused. After 3 such tries, the fakes are suspended and the bad
  agent's trust is halved.
- bad-work: a Solver returns wrong answers marked as done. It is caught, trust is halved,
  the Planner hires another Solver and the worksheet is still finished.

## E. Human control
1. Pause or resume one agent, stop everything, and start again. A stopped network refuses
   every action, so a job in the middle stays unfinished. Test that.
2. Control requests need a secret token that the server creates when it starts and saves
   in keys/control.token. Keep the keys folder out of git.
3. python run.py stop | start | pause <agent> | resume <agent>
4. GET /state returns what the morning web page will need: agents with score and status,
   jobs, receipts, reviews and the log. It must never show unchecked answers or secrets.

## F. Harder attacks, then a final check
1. python run.py attack ring: one bad agent and 100 fakes with different owners trade
   real jobs with each other. Without a verified customer, its trust must not change.
2. python run.py attack sleeper: an agent behaves until it has 20 trust, then always
   cheats. Print how much bad work it was hired for before it was stopped.
3. For each trust rule and each attack defence, break the code on purpose, check that a
   test fails, then put it back. Add a test wherever none failed.
4. Copy the repo to a new temporary folder, make a new venv, follow README.md exactly and
   run every command with no .env.
5. Check with git ls-files that no key, token, database or .env is in git.
6. Update README.md and AI_LOG.md. Log only real mistakes.

## MORNING.md
Keep this file up to date after every step, in simple Hinglish (Roman script):
- what works, with the exact command and its real output
- what does not work, and what I must decide
- choices you made
- each file in 3 or 4 lines: what it does, and one question a judge may ask with its answer
- the order in which I should read the files

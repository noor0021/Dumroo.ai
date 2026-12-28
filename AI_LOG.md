# AI log

What we used AI for, what it got wrong, and what we changed or rejected.

| When | Used AI for | What it got wrong | What we did |
| --- | --- | --- | --- |
| 27 Dec, night | Designing the trust score | Claude suggested weighting reviews by the reviewer's own trust. In a simulation, one honest job plus 100 fakes beat it. | Rejected it. Trust now comes only from checked jobs for verified customers. |
| 28 Dec, 4:30 AM | Writing step 1 (keys, profiles, signed messages) | Claude's first draft let a message signed for one action be used for another, and let a caught impersonator join later under the same key. | Claude found both on rereading, before the tests ran. Fixed, with a test for each. |
| 28 Dec, 4:30 AM | Testing step 1 with junk input | Claude's code crashed the server (error 500) on broken text characters, and its own 28 tests had missed it. | Found by sending junk to the running server. Fixed, with a test. |
| 28 Dec, 6 AM | Writing jobs and the checker | Claude's check for verified customers crashed when nobody had been verified yet: the table did not exist. | Its own test found it. Fixed. |
| 28 Dec, 6 AM | Saving real AI replies | Claude's first version kept the first reply after a retry, so a replay would have repeated the bad one. | Found on rereading. Now the newest reply is kept, with a test. |
| 28 Dec, morning | Punishing fake reviews | Claude halved only the skills in the current profile. A cheater could remove a skill before being caught and add it again later. An unused skill with 0 trust also got a trusted agent suspended. | Found both on rereading. The penalty now follows the receipts, with a test for each. |
| 28 Dec, morning | Pause button | In Claude's first version a paused agent could still change its own profile. | Found on rereading. Fixed, with a test. |
| 28 Dec, morning | Sleeper attack | It GOT THROUGH. After two proven frauds the cheater had little trust, so discovery called it a "newcomer" and put it first again: 27 bad jobs until the script gave up. | After 3 failed jobs an agent is no newcomer. Now it stops after 3 bad jobs. One limit is left and is shown on screen. |
| 28 Dec, morning | Ring attack | Claude checked every old receipt's signature again for every new job. 100 rounds took 37 seconds. | Measured it, then remembered which exact receipts were already checked. Now about 6 seconds. |
| 28 Dec, morning | Breaking 52 rules on purpose | One broken rule was not noticed by any test: hiring an agent for a skill it does not have. | Added the missing test. |
| 28 Dec, 3:15 PM | First run with a real model (openai/gpt-oss-120b) | The AI Writer got 1 of 8 questions wrong. The AI Planner wrote full questions with answers instead of short topics. | The network caught the Writer by itself: two Solvers outvoted it and the Planner hired someone else. We made both prompts clearer. The full output is in docs/first-real-ai-run.txt. |
| 28 Dec, 3:15 PM | Talking to the model | Claude's code gave up at once when the free plan said "too many requests", so the run failed. | It now waits as long as the model asks and tries again, with tests. |
| 28 Dec, 3 PM | Building the dashboard | In Claude's first version agent cards covered the buttons, and the diary stopped following new lines. | Found on screenshots. Fixed. |
| 28 Dec, 5 PM | Worksheet by the real model | The maths was right, but one answer was "11 1/4 students". Our checker proves the maths, not that a story makes sense. | Asked for sensible numbers in the prompt. The checker still can't judge this, so it is listed as a known limit. |
| 28 Dec, 5:10 PM | Final worksheet by the real model | Our first two prompts made the Planner write whole sums, or topics without a number as the answer. In the final worksheet the maths is right, but question 1 has two people eating 1 1/4 of one pizza. | Made the prompts stricter. We left the pizza question in, because it shows a real limit: we prove the maths, not the story. |
| 28 Dec, 5:25 PM | Improving the dashboard | Claude's older page drew the Planner's lines behind the Writers, so it looked like Writers hired the Solvers. On a small screen the cards covered the diary. While fixing that, Claude used a font setting that showed 3/10 as a broken fraction. | Found all three on screenshots. Lines now go around the cards, the page fits 1280x720, and answers are plain text again. |

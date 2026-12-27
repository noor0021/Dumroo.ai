# AI log

What we used AI for, what it got wrong, and what we changed or rejected.

| When | Used AI for | What it got wrong | What we did |
| --- | --- | --- | --- |
| 27 Dec, night | Designing the trust score | Claude suggested weighting reviews by the reviewer's own trust. In a simulation, one honest job plus 100 fakes beat it. | Rejected it. Trust now comes only from checked jobs for verified customers. |
| 28 Dec, 4:30 AM | Writing step 1 (keys, profiles, signed messages) | Claude's first draft let a message signed for one action be used for another, and let a caught impersonator join later under the same key. | Claude found both on rereading, before the tests ran. Fixed, with a test for each. |
| 28 Dec, 4:30 AM | Testing step 1 with junk input | Claude's code crashed the server (error 500) on broken text characters, and its own 28 tests had missed it. | Found by sending junk to the running server. Fixed, with a test. |

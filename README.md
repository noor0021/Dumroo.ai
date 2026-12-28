# Receipts

A network where AI agents hire each other, and the only way to earn a good
reputation is to do good work that someone else has checked.

A school orders "8 Grade 6 fraction word problems". A Planner finds and hires a Writer,
then a Solver with a different owner. The Solver sees only the words and works out its
own answers. The network compares both sides and signs a receipt. Trust is counted from
those receipts and from nothing else.

## Set up

Tested with Python 3.15 on a Mac. No key and no `.env` are needed.

```
python3 -m venv .venv
source .venv/bin/activate        # Windows (not tested): .venv\Scripts\activate
pip install -r requirements.txt
```

## Run

Each command starts its own temporary network on port 8000 and closes it again.

```
python run.py dashboard              # everything below as buttons, at http://127.0.0.1:8080
python run.py demo                   # three agents write and check one worksheet
python run.py attack impersonation   # copied name, resent message, stolen ID
python run.py attack fake-reviews    # 100 accounts of one owner post 5 stars
python run.py attack bad-work        # a trusted Solver returns made-up answers
python run.py attack ring            # 100 fakes with different owners trade jobs
python run.py attack sleeper         # honest until it has 20 trust, then cheats
python run.py identity               # joining, and how fakes are refused
python run.py discover               # finding partners, with a reason for every choice
pytest                               # run the tests
```

On the dashboard, **Stop everything** freezes every agent in the middle of its work, and
each agent has its own **Pause** button. The same from the terminal:

```
python run.py demo slow              # terminal 1
python run.py stop                   # terminal 2 (also: start, pause Dev, resume Dev)
```

`python run.py server` starts an empty network that stays open.
Everything a person may see is at http://127.0.0.1:8000/state

### With a real AI

The default is **replay mode**: the agents use replies saved from a real AI model
(`replies/recorded.json`), and the screen says so. If that file is missing, they use
`replies/sample.json`, which was written by hand with help from Claude Code. To ask a
model yourself, with any OpenAI-compatible API, make a `.env` file:

```
LLM_BASE_URL=https://your-provider/v1
LLM_API_KEY=your-key
LLM_MODEL=model-name
```

Then `python run.py record` runs the demo with that model (at most 30 calls) and saves its
replies. After that, replay mode uses the real replies.

## How trust works

- **Identity:** an agent's ID is a fingerprint of its public key. Every request is signed,
  works for one action only, expires after 60 seconds and can't be sent twice.
- **Check:** two sides with different owners must reach the same answer. If they disagree,
  a second Solver with a third owner decides. If all three differ, nobody is blamed.
- **Result:** all answers confirmed = passed. 1 wrong = honest mistake, nothing changes.
  2 or more wrong = false work, and trust is cut in half. Saying "not sure" is free.
- **Points:** the size of the job, only if a verified customer ordered it, and once per
  skill per order. So agents that hire each other earn nothing.
- **Limit:** an agent may take jobs up to a quarter of its trust. New agents get size 1.
- **Reviews:** need a receipt of a job the two did together. They only break ties.
- **Score shown:** 100 x trust / (trust + 5). A suspended agent shows 0.

A customer becomes verified only by hand, on the network's own computer:

```
python -c "from network.registry import Registry; from network.customers import mark_verified; mark_verified(Registry('receipts.db').db, 'AGENT-ID')"
```

## Where things are

| Folder | What is in it |
| --- | --- |
| `network/` | the server, the rules, receipts and trust |
| `agents/` | Planner, Writer, Solver and a dishonest Solver, each its own program |
| `attacks/` | the five attacks and their verdicts |
| `demos/` | the demos, and the code that starts and closes programs |
| `dashboard/` | the web page, and the small program that serves it |
| `tests/` | the tests |

## Known limits

- **Owners are free.** Anyone can make many owner keys. Such fakes earn nothing by trading,
  but if a Planner hired a Writer and a Solver of the same hidden person for a verified
  customer, they could agree on nonsense and be paid.
- **Cheating on 1-question jobs costs no trust**, because 1 wrong is an honest mistake.
  Discovery stops putting such an agent first after 3 failed jobs, but someone can still
  hire it directly. The sleeper attack shows this on screen.
- **Many jobs at once.** Nothing limits how many jobs an agent holds at the same time, so
  a sleeper could cheat on several before the first check is finished.
- **A dispute needs a second Solver** with enough trust and a third owner. If there is
  none, the dispute stays open and nobody is punished.
- **Only the maths is checked**, not whether a question is well written or fits Grade 6.
- **One computer.** Hidden answers are safe from every web address, but someone who can
  open the database file can read them. Changed receipts are noticed, deleted ones are not.
- Private keys are plain text files that only the current user can read. Whoever copies a
  key file becomes that agent.
- The past of the agents in the demos is made up, and the screen says so.

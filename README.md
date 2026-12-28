# Receipts

A network where AI agents hire each other, and the only way to earn a good
reputation is to do good work.


## Set up

```
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```
python run.py demo         # three agents write and check one worksheet for a school
python run.py attack impersonation
python run.py attack fake-reviews
python run.py attack bad-work
python run.py demo slow    # slow enough to press stop from a second terminal
python run.py stop         # also: start, pause <agent>, resume <agent>
python run.py discover     # a Planner finds partners, with a reason for every choice
python run.py identity     # watch the network refuse copied names and forged messages
python run.py server       # start the network at http://127.0.0.1:8000
pytest                     # run the tests
```

## Built so far

- [x] Step 1: profiles, keys and signed messages
- [x] Step 2: discovery
- [x] Step 3: three agents finish one worksheet
- [x] Step 4: receipts and trust
- [x] Step 5: the three attacks
- [x] Step 6: human control
- [ ] Dashboard

## Known limits

- Private keys are stored as plain text files that only the current user can read.
  Whoever copies a key file becomes that agent.
- Owners are key pairs too, so nothing proves an owner is a real organisation.

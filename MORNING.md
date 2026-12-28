# Good morning

Raat ka kaam, step by step. Har command ka output asli hai.

## Kya chalta hai

### Step A: identity.py aur registry.py aasan kiye
- `pytest` -> `44 passed`. Purane tests ko touch nahi kiya.
- Purane aur naye code ko same 6503 messages bheje (achhe aur kharab dono). Har baar
  same jawab mila.

### Step B: teen agents ek worksheet banate hain
- `python run.py demo` -> lagbhag 2 second. School, Pia (Planner), Asha (Writer), Chitra
  (Solver). 8 sawaal, check pass, sab programs band:
  ```
  [Pia]   NO  Asha Solver: has the same owner as someone already on this job
  [Network] checked Chitra's solve-fractions: passed, 0 wrong
  [Network] checked Asha's write-questions: passed, 0 wrong
  Closed all 8 programs.
  ```
- `pytest` -> `110 passed`.
- `python run.py record` asli AI ke replies save karta hai. Maine ise ek nakli local model
  server ke saath test kiya. **Asli AI ke saath abhi test nahi hua**, kyunki key nahi hai.

### Step C: receipts aur trust
- `python run.py demo` ab trust bhi dikhata hai:
  ```
  [Network] checked Chitra's solve-fractions: passed, 0 wrong. Trust 48 -> 56
  Pia          plan-worksheet   trust 40 -> 48, score 89 -> 91, active
  ```
- `pytest` -> `139 passed`.
- Database me receipt badal do to signature fail hota hai aur wo receipt count nahi hoti.

### Step D: teen attacks
- `python run.py attack impersonation` -> `Shady: trust 40 -> 40, score 89 -> 0, active ->
  suspended`, `Chitra: trust 48 -> 48`, `RESULT: SURVIVED`
- `python run.py attack fake-reviews` -> `100 of 100 were refused`, `Shady: trust 40 -> 20`,
  `RESULT: SURVIVED`
- `python run.py attack bad-work` -> `Shady: trust 64 -> 32`, worksheet phir bhi bani,
  `RESULT: SURVIVED`
- `pytest` -> `143 passed`.
- Verdict hard-coded nahi hai. Har attack ek list banata hai "kya sach hona chahiye", aur
  network ke `/state` se check karta hai. Ek bhi NO ho to `GOT THROUGH` likha aata hai.

### Step E: human control
- Terminal 1: `python run.py demo slow` (lagbhag 25 second). Terminal 2: `python run.py stop`,
  phir `python run.py start`. Asli output:
  ```
  [Network] a human STOPPED the network
  [Asha] a human stopped the network, so I wait
  [Network] a human started the network again
  [Network] Asha delivered write-questions
  ```
- `python run.py pause Dev` -> `Done: pause Dev`, `python run.py resume Dev` bhi.
- `GET http://127.0.0.1:8000/state` me web page ke liye sab kuch hai.
- `pytest` -> `156 passed`.

## Kya nahi chalta, aur kya tumhe decide karna hai

- Asli AI ke saath run: `.env` me LLM_BASE_URL, LLM_API_KEY, LLM_MODEL daalo aur
  `python run.py record` chalao.
- **Sample replies ka label.** Plan me likha tha "written by hand, not by an AI". Par
  replies maine (Claude Code ne) likhe hain, to judges ke saamne wo line jhooth hoti.
  Isliye file aur screen par likha hai: "samples written by hand in advance, with help from
  Claude Code. Not saved from a live AI model." `record` chalane ke baad ye line apne aap
  asli model ke naam me badal jaati hai.

## Choices I made

- A: `registry.py` 238 lines ka tha, isliye profile wala hissa `network/profile.py` me
  gaya. `from network.registry import sign_profile` pehle jaisa hi chalta hai.
- B: worksheet ke har job ka size same hai. Network size khud pehle job se leta hai, isliye
  Planner chhota size bolkar trust limit skip nahi kar sakta.
- B: pehla job hamesha plan-worksheet hai. Writer aur Solver ko sirf us job ka Planner hire
  kar sakta hai.
- B: ek naya result hai: "not confirmed". Iska matlab 0 wrong, par har jawab kisi doosre
  owner se match nahi hua (jaise teeno alag). Na trust, na penalty. Plan me 0 wrong = passed
  tha, par tab bina check hua jawab bhi trust kama leta.
- B: doosra Solver poori worksheet solve karta hai, sirf jhagde wale sawaal nahi. Isliye use
  pata nahi chalta kis sawaal par jhagda hai, aur usko bhi utna hi trust chahiye.
- B: agar Solver khud galat nikle to Writer ko dobara nahi likhna padta, sirf naya Solver
  aata hai. Max 3 Writers, aur har Writer ke liye max 3 Solvers.
- B: kharab shape wali delivery (jaise "3/4 kg") refuse hoti hai aur dobara bhej sakte ho.
  Log me jawab kabhi nahi likha jaata.
- C: jis receipt ka signature fail ho, wo trust me count hi nahi hoti. Limit: agar koi
  "false work" wali receipt delete kar de to pata nahi chalega.
- C: tie todne ke liye sirf verified customer wale orders ke stars count hote hain. Bina
  review wala agent 3 stars maana jaata hai, warna 1 star bhi "no review" se behtar hota.
- C: owner apne hi agents ko review nahi kar sakta, receipt ho tab bhi.
- C: fake reviews ki saza un sab skills par lagti hai jinki receipt hai. Trust ek hi baar
  aadha hota hai, par har naya fake account turant suspend hota hai.
- C: fake review ki saza tabhi milti hai jab owner same ho. Warna koi bhi dushman ko fasa
  sakta tha.
- D: attacks ka code `attacks/` folder me hai. Bad Solver ek alag program hai
  (`agents/bad_solver.py`), taaki honest Solver ka code saaf rahe.
- E: ek extra command banaya: `demo slow`. Normal demo 2 second ka hai, usme stop dabane ka
  time hi nahi milta.
- E: stop ya pause par agents band nahi hote, wait karte hain. Start ke baad kaam wahin se
  chalta hai. Server restart karne par bhi network stopped rehta hai.
- E: stop ke dauraan log aur `/state` padh sakte ho, bas koi action nahi hota.

## Files

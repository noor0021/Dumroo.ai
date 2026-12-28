# Good morning

A se F tak sab ho gaya, test ho gaya aur GitHub par push ho gaya. Har output neeche asli hai.
Submission aaj (28 Dec) shaam 7 baje IST tak hai. Web page baaki hai, wo hum saath karenge.

## Tumhe kya decide karna hai

1. **Asli AI.** Abhi tak kisi asli AI model ke saath run nahi hua, kyunki key nahi thi. Maine
   sirf ek nakli local model server se test kiya. `.env` me LLM_BASE_URL, LLM_API_KEY aur
   LLM_MODEL daalo, phir `python run.py record`. Judges ke liye ye sabse zaroori kaam hai.
2. **Sample replies ka label.** Plan me tha "written by hand, not by an AI". Par wo replies
   maine (Claude Code ne) likhe hain, to wo line judges ke saamne jhooth hoti. Abhi likha hai:
   "samples written by hand in advance, with help from Claude Code. Not saved from a live AI
   model." `record` ke baad ye apne aap asli model ke naam me badal jaata hai.
3. **1 sawaal wale job par cheating muft hai.** Tumhare rule me 1 wrong = honest mistake, to
   size-1 job par jhooth bolne se trust kabhi nahi girta. Maine rule nahi badla. Sleeper attack
   ye limit khud screen par dikhata hai. Meri salah: "lagataar 3 honest mistakes = 1 false
   work" jodo.
4. **Ek saath kitne bhi jobs.** Agent par open jobs ki koi limit nahi hai. Sleeper 20 trust par
   kai jobs ek saath lekar sab me cheat kar sakta hai. Meri salah: open jobs ka total size
   trust limit se zyada na ho.

## Kya chalta hai

| Command | Asli output |
| --- | --- |
| `pytest` | `161 passed` (lagbhag 20 second) |
| `python run.py demo` | 8 sawaal, `checked Chitra's solve-fractions: passed, 0 wrong. Trust 48 -> 56` |
| `python run.py attack impersonation` | `Shady: ... score 89 -> 0, active -> suspended`, `SURVIVED` |
| `python run.py attack fake-reviews` | `100 of 100 were refused`, `Shady: trust 40 -> 20`, `SURVIVED` |
| `python run.py attack bad-work` | `Shady: trust 64 -> 32`, worksheet phir bhi bani, `SURVIVED` |
| `python run.py attack ring` | `300 jobs passed their check, and they paid 0 points in total`, `SURVIVED` |
| `python run.py attack sleeper` | `bad jobs it was hired for: 3, with 8 wrong answers`, `SURVIVED` |
| `python run.py demo slow` + `python run.py stop` | `[Asha] a human stopped the network, so I wait` |

- Naye folder me clone karke, naya venv banakar README ke saare commands bina `.env` ke chalaye.
  `record` ne sahi bataya: `LLM_BASE_URL is missing. Add it to .env`.
- 52 rules ek-ek karke copy me tode. 51 par koi test fail hua. 1 par nahi hua (galat skill ke
  liye hire karna), uske liye naya test likha. Ab 52 par 52.
- Paanchon attacks ka defence todkar dekha: har baar `GOT THROUGH` aaya. Matlab verdict
  hard-coded nahi hai.
- Git me koi key, token, database ya `.env` nahi hai.

## Kya nahi chalta

- Sleeper attack pehli baar **GOT THROUGH** tha: 27 kharab jobs, aur rukta hi nahi tha. Kam
  trust hone par discovery use phir se "newcomer" maan leta tha. Ab 3 fail jobs ke baad wo
  newcomer nahi rehta. Judges ko ye kahani zaroor batao, AI_LOG.md me bhi hai.
- Do alag owner keys ke peeche ek hi insaan ho sakta hai. Agar Planner dono ko hire kare to wo
  milkar galat worksheet pass kara sakte hain. Akele trade karke kuch nahi milta.
- Jhagda suljhane ke liye teesre owner ka Solver na mile to jhagda khula rehta hai.
- Poori list README ke "Known limits" me hai. Windows par test nahi kiya.

## Web page ke liye

- Sab data `GET /state` me hai. Buttons `POST /control` par jaate hain, token
  `keys/control.token` me hai. Token ko `/state` me kabhi mat daalna.
- Agent ka naam koi bhi rakh sakta hai, `<script>` bhi. Page me `textContent` use karna,
  `innerHTML` nahi.

## Choices I made

- `registry.py` bada tha, isliye profile wala hissa `network/profile.py` me gaya.
- Writer aur Solver ke job ka size network khud pehle job se leta hai. Planner chhota size
  bolkar trust limit skip nahi kar sakta.
- Naya result "not confirmed": 0 wrong, par har jawab kisi doosre owner se match nahi hua. Na
  trust, na penalty. Plan me 0 wrong = passed tha, par tab bina check hua jawab trust kama leta.
- Doosra Solver poori worksheet solve karta hai. Use pata nahi chalta jhagda kis sawaal par hai.
- Solver galat nikle to sirf naya Solver aata hai, Writer wahi rehta hai. Max 3 Writers, aur
  har Writer ke liye max 3 Solvers.
- Kharab shape wali delivery refuse hoti hai aur dobara bhej sakte ho. Log me jawab nahi likhte.
- Tie todne me sirf verified orders ke stars count hote hain. Bina review = 3 stars.
- Fake review ki saza sirf tab jab owner same ho, warna koi bhi dushman ko fasa sakta tha.
  Trust ek baar aadha hota hai, par har naya fake suspend hota hai.
- Owner apne hi agents ko review nahi kar sakta.
- Stop ya pause par agents wait karte hain, band nahi hote. Server restart par bhi stop rehta hai.
- `demo slow` extra banaya, kyunki normal demo 2 second ka hai.
- Sleeper attack me Planner ki kismat sabse kharab maani hai: jab bhi `/discover` Sleeper ko
  dikhata hai, Planner use hi leta hai.

## Kis order me padhna hai

`identity.py` -> `profile.py` -> `registry.py` -> `trust.py` -> `discovery.py` -> `jobs.py` ->
`hiring.py` -> `checker.py` -> `judge.py` -> `receipts.py` -> `reputation.py` -> `reviews.py` ->
`control.py` -> `server.py` -> `agents/` -> `llm.py` -> `demos/` -> `attacks/`

## Files: kya karti hai, aur judge kya poochega

### network/
**identity.py** - Har agent ke paas private aur public key hai. ID public key ka fingerprint
hai. Har message sign hota hai aur `check_message` signature check karta hai.
*Q: Koi Planner ka naam copy kare to?* A: Naam copy hoga, ID nahi. ID ke liye private key chahiye.

**profile.py** - Agent ka naam, skills aur permissions. Owner isko sign karta hai. `name_shape`
"P1anner" aur "Planner" ko same maanta hai.
*Q: Agent khud ko "hire" permission de sakta hai?* A: Nahi, owner ka signature toot jaayega.

**registry.py** - Kaun network par hai, kaun suspended ya paused hai. Signature, suspension,
action, age aur one-time number isi order me check hote hain.
*Q: Purana message dobara bhejein to?* A: One-time number use ho chuka hai, refuse hoga.

**trust.py** - Sirf hisaab, koi database nahi. Passed = points jodo, false work = aadha.
*Q: Trust kahan save hota hai?* A: Kahin nahi. Har baar receipts se dobara gina jaata hai.

**discovery.py** - Skill aur size ke hisaab se 3 best agents, aur baaki ko kyun chhoda uska
reason. Size-1 jobs me newcomers pehle aate hain.
*Q: Naye agent ko kaam kaise milega?* A: Size-1 jobs se. 3 fail jobs ke baad ye mauka khatam.

**jobs.py** - Jobs ki table. `public_view` bina check hua kaam chhupata hai. `question_words`
Solver ko sirf sawaal ke shabd deta hai.
*Q: Solver Writer ka jawab dekh sakta hai?* A: Nahi. Test har page, log aur reply me dhoondhta hai.

**hiring.py** - Hire, accept aur "not sure". `/discover` wale rules yahan dobara chalte hain.
*Q: `/discover` skip karke seedha hire karein to?* A: Network `why_not` phir chalata hai, refuse hoga.

**work.py** - Delivery ka shape theek hai ya nahi: kitne items, padhne layak sum, sawaal repeat nahi.
*Q: Error me jawab kyun nahi likha?* A: Error public log me jaata hai, wahan se Solver padh leta.

**checker.py** - Sum ko tukdon me todkar `Fraction` se hal karta hai. Phir sides compare karta hai.
*Q: eval kyun nahi?* A: eval kisi bhi code ko chala deta. Yahan sirf numbers aur + - * / ( ) chalte hain.

**judge.py** - Kaam leta hai, checker chalata hai, result deta hai. Do side alag bolein to doosre
Solver ka wait karta hai.
*Q: Do logon me jhagda ho to galat kaun?* A: Do se pata nahi chalta. Teesra owner decide karta hai.

**receipts.py** - Har checked job ki receipt, network ki key se signed. Badli hui receipt count nahi hoti.
*Q: Database me points badal dein to?* A: Signature fail hoga aur receipt ignore ho jaayegi.

**reputation.py** - Points kab milte hain: passed, verified customer, aur har skill ko ek order me
ek hi baar. Penalty aur suspension bhi yahin.
*Q: 100 fake agents aapas me kaam karein to?* A: Verified customer nahi hai, to 0 points.

**reviews.py** - Review ke liye receipt chahiye. Same owner ke 3 fake reviews par fakes suspend aur
boss ka trust aadha.
*Q: Main dushman ke liye fake reviews daalkar use phasa doon?* A: Nahi, saza sirf same owner par hai.

**customers.py** - Verified customer mark karne ka function. Koi web address ise nahi chalata.
*Q: Verified kaun banata hai?* A: Ek insaan, network ke apne computer par. Ye trust ki jad hai.

**control.py** - Diary (log), stop, start, pause, resume. Secret token ke bina button nahi chalta.
*Q: Kaam ke beech me stop karein to?* A: Har action refuse hota hai, job adhoora rehta hai.

**state.py** - Web page ke liye sab kuch ek jagah. **server.py** - Web addresses, asli rules
doosri files me. **start.py** - Server ko alag program ki tarah chalata hai, naya token banata hai.
*Q: `/state` me secret dikh sakta hai?* A: Nahi, test keys, token aur unchecked jawab dhoondhta hai.

### agents/ aur llm.py
**client.py** - Request sign karke bhejta hai. Network stopped ho to wait karta hai.
**worker.py** - Sab agents ka loop: join, job ka wait, accept, kaam, deliver.
**planner.py, writer.py, solver.py** - Teen alag programs, alag keys. **school.py** - Customer.
**bad_solver.py** - Attack ke liye jhootha Solver.
*Q: Planner fail ho jaaye to?* A: 3 try ke baad saaf bolta hai "I FAILED" aur job wapas karta hai.

**llm.py** - Replay (default), live aur record. Sab agents milakar ek run me max 30 calls.
*Q: Ye asli AI hai ya saved?* A: Screen ki "REPLAY MODE" line dikhao. Kabhi mat chhupana.

### demos/ aur attacks/
**stage.py** - Temporary network aur programs start karta hai, aur error par bhi sab band karta hai.
**worksheet.py** - Main demo. **record.py** - Asli AI ke replies save. **control.py** - stop/pause commands.
**attacks/common.py** - Verdict: ek bhi check NO ho to GOT THROUGH. **trading.py** - Ring aur
sleeper ke asli jobs, bina AI ke.
*Q: Made-up history kya hai?* A: Demo ke agents ka jhootha past. Screen aur receipt dono par likha hai.

## Tumhare liye ek chhota change

`network/discovery.py` me `NEWCOMER_CHANCES = 3` ko `2` karo aur `python run.py attack sleeper`
chalao. Pehle socho output me kya badlega, phir dekho. (Is se ek test fail hoga: socho kaunsa aur kyun.) Baad me wapas 3 kar dena.

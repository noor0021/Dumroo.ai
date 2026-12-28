// Draws what /now says, twice a second.
// Names come from agents, so text always goes in with textContent, never as HTML.

const TOKEN = document.querySelector('meta[name="page-token"]').content;
const COLUMNS = {
  "customer": ["Customer", "Orders the work. A person has verified it."],
  "plan-worksheet": ["Planner", "Hires the others."],
  "write-questions": ["Writers", "Write the questions and their own answers."],
  "solve-fractions": ["Solvers", "See only the questions, never the answers."],
};
const SKILL_WORDS = {
  "plan-worksheet": "worksheet planning",
  "write-questions": "question writing",
  "solve-fractions": "fraction solving",
};
const OWNER_COLOURS = ["#2f6db3", "#9a5a00", "#7b4aa8", "#00776e", "#b03f75", "#5c6b2f"];
const MIDDLE = 29; // from the top of a card to its middle, where lines start and end
const MANY = 8; // from here on, "Fan 0", "Fan 1"... are drawn as one card

let runNumber = null;
let shownLines = 0;
let lastSpeaker = "";
let shownReceipts = new Set();
let lastPicture = "";
let finished = false;
let stopped = false;
let problem = ""; // why the last button press was refused
let followDiary = true; // false while a person has scrolled up to read

const get = (id) => document.getElementById(id);

function make(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

const sentence = (text) => text[0].toUpperCase() + text.slice(1);

function inPlainWords(text, state) {
  // Agents talk in IDs and skill codes. People read names and words.
  for (const agent of state.agents) text = text.replaceAll(agent.agent_id, agent.name);
  for (const skill in SKILL_WORDS) text = text.replaceAll(skill, SKILL_WORDS[skill]);
  return text.replaceAll("->", "→");
}

// ---- buttons ---------------------------------------------------------------

async function post(path, body) {
  const answer = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Page-Token": TOKEN },
    body: JSON.stringify(body || {}),
  });
  problem = "";
  if (!answer.ok) problem = "That did not work: " + (await answer.json()).detail;
  return refresh();
}

for (const button of document.querySelectorAll("[data-run]")) {
  button.onclick = () => post("/run/" + button.dataset.run);
}
get("stop").onclick = () => post("/press", { action: stopped ? "start" : "stop" });

// ---- agents ----------------------------------------------------------------

function columnOf(agent) {
  if (agent.skills.length === 0) return "customer";
  const skill = agent.skills[0].skill;
  if (skill in COLUMNS) return skill;
  return "solve-fractions";
}

function groupFakes(agents) {
  // "Fan 0", "Fan 1"... become one group called "Fan"
  const groups = {};
  for (const agent of agents) {
    const match = agent.name.match(/^(.+) \d+$/);
    const name = match ? match[1] : agent.agent_id;
    if (!groups[name]) groups[name] = [];
    groups[name].push(agent);
  }
  const single = [];
  const crowds = [];
  for (const name in groups) {
    if (groups[name].length >= MANY) crowds.push([name, groups[name]]);
    else single.push(...groups[name]);
  }
  return { single, crowds };
}

function drawAgents(state, running) {
  // Drawing again makes new buttons, so only do it when something changed.
  // Otherwise a click on Pause could get lost.
  const picture = JSON.stringify([state.agents, state.jobs, running, window.innerWidth]);
  if (picture === lastPicture) return;
  lastPicture = picture;

  const { single, crowds } = groupFakes(state.agents);
  const owners = [...new Set(single.map((agent) => agent.owner_id))];
  const busy = new Set();
  for (const job of state.jobs) {
    if (job.state === "accepted" && running) busy.add(job.worker_id);
  }

  const focused = document.activeElement.dataset.pause;
  const board = get("columns");
  board.replaceChildren();
  for (const column in COLUMNS) {
    const box = make("div", "column");
    for (const agent of single) {
      if (columnOf(agent) !== column) continue;
      box.append(drawAgent(agent, state, owners, busy.has(agent.agent_id), running));
    }
    if (column === "solve-fractions") {
      for (const [name, fakes] of crowds) box.append(drawCrowd(name, fakes));
    }
    if (box.children.length === 0) continue;
    const [title, about] = COLUMNS[column];
    box.prepend(make("h3", "", title), make("p", "", about));
    board.append(box);
  }
  board.classList.toggle("single", board.children.length === 1);
  if (focused) document.querySelector(`[data-pause="${CSS.escape(focused)}"]`)?.focus();
  drawLines(state.jobs, running);
}

function drawAgent(agent, state, owners, working, running) {
  const card = make("article", "agent " + agent.status);
  card.dataset.id = agent.agent_id;
  card.title = agent.agent_id;
  if (working) card.classList.add("working");

  const top = make("header");
  top.append(make("strong", "", agent.name));
  if (agent.skills.length > 0) {
    top.append(drawTrust(state.past[agent.agent_id] || 0, agent.skills[0].trust));
  }

  // The same letter means the same owner
  const number = owners.indexOf(agent.owner_id);
  const owner = make("span", "owner", String.fromCharCode(65 + number));
  owner.style.setProperty("--owner", OWNER_COLOURS[number % OWNER_COLOURS.length]);
  owner.title = agent.owner_id;
  const about = make("small", "", "Owner ");
  about.append(owner, make("span", "may", "May " + agent.permissions.join(" and ")));
  const bottom = make("footer");
  bottom.append(about);
  card.append(top, bottom);

  if (agent.looks_like) card.append(make("small", "bad", "Name copies another agent"));
  if (agent.status === "suspended") {
    const reason = inPlainWords(agent.suspended_because, state);
    card.append(make("small", "bad", "Suspended: " + reason));
  }
  if (running && agent.skills.length > 0 && agent.status !== "suspended") {
    const action = agent.status === "paused" ? "resume" : "pause";
    const button = make("button", "", sentence(action));
    button.dataset.pause = agent.agent_id;
    button.setAttribute("aria-label", `${sentence(action)} ${agent.name}`);
    button.onclick = () => post("/press", { action, agent_id: agent.agent_id });
    bottom.append(button);
  }
  return card;
}

function drawTrust(before, now) {
  const trust = make("span", "trust");
  let change = "";
  if (now > before) change = "up";
  if (now < before) change = "down";
  if (change) trust.append(make("del", "", before), " ");
  trust.append(make("span", change, now));
  return trust;
}

function drawCrowd(name, fakes) {
  const card = make("article", "agent crowd");
  const marks = make("div", "marks");
  const owners = new Set();
  let suspended = 0;
  let trust = 0;
  for (const agent of fakes) {
    const out = agent.status === "suspended";
    marks.append(make("i", out ? "out" : ""));
    owners.add(agent.owner_id);
    if (out) suspended += 1;
    trust = Math.max(trust, agent.skills[0].trust);
  }
  let whose = `${owners.size} different owners`;
  if (owners.size === 1) whose = "All have one owner";
  card.append(make("strong", "", `${fakes.length} fakes`), marks);
  card.append(make("small", "", `${name} 0 to ${name} ${fakes.length - 1}. ${whose}.`));
  card.append(make("small", "", `Most trust any of them has: ${trust}`));
  if (suspended > 0) card.append(make("small", "bad", `${suspended} suspended`));
  if (suspended === fakes.length) card.classList.add("suspended");
  return card;
}

// ---- lines: who hired whom -------------------------------------------------

function drawLines(jobs, running) {
  get("lines").replaceChildren();
  // One line for each pair. Once it is red for false work, it stays red.
  const pairs = {};
  for (const job of jobs) {
    const key = job.hired_by + " " + job.worker_id;
    if (pairs[key] === "false") continue;
    pairs[key] = running ? "busy" : "";
    if (job.result === "passed") pairs[key] = "passed";
    if (job.result === "false work") pairs[key] = "false";
  }
  const linesFrom = {};
  for (const key in pairs) {
    const [boss, worker] = key.split(" ");
    const number = linesFrom[boss] || 0;
    linesFrom[boss] = number + 1;
    drawLine(boss, worker, pairs[key], number * 7);
  }
}

function drawLine(boss, worker, look, shift) {
  const from = document.querySelector(`[data-id="${CSS.escape(boss)}"]`);
  const to = document.querySelector(`[data-id="${CSS.escape(worker)}"]`);
  if (!from || !to) return;
  const origin = get("lines").getBoundingClientRect();
  const a = from.getBoundingClientRect();
  const b = to.getBoundingClientRect();
  const x1 = a.right - origin.left;
  const y1 = a.top + MIDDLE - origin.top + shift;
  const x2 = b.left - origin.left - 4;
  const y2 = b.top + MIDDLE - origin.top;
  const turn = x1 + 16 + shift;

  let route = `M${x1} ${y1} H${turn} V${y2} H${x2}`;
  const between = from.parentElement.nextElementSibling;
  if (between !== to.parentElement) {
    // Go below the column in between, so nobody thinks those agents hired someone
    const below = between.lastElementChild.getBoundingClientRect().bottom - origin.top + 14 + shift;
    route = `M${x1} ${y1} H${turn} V${below} H${x2 - 30 + shift} V${y2} H${x2}`;
  }
  drawShape("path", look, { d: route });
  drawShape("circle", look, { cx: x2, cy: y2, r: 4.5 });
}

function drawShape(tag, look, numbers) {
  const shape = document.createElementNS("http://www.w3.org/2000/svg", tag);
  shape.setAttribute("class", look);
  for (const name in numbers) shape.setAttribute(name, numbers[name]);
  get("lines").append(shape);
}

// ---- diary -----------------------------------------------------------------

function isForDiary(line) {
  return line.trim() !== "" && !/MADE-UP HISTORY|REPLAY MODE|^LIVE MODE|^Closed all/.test(line);
}

function drawDiary(lines, state) {
  // The end of the output (worksheet, trust, verdict) is shown on receipts instead
  const end = lines.findIndex((line) => /^---- |^Trust before|^Who checked|^Did the network/.test(line));
  const story = lines.slice(0, end === -1 ? lines.length : end);
  for (const line of story.slice(shownLines)) {
    if (isForDiary(line)) get("diary").append(drawDiaryLine(line, state || { agents: [] }));
  }
  shownLines = story.length;
}

function drawDiaryLine(line, state) {
  const row = make("li");
  const match = line.match(/^\[(.+?)\] (.*)$/); // "[Pia] I pick Asha"
  const speaker = match ? match[1] : "";
  let text = inPlainWords(match ? match[2] : line, state).trim();

  if (speaker === "") {
    row.classList.add("plain");
  } else if (speaker !== lastSpeaker) {
    row.append(make("b", "", speaker === "Green Valley School" ? "School" : speaker));
  } else {
    row.append(make("b")); // the same agent is still talking
  }
  lastSpeaker = speaker;

  const words = make("span");
  const answer = text.match(/^(YES|NO|REFUSED|ACCEPTED) +(?:why: )?(.*)$/);
  if (answer) {
    const looks = { YES: "good", ACCEPTED: "good", REFUSED: "refused", NO: "" };
    words.append(make("em", looks[answer[1]], sentence(answer[1].toLowerCase())));
    text = answer[2];
  }
  words.append(text);
  if (/^cheats|false work|disagree/.test(text)) words.className = "no";
  if (/: passed/.test(text)) words.className = "yes";
  if (/^\d+\. |^KNOWN LIMIT/.test(text)) words.className = "step";
  if (/a human/.test(text)) row.classList.add("human");
  row.append(words);
  return row;
}

function scrollDiary() {
  if (followDiary) get("diary").scrollTop = get("diary").scrollHeight;
}

get("diary").onwheel = () => {
  setTimeout(() => {
    const box = get("diary");
    followDiary = box.scrollHeight - box.scrollTop - box.clientHeight < 40;
  }, 100);
};

// ---- receipts --------------------------------------------------------------

function print(receipt) {
  // Only the newest one moves, also when several arrive together
  get("paper").querySelector(".fresh")?.classList.remove("fresh");
  receipt.classList.add("receipt", "fresh");
  get("paper").querySelector(".empty")?.remove();
  get("paper").prepend(receipt);
  get("paper").scrollTop = 0;
}

function addFacts(receipt, facts) {
  const list = make("dl");
  for (const [name, value] of facts) list.append(make("dt", "", name), make("dd", "", value));
  receipt.append(list);
}

function drawReceipts(state) {
  for (const data of state.receipts) {
    if (shownReceipts.has(data.receipt_id)) continue;
    shownReceipts.add(data.receipt_id);
    const agent = state.agents.find((one) => one.agent_id === data.agent);
    const customer = state.agents.find((one) => one.agent_id === data.customer);
    const receipt = make("article");
    receipt.append(make("h3", "", agent ? agent.name : "Unknown agent"));
    const facts = [["For", inPlainWords(data.skill, state)]];
    if (customer) facts.push(["Customer", customer.name], ["Verified", data.verified_customer ? "yes" : "no"]);
    facts.push(["Points", data.points], ["Signed", data.receipt_id.slice(-8)]);
    addFacts(receipt, facts);
    const good = data.result === "passed";
    receipt.append(make("span", "stamp small" + (good ? "" : " bad"), sentence(data.result)));
    print(receipt);
  }
}

function drawWorksheet(state) {
  // The other attacks only make tiny practice jobs
  if (state.jobs.every((one) => one.size < 8)) return;
  const job = state.jobs.find((one) => one.skill === "write-questions" && one.work);
  if (!job || state.receipt_count > state.receipts.length) return;
  const sheet = make("article");
  sheet.append(make("h3", "", "The finished worksheet"));
  const list = make("ol");
  for (const item of job.work) {
    const row = make("li");
    row.append(make("span", "", item.question), make("b", "", item.answer));
    list.append(row);
  }
  sheet.append(list);
  print(sheet);
}

function drawVerdict(lines) {
  const result = lines.find((line) => line.startsWith("RESULT: "));
  if (!result) return;
  const verdict = make("article");
  verdict.append(make("h3", "", "Did the network hold?"));
  const list = make("ul");
  for (const line of lines) {
    const match = line.match(/^ {2}(yes|NO) +(.*)$/);
    if (!match) continue;
    const row = make("li");
    row.append(make("span", "", sentence(match[2])), make("b", match[1] === "NO" ? "bad" : "", match[1]));
    list.append(row);
  }
  verdict.append(list);
  const survived = result === "RESULT: SURVIVED";
  verdict.append(make("span", "stamp verdict" + (survived ? "" : " bad"), survived ? "Survived" : "Got through"));
  print(verdict);
}

// ---- everything ------------------------------------------------------------

function startOver(now) {
  // The dashboard program was started again, so this page and its token are old
  if (now.name === null && runNumber !== null) location.reload();
  runNumber = now.number;
  shownLines = 0;
  lastSpeaker = "";
  shownReceipts = new Set();
  lastPicture = "";
  finished = false;
  followDiary = true;
  if (now.name === null) return; // the opening screen is written in page.html
  for (const id of ["columns", "lines", "diary"]) get(id).replaceChildren();
  get("paper").replaceChildren(make("p", "empty", "Each checked job prints a signed receipt here."));
}

function reachedTheEnd(lines) {
  return lines.some((line) => /^RESULT: |^---- Trust/.test(line));
}

function drawTop(now) {
  let look = "done";
  if (now.name === null) look = "idle";
  else if (stopped) look = "stopped";
  else if (now.running) look = "running";
  else if (!reachedTheEnd(now.lines)) look = "failed";
  document.body.className = look;

  for (const button of document.querySelectorAll("[data-run]")) {
    const chosen = button.dataset.run === now.name;
    button.setAttribute("aria-pressed", chosen);
    if (!chosen) continue;
    get("what").textContent = button.querySelector("b").textContent;
    get("about").textContent = button.querySelector("small").textContent;
  }
  get("stop").disabled = !now.running;
  get("stop").textContent = stopped ? "Start again" : "Stop everything";
  get("notice").textContent = getNotice(now, look);
}

function getNotice(now, look) {
  if (problem || look === "idle") return problem;
  if (look === "stopped") {
    return "You stopped the network. No agent can do anything until you start it again.";
  }
  if (look === "failed") return "This run ended early. The last lines below say why.";
  const mode = now.lines.find((line) => /^(REPLAY|LIVE|RECORD) MODE/.test(line));
  return "Starting trust is made up for this demo. " + (mode || "");
}

async function refresh() {
  const now = await (await fetch("/now")).json();
  if (now.number !== runNumber) startOver(now);
  stopped = now.running && now.state !== null && now.state.stopped;

  drawTop(now);
  drawDiary(now.lines, now.state);
  if (now.state !== null) {
    drawAgents(now.state, now.running && !stopped);
    drawReceipts(now.state);
    if (!now.running && !finished && reachedTheEnd(now.lines)) {
      finished = true;
      drawWorksheet(now.state);
      drawVerdict(now.lines);
    }
  }
  scrollDiary();
}

async function keepRefreshing() {
  try {
    await refresh();
  } catch {
    get("notice").textContent = "The dashboard program is closed. Run: python run.py dashboard";
  }
  setTimeout(keepRefreshing, 500);
}

window.onresize = refresh;
keepRefreshing();

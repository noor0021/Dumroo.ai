// Draws what /now says, twice a second.
// Names come from agents, so text always goes in with textContent, never as HTML.

const TOKEN = document.querySelector('meta[name="page-token"]').content;
const COLUMNS = ["customer", "plan-worksheet", "write-questions", "solve-fractions"];
const JOB_WORDS = {
  "plan-worksheet": "Plans worksheets",
  "write-questions": "Writes questions",
  "solve-fractions": "Solves fractions",
};
const OWNER_COLOURS = ["#2f6db3", "#d98a00", "#7b4aa8", "#00857c", "#b8487a", "#5c6b2f"];
const MANY = 8; // from here on, "Fan 0", "Fan 1"... are drawn as one card

let runNumber = null;
let shownLines = 0;
let shownReceipts = new Set();
let finished = false;
let stopped = false;
let followDiary = true; // false while a person has scrolled up to read

const get = (id) => document.getElementById(id);

function make(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

// ---- buttons ---------------------------------------------------------------

async function post(path, body) {
  const answer = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Page-Token": TOKEN },
    body: JSON.stringify(body || {}),
  });
  if (!answer.ok) get("notice").textContent = (await answer.json()).detail;
  return refresh();
}

for (const button of document.querySelectorAll("[data-run]")) {
  button.onclick = () => post("/run/" + button.dataset.run);
}
get("stop").onclick = () => post("/press", { action: stopped ? "start" : "stop" });

// ---- agents ----------------------------------------------------------------

function columnOf(agent) {
  if (agent.skills.length === 0) return "customer";
  for (const column of COLUMNS) {
    if (agent.skills[0].skill === column) return column;
  }
  return "solve-fractions";
}

function groupFakes(agents) {
  // "Fan 0", "Fan 1"... become one group called "Fan"
  const groups = {};
  for (const agent of agents) {
    const match = agent.name.match(/^(.+) \d+$/);
    if (match) (groups[match[1]] ||= []).push(agent);
  }
  const single = agents.filter((agent) => {
    const match = agent.name.match(/^(.+) \d+$/);
    return !match || groups[match[1]].length < MANY;
  });
  const crowds = Object.entries(groups).filter(([, members]) => members.length >= MANY);
  return { single, crowds };
}

function drawAgents(state, running) {
  const { single, crowds } = groupFakes(state.agents);
  const owners = [...new Set(single.map((agent) => agent.owner_id))];
  const busy = new Set();
  for (const job of state.jobs) {
    if (job.state === "accepted" && running) busy.add(job.worker_id);
  }

  const board = get("columns");
  board.replaceChildren();
  for (const column of COLUMNS) {
    const members = single.filter((agent) => columnOf(agent) === column);
    const here = column === "solve-fractions" ? crowds : [];
    if (members.length + here.length === 0) continue;
    const box = make("div", "column");
    for (const agent of members) {
      const card = drawAgent(agent, state, busy.has(agent.agent_id), running);
      card.style.setProperty("--owner", OWNER_COLOURS[owners.indexOf(agent.owner_id) % 6]);
      box.append(card);
    }
    for (const [name, fakes] of here) box.append(drawCrowd(name, fakes));
    board.append(box);
  }
  board.classList.toggle("single", board.children.length === 1);
  drawLines(state.jobs, running);
}

function drawAgent(agent, state, working, running) {
  const card = make("article", "agent " + agent.status + (working ? " working" : ""));
  card.dataset.id = agent.agent_id;
  const top = make("header");
  top.append(make("strong", "", agent.name));
  card.append(top);

  let about = "Verified customer";
  if (agent.skills.length > 0) {
    top.append(drawTrust(state.past[agent.agent_id] || 0, agent.skills[0].trust));
    about = JOB_WORDS[agent.skills[0].skill] || agent.skills[0].skill;
  }
  card.append(make("small", "", `${about}. May ${agent.permissions.join(" and ")}.`));
  const bottom = make("footer");
  bottom.append(make("small", "", "Owner " + agent.owner_id.split("_")[1].slice(0, 6)));
  card.append(bottom);
  if (agent.looks_like) card.append(make("small", "bad", "Name copies another agent"));
  if (agent.status === "suspended") {
    card.append(make("small", "bad", "Suspended: " + withNames(agent.suspended_because, state)));
  }
  if (running && agent.skills.length > 0 && agent.status !== "suspended") {
    const action = agent.status === "paused" ? "resume" : "pause";
    const button = make("button", "", action === "pause" ? "Pause" : "Resume");
    button.onclick = () => post("/press", { action, agent_id: agent.agent_id });
    bottom.append(button);
  }
  return card;
}

function drawTrust(before, now) {
  const trust = make("span", "trust");
  trust.title = "Trust";
  if (before !== now) trust.append(make("del", "", before), " ");
  trust.append(make("span", now > before ? "up" : now < before ? "down" : "", now));
  return trust;
}

function drawCrowd(name, fakes) {
  const card = make("article", "agent");
  const suspended = fakes.filter((agent) => agent.status === "suspended").length;
  const trust = Math.max(...fakes.map((agent) => agent.skills[0].trust));
  const owners = new Set(fakes.map((agent) => agent.owner_id)).size;
  card.append(make("strong", "", `${fakes.length} fakes`));
  card.append(make("small", "", `Called ${name} 0 to ${name} ${fakes.length - 1}`));
  card.append(make("small", "", owners === 1 ? "All have one owner" : `${owners} different owners`));
  card.append(make("small", "", `Most trust any of them has: ${trust}`));
  if (suspended > 0) card.append(make("small", "bad", `${suspended} suspended`));
  if (suspended === fakes.length) card.classList.add("suspended");
  return card;
}

function drawLines(jobs, running) {
  const svg = get("lines");
  const origin = svg.getBoundingClientRect();
  svg.replaceChildren();
  for (const job of jobs) {
    const from = document.querySelector(`[data-id="${CSS.escape(job.hired_by)}"]`);
    const to = document.querySelector(`[data-id="${CSS.escape(job.worker_id)}"]`);
    if (!from || !to) continue;
    const a = from.getBoundingClientRect();
    const b = to.getBoundingClientRect();
    const [x1, y1] = [a.right - origin.left, a.top + a.height / 2 - origin.top];
    const [x2, y2] = [b.left - origin.left, b.top + b.height / 2 - origin.top];
    const middle = (x1 + x2) / 2;
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", `M${x1} ${y1} C${middle} ${y1} ${middle} ${y2} ${x2} ${y2}`);
    let look = running ? "busy" : "";
    if (job.result === "passed") look = "passed";
    if (job.result === "false work") look = "false";
    path.setAttribute("class", look);
    svg.append(path);
  }
}

// ---- diary -----------------------------------------------------------------

function withNames(text, state) {
  // Long IDs are hard to read, so show the name when we know it
  for (const agent of state.agents) text = text.replaceAll(agent.agent_id, agent.name);
  return text;
}

function isForDiary(line) {
  return line.trim() !== "" && !/MADE-UP HISTORY|REPLAY MODE|^LIVE MODE|^Closed all/.test(line);
}

function drawDiary(lines, state) {
  // The end of the output (worksheet, trust, verdict) is shown on receipts instead
  const end = lines.findIndex((line) => /^---- |^Trust before|^Who checked|^Did the network/.test(line));
  const story = lines.slice(0, end === -1 ? lines.length : end);
  const box = get("diary");

  for (const line of story.slice(shownLines).filter(isForDiary)) {
    const row = make("li");
    const match = line.match(/^\[(.+?)\] (.*)$/);
    const text = withNames(match ? match[2] : line.trim(), state || { agents: [] });
    if (match) row.append(make("b", "", match[1] === "Green Valley School" ? "School" : match[1]));
    row.append(text);
    if (/^\s*(NO |REFUSED|cheats)|false work|disagree/.test(text)) row.classList.add("no");
    if (/^\s*(YES |ACCEPTED)|: passed/.test(text)) row.classList.add("yes");
    if (/a human/.test(text)) row.classList.add("human");
    box.append(row);
  }
  shownLines = story.length;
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
    const facts = [["For", data.skill]];
    if (customer) facts.push(["Customer", customer.name], ["Verified", data.verified_customer ? "yes" : "no"]);
    facts.push(["Points", data.points], ["Signed", data.receipt_id.slice(-8)]);
    addFacts(receipt, facts);
    const good = data.result === "passed";
    receipt.append(make("span", "stamp small" + (good ? "" : " bad"), sentence(data.result)));
    print(receipt);
  }
}

const sentence = (text) => text[0].toUpperCase() + text.slice(1);

function drawWorksheet(state) {
  // The other attacks only make tiny practice jobs
  if (state.jobs.every((one) => one.size < 8)) return;
  const job = state.jobs.find((one) => one.skill === "write-questions" && one.work);
  if (!job || state.receipt_count > state.receipts.length) return;
  const sheet = make("article");
  sheet.append(make("h3", "", "The finished worksheet"));
  const list = make("ol");
  for (const [number, item] of job.work.entries()) {
    const row = make("li");
    row.append(make("b", "", item.answer), `${number + 1}. ${item.question}`);
    list.append(row);
  }
  sheet.append(list);
  print(sheet);
}

function drawVerdict(lines, state) {
  const result = lines.find((line) => line.startsWith("RESULT: "));
  if (!result) return;
  const verdict = make("article");
  verdict.append(make("h3", "", "Did the network hold?"));
  const list = make("ul");
  for (const line of lines) {
    const match = line.match(/^ {2}(yes|NO) +(.*)$/);
    if (!match) continue;
    const row = make("li");
    row.append(make("b", "", match[1]), sentence(match[2]));
    list.append(row);
  }
  verdict.append(list);
  const survived = result === "RESULT: SURVIVED";
  verdict.append(make("span", "stamp" + (survived ? "" : " bad"), survived ? "Survived" : "Got through"));
  print(verdict);
}

// ---- everything ------------------------------------------------------------

function startOver(now) {
  runNumber = now.number;
  shownLines = 0;
  shownReceipts = new Set();
  finished = false;
  followDiary = true;
  for (const id of ["columns", "lines", "diary"]) get(id).replaceChildren();
  get("paper").replaceChildren(make("p", "empty", "Each checked job prints a signed receipt here."));
}

function drawNotice(now) {
  const notice = get("notice");
  notice.classList.toggle("stopped", stopped);
  if (now.name === null) {
    notice.textContent = "Nothing is running. Make a worksheet, or attack the network.";
  } else if (stopped) {
    notice.textContent = "You stopped the network. No agent can do anything until you start it again.";
  } else {
    const mode = now.lines.find((line) => /^(REPLAY|LIVE|RECORD) MODE/.test(line));
    const past = "The trust agents start with is made up for this demo. ";
    notice.textContent = past + (mode || "");
  }
}

async function refresh() {
  const now = await (await fetch("/now")).json();
  if (now.number !== runNumber) startOver(now);
  stopped = now.running && now.state !== null && now.state.stopped;

  for (const button of document.querySelectorAll("[data-run]")) {
    button.setAttribute("aria-pressed", button.dataset.run === now.name);
  }
  get("stop").disabled = !now.running;
  get("stop").textContent = stopped ? "Start again" : "Stop everything";
  drawNotice(now);
  drawDiary(now.lines, now.state);
  if (now.state === null) return;
  drawAgents(now.state, now.running && !stopped);
  scrollDiary();
  drawReceipts(now.state);
  if (!now.running && !finished) {
    finished = true;
    drawWorksheet(now.state);
    drawVerdict(now.lines, now.state);
  }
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

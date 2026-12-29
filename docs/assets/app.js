"use strict";
const $ = id => document.getElementById(id);
const live = document.documentElement.dataset.engine === "api";
let data, busy = false, cap = 48, goal = "priority", model = false;

function notice(message, alert = false) {
  $("message").textContent = message;
  $("message").classList.toggle("alert", alert);
}
function node(tag, value, cls) {
  const el = document.createElement(tag);
  if (value !== undefined) el.textContent = value;
  if (cls) el.className = cls;
  return el;
}
function metric(id, value, max) {
  $(id).replaceChildren(String(value), node("span", " / " + max));
}
function track(value, max) {
  const line = node("div", undefined, "track");
  const bar = node("div");
  bar.style.width = (100 * value / max) + "%";
  line.append(bar);
  return line;
}
function row(job, route) {
  const tr = node("div", undefined, "assign");
  const left = node("div");
  left.append(node("strong", job.title),
    node("small", job.site + " · " + job.points + " pts"));
  const person = node("div", undefined, "person");
  const right = node("div", route ? route.minutes + " min" : "—", "minutes");
  if (route) {
    const icon = node("span", route.tech[0], "icon " + route.tech.toLowerCase());
    icon.setAttribute("aria-hidden", "true");
    const label = node("div", route.tech);
    if (route.tech === "Zoya") label.append(node("small", "Reserve"));
    person.append(icon, label);
    right.append(track(route.minutes, job.limit));
    right.title = "Arrival limit " + job.limit + " min";
  } else {
    person.append(node("span", "Open", "open"));
  }
  tr.append(left, person, right);
  return tr;
}
function compare(plan, baseline, jobs, objective) {
  const unit = objective === "priority" ? "pts" : "visits";
  const max = unit === "pts" ? jobs.reduce((n,j) => n + j.points, 0) : jobs.length;
  $("bars").replaceChildren();
  for (const [title, result] of [["Agent plan", plan], ["Nearest first", baseline]]) {
    const val = unit === "pts" ? result.points : result.picks.length;
    const bar = node("div", undefined, "bar");
    bar.append(node("span", title), track(val, max), node("b", val + " " + unit));
    $("bars").append(bar);
  }
  $("greedy").replaceChildren(...jobs.map(j => {
    const q = baseline.picks.find(x => x.job === j.id);
    return node("p", j.title + " · " + (q ? q.tech + ", " + q.minutes + " min" : "Open"));
  }));
  let text;
  if (data.revision === 0 && baseline.unfilled.includes("T2") && !plan.unfilled.includes("T2")) {
    text = "Maya is closest to the router, but only she can fix the power relay on the regular crew. Sending Dev to the router keeps Maya free.";
  } else if (data.revision && data.cap === 35) {
    text = objective === "coverage"
      ? "This plan covers three visits but leaves the eight-point power relay open. Impact mode protects the relay and covers two visits."
      : "Reserving Zoya for the power relay protects eight points. Visit count mode can fit three repairs by leaving the relay open.";
  } else if (plan.unfilled.length) {
    text = "The travel limit and available skills leave " + plan.unfilled.length +
      " ticket open. " + (plan.reserve ? "Zoya covers the power relay as backup." : "Try a higher team travel limit.");
  } else {
    text = plan.reserve ? "Zoya covers the power relay. The reserve quote lets all four visits fit." :
      "All visits fit within the limit without calling in the reserve engineer.";
  }
  $("explanation").textContent = text;
}
function render() {
  const {revision, current, status, jobs, plan, baseline, bookings, trace, objective} = data;
  const pending = status === "review";
  const stale = current !== revision && pending;
  document.querySelectorAll("[data-goal]").forEach(b => b.setAttribute("aria-pressed", b.dataset.goal === goal));
  document.querySelectorAll("[data-cap]").forEach(b => b.setAttribute("aria-pressed", Number(b.dataset.cap) === cap));
  $("absence").disabled = current > 0 || !pending;
  $("absence").textContent = current ? "Maya is off shift" : "Take Maya off shift";
  $("panels").hidden = !plan;
  if (!plan) {
    notice("The agent could not verify a feasible route. No visits were booked. Start a new shift.", true);
    return;
  }
  $("version").textContent = (revision ? "Revised" : "Proposed") + " visits · v" + (revision + 1);
  $("status").dataset.state = stale ? "stale" : status;
  $("status").textContent = stale ? "Outdated" : {review:"In review",approved:"Approved",rejected:"Rejected"}[status];
  metric("count", plan.picks.length, jobs.length);
  metric("time", plan.minutes, cap);
  metric("points", plan.points, jobs.reduce((n,j) => n + j.points, 0));
  $("rows").replaceChildren(...jobs.map(j => row(j, plan.picks.find(q => q.job === j.id))));
  $("booked").textContent = bookings.length + " simulated bookings";
  $("actionsTitle").textContent = pending ? "Your decision" : "Shift closed";
  $("approve").parentElement.hidden = !pending;
  $("approve").textContent = stale ? "Test old approval" : revision ? "Approve revision" : "Approve plan";
  compare(plan, baseline, jobs, objective);
  $("steps").textContent = trace.length + " events";
  $("trace").replaceChildren(...trace.map(entry => {
    const li = node("li", undefined, entry.event === "stale" ? "issue" : "");
    li.append(node("b", entry.event), node("small", entry.detail));
    return li;
  }));
  $("trace").scrollTop = revision || !pending ? $("trace").scrollHeight : 0;
  const details = data.model_fallback ? " Model unavailable or invalid. Used the local policy." : "";
  const picked = goal === "interpret" ? " Selected goal · " + objective + "." : "";
  if (status === "approved") notice("Approved. " + bookings.length + " simulated visits saved. Restart to compare another plan.");
  else if (status === "rejected") notice("Plan rejected. No bookings were made.");
  else if (stale) notice("Maya is off shift. The plan below is outdated. Test the old approval to trigger a new search.", true);
  else if (revision) notice("Old approval discarded. Review this new plan before any bookings are saved." + picked + details);
  else notice("The agent has paused for your approval. No visits are booked yet." + picked + details);
}
async function api(path, payload) {
  const response = await fetch("/api/" + path, payload === undefined ? {} : {
    method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload)
  });
  if (!response.ok) throw new Error("Request failed (" + response.status + ")");
  return response.json();
}
function replay(i) {
  return structuredClone(window.DISPATCH_REPLAY[cap + "-" + goal][i]);
}
async function run(task) {
  if (busy) return;
  busy = true;
  const old = {data, cap, goal};
  document.querySelectorAll("button").forEach(b => b.disabled = true);
  notice("Checking the roster and routes…");
  let error;
  try {
    await task();
  } catch (e) {
    ({data, cap, goal} = old);
    error = "Could not confirm the change. Reload to check the latest state. " + e.message;
  } finally {
    busy = false;
    document.querySelectorAll("button").forEach(b => b.disabled = false);
    if (data) render();
    if (error) notice(error, true);
  }
}
async function create() {
  data = live ? await api("shifts", {cap, goal, brief: goal === "interpret" ? $("brief").value : ""}) : replay(0);
  if (live) location.hash = data.id;
}
function begin(nextCap, nextGoal) {
  return run(async () => { cap = nextCap; goal = nextGoal; await create(); });
}
function decide(action) {
  return run(async () => {
    if (live) {
      data = await api("shifts/" + data.id + "/review", {action, revision: data.revision});
    } else if (action === "approve" && data.current !== data.revision) {
      data = replay(1);
    } else {
      const approved = action === "approve";
      data.status = approved ? "approved" : "rejected";
      data.bookings = approved ? data.plan.picks : [];
      data.trace.push({event:data.status, detail:approved ? "Replay only. No external changes." : "No bookings saved."});
    }
  });
}
$("absence").onclick = () => run(async () => {
  if (live) data = await api("shifts/" + data.id + "/absence", {});
  else data.current = 1;
});
$("approve").onclick = () => decide("approve");
$("reject").onclick = () => decide("reject");
$("restart").onclick = () => begin(48, "priority");
document.querySelectorAll("[data-cap]").forEach(b => b.onclick = () => begin(Number(b.dataset.cap), goal));
document.querySelectorAll("[data-goal]").forEach(b => b.onclick = () => begin(cap, b.dataset.goal));
$("request").onsubmit = e => {e.preventDefault(); begin(cap, "interpret");};
$("foot").textContent = live ? "Local engine · One simulation per run" : "Replay · Recorded Python plans with in-browser decisions";
run(async () => {
  if (live) {
    model = (await api("status")).model;
    $("mode").textContent = model ? "Local · Ollama" : "Local · Policy";
    $("request").hidden = !model;
    const id = location.hash.slice(1);
    if (/^[0-9a-f]{32}$/.test(id)) {
      data = await api("shifts/" + id);
      cap = data.cap;
      goal = data.goal;
      return;
    }
  }
  await create();
});

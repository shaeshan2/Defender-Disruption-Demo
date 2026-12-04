/* A read-only player for Python-generated simulation traces. No agent logic runs here. */
const $ = (id) => document.getElementById(id);
const names = {alice: "ALICE", bob: "BOB", shared_service: "SHARED SERVICE", none: "NONE"};
const policies = {immediate: "IMMEDIATE BLOCK", gather: "GATHER EVIDENCE", staged: "STAGED RESPONSE"};
let replay = null;
let turn = 0;
let timer = null;

const esc = (value) => String(value ?? "—").replace(/[&<>"']/g, c =>
  ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"})[c]);
const label = (target) => names[target] || String(target).toUpperCase().replaceAll("_", " ");

function showMessage(message, error=false) {
  $("message").textContent = message;
  $("message").classList.toggle("error", error);
}

function validate(data) {
  if (!data || data.schema_version !== 1 || data.kind !== "synthetic_researcher_replay")
    throw new Error("Unsupported replay format. Use export_replays.py or export_stage6_replays.py to create one.");
  for (const name of Object.keys(policies)) {
    if (!Array.isArray(data.runs?.[name]?.turns) || !data.runs[name].turns.length)
      throw new Error(`Replay is missing ${name} turns.`);
  }
  const lengths = Object.values(data.runs).map(run => run.turns.length);
  if (new Set(lengths).size !== 1) throw new Error("Policy replays have different lengths.");
}

function formatContainment(metrics) {
  // Preserve scientific rule: undefined when no genuine attack attempts.
  if (metrics.containment_given_attack === null || metrics.containment_given_attack === undefined)
    return "undefined (no attack attempts)";
  return metrics.containment_given_attack ? "contained (no compromise)" : "not contained (compromise recorded)";
}

function cumDelta(frames, index, key) {
  const current = Number(frames[index]?.[key] ?? 0);
  const previous = index > 0 ? Number(frames[index - 1]?.[key] ?? 0) : 0;
  return current - previous;
}

function load(data) {
  validate(data);
  pause(); replay = data; turn = 0;
  $("seek").max = data.runs.staged.turns.length - 1;
  $("mode-label").textContent = String(data.metadata.red_mode || "").replaceAll("-", " ").toUpperCase();
  const caseLabel = data.metadata.case ? `${String(data.metadata.case).toUpperCase()} · ` : "";
  $("run-label").textContent =
    `${caseLabel}${String(data.metadata.quality || "").toUpperCase()} EVIDENCE  ·  SEED ${data.metadata.evaluation_seed}`;
  $("comparison-note").textContent = data.metadata.comparison_note ||
    "Recorded outcomes from the Python simulation";
  showMessage("Researcher view · recorded synthetic simulation · illustrative episode from Python exports, not an aggregate result");
  render();
}

function renderPanel(side) {
  const name = $("policy-"+side).value;
  const run = replay.runs[name];
  const frames = run.turns;
  const frame = frames[turn];
  $("scene-"+side).innerHTML = renderCartoonScene(frame, turn+1, Number($("speed").value));

  const attemptedSoFar = frames.slice(0, turn+1).flatMap(f => f.work_events).filter(e => e.attempted).length;
  const attemptedThisTurn = frame.work_events.filter(e => e.attempted).length;
  const blueDelta = cumDelta(frames, turn, "blue_lost_work_cum");
  const redDelta = cumDelta(frames, turn, "red_lost_work_cum");
  const overlapThisTurn = frame.work_events.filter(e => e.attempted && e.outcome === "overlap").length;
  const successThisTurn = frame.work_events.filter(e => e.attempted && e.outcome === "success").length;

  const outcomes = frame.work_events.map(e => {
    if (!e.attempted) {
      return `<span class="idle">${esc(label(e.worker))}: no request</span>`;
    }
    const cause = {success:"succeeded",blue_loss:"failed · Blue-only",
                   red_loss:"failed · Red-only",overlap:"failed · overlapping Blue+Red"}[e.outcome] || e.outcome;
    const task = String(e.task_type || "unknown").toUpperCase();
    const deps = Array.isArray(e.required_resources)
      ? e.required_resources.map(label).join(" + ")
      : "—";
    const access = e.access_states
      ? Object.entries(e.access_states).map(([r,s]) => `${label(r)}=${s}`).join(", ")
      : "—";
    return `<span class="${esc(e.outcome.replace("_","-"))}"><b>${esc(label(e.worker))} · ${esc(task)}</b>: ${esc(cause)} · needs ${esc(deps)} · access [${esc(access)}]</span>`;
  }).join("");

  const followup = frame.follow_up === null || frame.follow_up === undefined ? "none delivered this turn" :
    `${frame.follow_up.toFixed(2)} for ${label(frame.follow_up_target)}`;
  const alertKind = frame.alert_kind || "new_alert";
  const alertChipClass = alertKind === "no_new_alert" ? "alert-none"
    : alertKind === "follow_up_only" ? "alert-follow" : "alert-new";
  const alertChipText = alertKind === "no_new_alert" ? "No new alert"
    : alertKind === "follow_up_only" ? "Follow-up only" : "New alert";

  const blueSaw = alertKind === "no_new_alert"
    ? "<b>No new alert</b> · quiet turn / no fabricated benign telemetry · <em>not visible as a fresh alert to Blue</em>"
    : alertKind === "follow_up_only"
      ? `<b>Follow-up only</b> for <b>${esc(label(frame.follow_up_target || frame.evidence_target))}</b> · score ${frame.follow_up === null || frame.follow_up === undefined ? "—" : frame.follow_up.toFixed(2)} · <em>not a new alert</em>`
      : `<b>New alert</b> on <b>${esc(label(frame.evidence_target))}</b> · severity ${frame.severity.toFixed(2)} · corroboration ${frame.corroboration.toFixed(2)} · risk ${frame.risk_score.toFixed(2)} · recent alerts ${frame.repeated_alerts}`;

  const continuing = Object.entries(frame.resource_status || {}).filter(([,status]) => status !== "normal");
  const carry = continuing.length
    ? continuing.map(([r,s]) => `${label(r)} ${s}`).join(" · ")
    : "none";
  const carryChip = continuing.length
    ? `<span class="chip restrict" title="Access effects still active from earlier Blue actions"><b>Restrictions</b> ${esc(carry)}</span>`
    : `<span class="chip" title="No degraded/blocked resources this turn"><b>Restrictions</b> none</span>`;

  const unnecessary = frame.intervention_unnecessary
    ? `<span class="chip warn" title="Blue restricted/blocked a resource with no genuine attack against it and no foothold already active there"><b>Unnecessary intervention</b></span>`
    : "";

  const m = run.metrics;
  $("details-"+side).innerHTML = `
    <div class="status-chips" aria-label="Current-turn status">
      <span class="chip ${alertChipClass}" title="Sensor event kind Blue can receive this turn"><b>Sensor</b> ${esc(alertChipText)}</span>
      <span class="chip blue-act" title="BlueDecision recorded for this turn"><b>Blue</b> ${esc(frame.blue_kind)} ${esc(label(frame.blue_target))}</span>
      ${carryChip}
      ${unnecessary}
    </div>
    <div class="metric-blocks">
      <div class="metric-block turn">
        <h3>This turn</h3>
        <div class="metric-line"><span class="tip" title="Attempted legitimate requests on this recorded turn only">Work attempted</span><strong>${attemptedThisTurn}</strong></div>
        <div class="metric-line"><span class="tip" title="Succeeded on this turn">Success</span><strong>${successThisTurn}</strong></div>
        <div class="metric-line"><span class="tip" title="Failed solely due to Blue restriction/block this turn">Blue-only loss</span><strong>${blueDelta}</strong></div>
        <div class="metric-line"><span class="tip" title="Failed solely due to genuine compromise this turn">Red-only loss</span><strong>${redDelta}</strong></div>
        <div class="metric-line"><span class="tip" title="Both Blue restriction and Red compromise could apply this turn">Overlap</span><strong>${overlapThisTurn}</strong></div>
        <p class="metric-note">Turn deltas use cumulative fields in the recorded trace. Overlap is counted from this turn’s work events.</p>
      </div>
      <div class="metric-block episode">
        <h3>Episode totals</h3>
        <div class="metric-line"><span class="tip" title="Cumulative Blue-only losses through the current turn / attempts so far">Blue loss so far</span><strong>${frame.blue_lost_work_cum} / ${attemptedSoFar}</strong></div>
        <div class="metric-line"><span class="tip" title="Full-episode Blue-only lost work from Python EpisodeMetrics">Blue loss (full)</span><strong>${m.blue_lost_work}</strong></div>
        <div class="metric-line"><span class="tip" title="Full-episode Red-only lost work">Red loss (full)</span><strong>${m.red_lost_work}</strong></div>
        <div class="metric-line"><span class="tip" title="Full-episode overlapping failures">Overlap (full)</span><strong>${m.overlap_work}</strong></div>
        <div class="metric-line"><span class="tip" title="Defined only when genuine attack attempts occurred">Containment</span><strong>${esc(formatContainment(m))}</strong></div>
        <p class="metric-note">Full totals are researcher metrics from the Python run. Containment stays undefined when attack_attempts = 0.</p>
      </div>
    </div>
    <div class="detail-row"><span class="label">Red did</span><span><b>${esc(frame.red_kind.toUpperCase())}</b> ${esc(label(frame.red_target))} <em>(ground truth · not Blue’s observation)</em></span></div>
    <div class="detail-row"><span class="label">Blue saw</span><span>${blueSaw}</span></div>
    <div class="detail-row"><span class="label">Blue did</span><span><b>${esc(frame.blue_kind.toUpperCase())}</b> ${esc(label(frame.blue_target))}${frame.intervention_unnecessary ? ' <em>· no attack to contain on this resource</em>' : ''}</span></div>
    <div class="detail-row"><span class="label">Follow-up</span><span>${esc(followup)}</span></div>
    <div class="detail-row"><span class="label">Restrictions</span><span>${esc(carry)}</span></div>
    <div class="detail-row"><span class="label">Work</span><span class="work-list">${outcomes}</span></div>`;
}

function render() {
  if (!replay) return;
  $("seek").value = turn;
  $("turn-indicator").textContent = `TURN ${String(turn+1).padStart(2,"0")} / ${String(replay.runs.staged.turns.length).padStart(2,"0")}`;
  const frame = replay.runs[$("policy-a").value].turns[turn];
  $("event-indicator").textContent = `${frame.red_kind.toUpperCase()} → ${frame.blue_kind.toUpperCase()}`;
  renderPanel("a"); renderPanel("b");
}

function pause() {
  if (timer) clearInterval(timer);
  timer = null;
  $("play").textContent = "▶ PLAY";
  $("play").setAttribute("aria-label","Play");
}

function play() {
  if (!replay) return;
  if (timer) return pause();
  if (turn === replay.runs.staged.turns.length-1) turn = 0;
  $("play").textContent = "Ⅱ PAUSE";
  $("play").setAttribute("aria-label","Pause");
  timer = setInterval(() => {
    if (turn >= replay.runs.staged.turns.length-1) return pause();
    turn++; render();
  }, 2100 / Number($("speed").value));
  render();
}

$("play").addEventListener("click",play);
$("restart").addEventListener("click",() => {pause();turn=0;render();});
$("previous").addEventListener("click",() => {pause();turn=Math.max(0,turn-1);render();});
$("next").addEventListener("click",() => {pause();if(replay) turn=Math.min(replay.runs.staged.turns.length-1,turn+1);render();});
$("seek").addEventListener("input",event => {pause();turn=Number(event.target.value);render();});
$("speed").addEventListener("change",() => {if(timer){pause();play();}});
$("policy-a").addEventListener("change",render);
$("policy-b").addEventListener("change",render);
$("file-picker").addEventListener("change",async event => {
  try {if(event.target.files[0]) load(JSON.parse(await event.target.files[0].text()));}
  catch(error){showMessage(error.message,true);}
});
document.addEventListener("keydown",event => {
  // Avoid stealing keys from focused controls; Space still activates focused buttons natively.
  if(["SELECT","INPUT","TEXTAREA","BUTTON"].includes(document.activeElement.tagName)) return;
  if(document.activeElement?.isContentEditable) return;
  if(event.key === "ArrowRight") { event.preventDefault(); $("next").click(); }
  if(event.key === "ArrowLeft") { event.preventDefault(); $("previous").click(); }
  if(event.key === " "){event.preventDefault();play();}
});

fetch("replay.json").then(response => {
  if(!response.ok) throw new Error("No default replay found. Export one, or choose OPEN REPLAY JSON above.");
  return response.json();
}).then(load).catch(error => showMessage(error.message,true));

/* Visual-only replay: every decision, state, and work outcome comes from Python. */
const scenePlaces = {red:[11,53],blue:[50,26],alice:[30,62],bob:[67,62],shared_service:[87,47]};

function pixelSprite(kind) {
  if (kind === "shared_service") return `<svg class="pixel-sprite server-sprite" viewBox="0 0 40 48" shape-rendering="crispEdges" aria-hidden="true">
    <rect x="5" y="2" width="30" height="43" fill="#304e58"/><rect x="8" y="5" width="24" height="37" fill="#132a34"/>
    <path d="M11 9h18v7H11zm0 11h18v7H11zm0 11h18v7H11z" fill="#51778a"/>
    <path d="M13 11h5v3h-5zm0 11h5v3h-5zm0 11h5v3h-5z" fill="#88ebcd"/>
    <path d="M24 11h3v3h-3zm0 11h3v3h-3zm0 11h3v3h-3z" fill="#f3c36e"/>
    <rect x="3" y="45" width="34" height="3" fill="#132528"/></svg>`;
  if (kind === "blue") return `<svg class="pixel-sprite" viewBox="0 0 32 40" shape-rendering="crispEdges" aria-hidden="true">
    <rect x="9" y="3" width="14" height="3" fill="#7bd9ec"/><rect x="6" y="6" width="20" height="16" fill="#bfdcdb"/>
    <rect x="9" y="10" width="14" height="6" fill="#245468"/><path d="M11 12h4v2h-4zm7 0h4v2h-4z" fill="#9ff5f1"/>
    <rect x="7" y="23" width="18" height="10" fill="#4b95a5"/><path d="M3 24h4v10H3zm22 0h4v10h-4z" fill="#bfdcdb"/>
    <path d="M10 33h5v6h-5zm8 0h5v6h-5z" fill="#294353"/></svg>`;
  const red = kind === "red", alice = kind === "alice";
  const hair = red ? "#9e4c59" : alice ? "#704d65" : "#53434a";
  const face = red ? "#26313d" : "#e4b18d";
  const shirt = red ? "#ab555f" : alice ? "#e2a164" : "#78afd0";
  const eyes = red ? "#ff9e96" : "#413840";
  return `<svg class="pixel-sprite" viewBox="0 0 32 40" shape-rendering="crispEdges" aria-hidden="true">
    <rect x="8" y="4" width="16" height="5" fill="${hair}"/><rect x="6" y="9" width="20" height="13" fill="${hair}"/>
    <rect x="9" y="11" width="14" height="11" fill="${face}"/><path d="M11 15h4v2h-4zm8 0h4v2h-4z" fill="${eyes}"/>
    <rect x="8" y="23" width="16" height="10" fill="${shirt}"/><path d="M4 24h4v10H4zm20 0h4v10h-4z" fill="${face}"/>
    <path d="M10 33h5v6h-5zm8 0h5v6h-5z" fill="#3f465e"/></svg>`;
}

function sceneActor(kind, status, frame, work) {
  const state = ["normal","degraded","blocked"].includes(status) ? status : "normal";
  const title = {red:"RED AGENT",blue:"BLUE DEFENDER",alice:"ALICE",bob:"BOB",shared_service:"SHARED SERVICE"}[kind];
  const stateText = kind === "red" ? "ACTIVE" : kind === "blue" ? "WATCHING" :
    {normal:"ONLINE",degraded:"DEGRADED",blocked:"BLOCKED"}[state];
  const targeted = kind === frame.red_target && frame.red_kind !== "wait" ? " red-target" : "";
  const defended = kind === frame.blue_target && ["restrict","block"].includes(frame.blue_kind) ? " blue-target" : "";
  const outcome = work?.outcome;
  const taskTag = work?.attempted && work?.task_type ? ` · ${String(work.task_type).toUpperCase()}` : "";
  const outcomeText = {idle:"NO REQUEST",success:"WORK OK",blue_loss:"BLUE STOPPED WORK",
    red_loss:"ATTACK STOPPED WORK",overlap:"BOTH CAUSED LOSS"}[outcome];
  return `<div class="scene-actor ${kind} ${state}${targeted}${defended}" aria-label="${title}: ${stateText}">
    ${["alice","bob"].includes(kind) ? '<div class="pixel-desk"><i></i></div>' : ""}
    <div class="character">${pixelSprite(kind)}</div>
    <div class="actor-name"><b>${title}</b><small>${stateText}</small></div>
    ${outcomeText ? `<span class="work-pop ${outcome.replace("_","-")}">${outcomeText}${esc(taskTag)}</span>` : ""}
  </div>`;
}

function scenePacket(from, to, type, delay, speed) {
  if (!scenePlaces[from] || !scenePlaces[to]) return "";
  const [x0,y0] = scenePlaces[from], [x1,y1] = scenePlaces[to];
  return `<span class="scene-packet ${type}" style="--x0:${x0}%;--y0:${y0}%;--x1:${x1}%;--y1:${y1}%;--delay:${Math.round(delay/speed)}ms;--duration:${Math.round(630/speed)}ms" aria-hidden="true"></span>`;
}

function renderCartoonScene(frame, number, speed) {
  const state = frame.resource_status;
  const work = Object.fromEntries(frame.work_events.map(e => [e.worker,e]));
  const action = frame.blue_kind === "gather" ? "REQUEST FOLLOW-UP" :
    frame.blue_kind === "monitor" ? "MONITOR" : `${frame.blue_kind.toUpperCase()} ${label(frame.blue_target)}`;
  const redAction = frame.red_kind === "wait" ? "WAIT" : `${frame.red_kind.toUpperCase()} ${label(frame.red_target)}`;
  const continuing = Object.entries(state).filter(([resource,status]) => status !== "normal" &&
    !(["restrict","block"].includes(frame.blue_kind) && frame.blue_target === resource));
  const oldAction = continuing.length ? `EARLIER ACTION STILL ACTIVE: ${continuing.map(([r,s]) => `${label(r)} ${s.toUpperCase()}`).join(" · ")}` : "";
  const alertKind = frame.alert_kind || "new_alert";
  const sensorLabel = alertKind === "no_new_alert" ? "NO NEW ALERT"
    : alertKind === "follow_up_only" ? `FOLLOW-UP ONLY ${label(frame.follow_up_target || frame.evidence_target)}`
    : `NEW ALERT ${label(frame.evidence_target)}`;
  const packets = [
    frame.red_kind !== "wait" ? scenePacket("red",frame.red_target,"red-packet",0,speed) : "",
    alertKind === "new_alert" ? scenePacket(frame.evidence_target,"blue","alert-packet",310,speed) : "",
    alertKind === "follow_up_only" ? scenePacket(frame.follow_up_target || frame.evidence_target,"blue","alert-packet",310,speed) : "",
    frame.blue_kind !== "monitor" ? scenePacket("blue",frame.blue_target,"blue-packet",720,speed) : "",
    ...frame.work_events.filter(e => e.attempted).map((e,i) => {
      // LOCAL work stays on the employee desk; SHARED still hops to the service.
      const dest = e.task_type === "local" ? e.worker : "shared_service";
      return scenePacket(e.worker, dest,
        e.outcome === "success" ? "work-packet" : "failed-packet",1060+i*110,speed);
    })
  ].join("");
  return `<div class="office-world" style="--work-delay:${Math.round(1690/speed)}ms">
    <div class="floor-tiles"></div><div class="pixel-window first"></div><div class="pixel-window second"></div>
    <div class="world-caption">OPERATIONS FLOOR <span>◈ RECORDED TURN ${String(number).padStart(2,"0")}</span></div>
    <div class="scene-zone outside">OUTSIDE</div><div class="scene-zone security">SECURITY</div><div class="scene-zone service">SHARED SYSTEM</div>
    <div class="pixel-plant first">✿</div><div class="pixel-plant second">✿</div>
    <div class="floor-cable one"></div><div class="floor-cable two"></div>
    ${sceneActor("red","normal",frame)}${sceneActor("blue","normal",frame)}
    ${sceneActor("alice",state.alice,frame,work.alice)}${sceneActor("bob",state.bob,frame,work.bob)}
    ${sceneActor("shared_service",state.shared_service,frame)}${packets}
    <div class="scene-sequence"><span class="red-step">RED <b>${esc(redAction)}</b></span><i>➜</i><span>${esc(sensorLabel)}</span><i>➜</i><span class="blue-step">BLUE <b>${esc(action)}</b></span></div>
    ${oldAction ? `<div class="scene-continuing">${esc(oldAction)}</div>` : ""}
  </div>`;
}

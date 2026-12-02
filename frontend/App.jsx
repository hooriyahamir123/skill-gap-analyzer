const {
  useEffect,
  useId,
  useMemo,
  useRef,
  useState
} = React;
async function handle(res) {
  if (res.ok) return res.json();
  let detail = `Request failed (${res.status})`;
  try {
    const body = await res.json();
    if (typeof body.detail === "string") detail = body.detail;else if (Array.isArray(body.detail)) detail = body.detail.map(d => d.msg).join("; ");
  } catch {}
  throw new Error(detail);
}
const getRoles = () => fetch("/api/roles").then(handle);
const getSkills = () => fetch("/api/skills").then(handle);
function analyze({
  file,
  resumeText,
  skills,
  role,
  jobDescription,
  hoursPerWeek
}) {
  if (file) {
    const form = new FormData();
    form.append("file", file);
    if (role) form.append("role", role);
    if (jobDescription) form.append("job_description", jobDescription);
    form.append("skills", skills.join(","));
    form.append("hours_per_week", String(hoursPerWeek));
    return fetch("/api/analyze/resume", {
      method: "POST",
      body: form
    }).then(handle);
  }
  return fetch("/api/analyze", {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify({
      resume_text: resumeText,
      skills,
      role: role || null,
      job_description: jobDescription || null,
      hours_per_week: hoursPerWeek
    })
  }).then(handle);
}
function usePersisted(key, initial) {
  const [value, setValue] = useState(() => {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : initial;
    } catch {
      return initial;
    }
  });
  useEffect(() => {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {}
  }, [key, value]);
  return [value, setValue];
}
function adjustedPct(result, done) {
  const rows = result.skills;
  const total = rows.reduce((a, r) => a + r.weight, 0) || 1;
  const got = rows.reduce((a, r) => a + r.weight * (done[r.id] ? 1 : r.credit), 0);
  return Math.round(1000 * got / total) / 10;
}
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
function mondayOf(d) {
  const m = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  m.setDate(m.getDate() - (m.getDay() + 6) % 7);
  return m;
}
function fmtDate(d) {
  return d.toLocaleDateString(undefined, {
    weekday: "short",
    day: "numeric",
    month: "short"
  });
}
function buildSchedule(steps, days, hoursPerWeek, today = new Date()) {
  const dayList = [...days].sort((a, b) => a - b);
  if (!dayList.length || !(hoursPerWeek > 0)) return [];
  const perDay = Math.max(0.5, Math.round(hoursPerWeek / dayList.length * 2) / 2);
  const queue = steps.map(s => ({
    name: s.name,
    left: s.hours
  }));
  const monday = mondayOf(today);
  const todayIdx = (today.getDay() + 6) % 7;
  const weeks = [];
  for (let w = 0; queue.length && w < 150; w++) {
    const cells = {};
    for (const d of dayList) {
      if (w === 0 && d < todayIdx) continue;
      let cap = perDay;
      while (cap > 0 && queue.length) {
        const take = Math.min(cap, queue[0].left);
        (cells[d] ||= []).push({
          name: queue[0].name,
          hours: take
        });
        queue[0].left -= take;
        cap -= take;
        if (queue[0].left <= 1e-9) queue.shift();
      }
    }
    const start = new Date(monday);
    start.setDate(monday.getDate() + 7 * w);
    weeks.push({
      start,
      cells
    });
  }
  return weeks;
}
function finishDate(weeks) {
  for (let i = weeks.length - 1; i >= 0; i--) {
    const days = Object.keys(weeks[i].cells).map(Number);
    if (days.length) {
      const d = new Date(weeks[i].start);
      d.setDate(d.getDate() + Math.max(...days));
      return d;
    }
  }
  return null;
}
function roadmapMarkdown(result, done) {
  const lines = [`# Learning roadmap: ${result.target.role || "Job description"}`, "", result.summary, ""];
  result.roadmap.steps.forEach(s => {
    lines.push(`${done[s.skill_id] ? "- [x]" : "- [ ]"} **${s.order}. ${s.name}** (${s.kind}, ~${s.hours} h, weeks ${s.start_week}-${s.end_week})`);
    lines.push(`  - Topics: ${s.topics.join(", ")}`);
  });
  lines.push("", `Total: ~${result.roadmap.total_hours} h (rough estimate)`);
  return lines.join("\n");
}
function download(filename, text) {
  const url = URL.createObjectURL(new Blob([text], {
    type: "text/markdown"
  }));
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}
function Win({
  title,
  children,
  className = "",
  right = null,
  defaultOpen = true
}) {
  const [open, setOpen] = useState(defaultOpen);
  return <section className={`win ${className}`}>
      <div className="win-bar">
        <span className="win-title">{title}</span>
        <span className="win-ctl">
          {right}
          <button type="button" className="ctl" aria-expanded={open} aria-label={open ? `Collapse ${title}` : `Expand ${title}`} onClick={() => setOpen(!open)}>
            _
          </button>
          <span className="ctl" aria-hidden="true">□</span>
          <span className="ctl" aria-hidden="true">×</span>
        </span>
      </div>
      {open && <div className="win-body">{children}</div>}
    </section>;
}
function PixelBar({
  value,
  label
}) {
  const total = 20;
  const filled = Math.round(Math.min(100, Math.max(0, value)) / 100 * total);
  return <div className="pbar" role="img" aria-label={label || `${Math.round(value)} percent`}>
      {Array.from({
      length: total
    }, (_, i) => <span key={i} className={i < filled ? "on" : ""} />)}
    </div>;
}
function Empty({
  onGo
}) {
  return <Win title="oops.txt">
      <p className="center">No analysis yet ✦</p>
      <p className="center muted">Run one first and this page will fill up.</p>
      <p className="center"><button className="btn" onClick={onGo}>go to analyze</button></p>
    </Win>;
}
const SAMPLE_SKILLS = ["HTML", "CSS", "Python", "Git"];
function SkillChips({
  skills,
  setSkills,
  options
}) {
  const [draft, setDraft] = useState("");
  const listId = useId();
  function commit(raw) {
    const items = raw.split(/[,\n]/).map(s => s.trim()).filter(Boolean);
    if (!items.length) return;
    const lower = new Set(skills.map(s => s.toLowerCase()));
    setSkills([...skills, ...items.filter((s, i) => !lower.has(s.toLowerCase()) && items.indexOf(s) === i)]);
    setDraft("");
  }
  return <div>
      <div className="chips" onClick={e => e.currentTarget.querySelector("input")?.focus()}>
        {skills.map(s => <span className="chip" key={s}>
            {s}
            <button type="button" aria-label={`Remove ${s}`} onClick={() => setSkills(skills.filter(x => x !== s))}>×</button>
          </span>)}
        <input value={draft} list={listId} placeholder={skills.length ? "add another…" : "type a skill + Enter"} aria-label="Add a skill" onChange={e => setDraft(e.target.value)} onKeyDown={e => {
        if (e.key === "Enter" || e.key === ",") {
          e.preventDefault();
          commit(draft);
        } else if (e.key === "Backspace" && !draft && skills.length) {
          setSkills(skills.slice(0, -1));
        }
      }} onBlur={() => commit(draft)} />
        <datalist id={listId}>
          {options.map(o => <option key={o.id} value={o.name} />)}
        </datalist>
      </div>
      <p className="hint">
        any spelling works: “js”, “ReactJS”, “Machine learning” ·{" "}
        <button type="button" className="link" onClick={() => commit(SAMPLE_SKILLS.join(","))}>try a sample ♡</button>
      </p>
    </div>;
}
function InputForm({
  roles,
  skillOptions,
  loading,
  onSubmit
}) {
  const [source, setSource] = useState("skills");
  const [skills, setSkills] = useState([]);
  const [file, setFile] = useState(null);
  const [resumeText, setResumeText] = useState("");
  const [target, setTarget] = useState("role");
  const [role, setRole] = useState("");
  const [jd, setJd] = useState("");
  const [hours, setHours] = useState(10);
  const [formError, setFormError] = useState("");
  const effectiveRole = role || roles[0]?.id || "";
  function submit(e) {
    e.preventDefault();
    setFormError("");
    if (source === "skills" && !skills.length) return setFormError("Add at least one skill.");
    if (source === "upload" && !file) return setFormError("Choose a PDF or .txt resume.");
    if (source === "paste" && !resumeText.trim()) return setFormError("Paste your resume text.");
    if (target === "jd" && !jd.trim()) return setFormError("Paste a job description or switch to a role.");
    onSubmit({
      file: source === "upload" ? file : null,
      resumeText: source === "paste" ? resumeText : "",
      skills: source === "skills" ? skills : [],
      role: target === "role" ? effectiveRole : "",
      jobDescription: target === "jd" ? jd : "",
      hoursPerWeek: Number(hours) || 10
    });
  }
  return <form className="form" onSubmit={submit} noValidate>
      <Win title="your_skills.exe">
        <div className="seg" role="tablist" aria-label="How to provide your skills">
          {[["skills", "type skills"], ["upload", "upload resume"], ["paste", "paste resume"]].map(([id, label]) => <button key={id} type="button" role="tab" aria-selected={source === id} className={source === id ? "on" : ""} onClick={() => setSource(id)}>{label}</button>)}
        </div>
        {source === "skills" && <SkillChips skills={skills} setSkills={setSkills} options={skillOptions} />}
        {source === "upload" && <label className="drop">
            <input type="file" accept=".pdf,.txt,.md,application/pdf,text/plain" onChange={e => setFile(e.target.files?.[0] ?? null)} />
            <span>{file ? `♡ ${file.name}` : "choose a PDF or .txt resume (max 5 MB)"}</span>
          </label>}
        {source === "paste" && <textarea rows={7} value={resumeText} onChange={e => setResumeText(e.target.value)} aria-label="Resume text" placeholder="paste your resume text here…" />}
      </Win>

      <Win title="target.exe">
        <div className="seg" role="tablist" aria-label="Choose the target">
          {[["role", "pick a role"], ["jd", "paste a job description"]].map(([id, label]) => <button key={id} type="button" role="tab" aria-selected={target === id} className={target === id ? "on" : ""} onClick={() => setTarget(id)}>{label}</button>)}
        </div>
        {target === "role" ? <div className="roles">
            {roles.map(r => <label key={r.id} className={"role" + (effectiveRole === r.id ? " on" : "")}>
                <input type="radio" name="role" value={r.id} checked={effectiveRole === r.id} onChange={() => setRole(r.id)} />
                <strong>{r.name}</strong>
                <span>{r.description}</span>
              </label>)}
          </div> : <textarea rows={7} value={jd} onChange={e => setJd(e.target.value)} aria-label="Job description" placeholder="paste the job description (the requirements part works best)…" />}
      </Win>

      <div className="row">
        <label className="hours">
          <span>study time per week</span>
          <span className="hours-input">
            <input type="number" min="1" max="80" value={hours} onChange={e => setHours(e.target.value)} />
            <span>hours</span>
          </span>
        </label>
        <button className="btn big" type="submit" disabled={loading || !roles.length}>
          {loading ? "analyzing…" : "✦ analyze my skills ✦"}
        </button>
      </div>
      {formError && <p className="form-error" role="alert">{formError}</p>}
    </form>;
}
const STATUS = {
  strong: {
    label: "strong",
    icon: "✓"
  },
  partial: {
    label: "partial",
    icon: "◐"
  },
  missing: {
    label: "missing",
    icon: "✕"
  }
};
function evidenceText(s) {
  if (s.status === "strong" && s.evidence?.type === "explicit") return `found as ${s.evidence.found_as.join(", ")}`;
  if (s.status === "strong" && s.evidence?.type === "implied") return `implied by ${s.evidence.by}`;
  if (s.status === "partial") return `related: you have ${s.matched_via.skill} (similarity ${s.matched_via.similarity})`;
  return "not found";
}
function SkillTable({
  skills
}) {
  const [filter, setFilter] = useState("all");
  const shown = skills.filter(s => filter === "all" || s.status === filter);
  const filters = <span className="seg small" role="tablist" aria-label="Filter skills">
      {["all", "missing", "partial", "strong"].map(f => <button key={f} type="button" role="tab" aria-selected={filter === f} className={filter === f ? "on" : ""} onClick={() => setFilter(f)}>{f}</button>)}
    </span>;
  return <Win title="skill_breakdown">
      <div className="toolbar">{filters}</div>
      <ul className="skill-list">
        {shown.map(s => <li key={s.id} className="skill">
            <span className={"badge " + s.status}><span aria-hidden="true">{STATUS[s.status].icon}</span> {STATUS[s.status].label}</span>
            <div>
              <div className="skill-name">{s.name} <span className="cat">{s.category}</span></div>
              <div className="muted">{evidenceText(s)}</div>
            </div>
            <div className="skill-side">
              <span className={"imp " + s.importance}>{s.importance}</span>
              <span className="muted">weight {s.weight}</span>
            </div>
          </li>)}
        {!shown.length && <li className="muted pad">nothing in this group ✦</li>}
      </ul>
    </Win>;
}
function Results({
  data,
  done
}) {
  const {
    counts
  } = data;
  const adj = adjustedPct(data, done);
  const boosted = adj > data.match_percentage;
  return <div className="stack">
      <Win title="results.png">
        <div className="summary">
          <div className="bigpct" aria-hidden="true">{Math.round(data.match_percentage)}<small>%</small></div>
          <div className="summary-text">
            <h2>{data.summary}</h2>
            <PixelBar value={data.match_percentage} label={`Match ${data.match_percentage} percent`} />
            <div className="counts">
              <span className="badge strong">✓ {counts.strong} strong</span>
              <span className="badge partial">◐ {counts.partial} partial</span>
              <span className="badge missing">✕ {counts.missing} missing</span>
              <span className="muted">of {counts.required} required</span>
            </div>
            {boosted && <p className="note">✦ with the roadmap steps you ticked off: <b>{adj}%</b></p>}
            <p className="muted small">
              weights: {data.target.weights_source} · credit: strong 1, implied 0.85, partial 0.5, missing 0
            </p>
            {data.interpreted.length > 0 && <p className="note">read as: {data.interpreted.map(i => `“${i.typed}” → ${i.as}`).join(", ")}</p>}
            {data.unrecognized.length > 0 && <p className="note">not in our skills list (ignored): {data.unrecognized.join(", ")}</p>}
          </div>
        </div>
      </Win>

      <SkillTable skills={data.skills} />

      {data.extra_skills.length > 0 && <Win title="bonus_skills.txt">
          <p className="muted">not required by this target, but still part of your profile ♡</p>
          <div className="tags">{data.extra_skills.map(s => <span key={s} className="tag">{s}</span>)}</div>
        </Win>}
    </div>;
}
function RoadmapTab({
  data,
  done,
  setDone,
  goAnalyze,
  goNotes
}) {
  if (!data) return <Empty onGo={goAnalyze} />;
  const steps = data.roadmap.steps;
  const doneSteps = steps.filter(s => done[s.skill_id]);
  const totalH = steps.reduce((a, s) => a + s.hours, 0);
  const doneH = doneSteps.reduce((a, s) => a + s.hours, 0);
  const pct = totalH ? 100 * doneH / totalH : 100;
  const toggle = id => setDone({
    ...done,
    [id]: !done[id]
  });
  return <div className="stack">
      <Win title="study_tracker">
        <div className="summary">
          <div className="bigpct" aria-hidden="true">{Math.round(pct)}<small>%</small></div>
          <div className="summary-text">
            <h2>{steps.length ? `${doneSteps.length} of ${steps.length} steps done` : "no gaps — you are all set ✦"}</h2>
            <PixelBar value={pct} label={`Roadmap ${Math.round(pct)} percent done`} />
            <p className="muted">
              {doneH} / {totalH} h learned · match with progress: <b>{adjustedPct(data, done)}%</b>
            </p>
            {steps.length > 0 && doneSteps.length === steps.length && <p className="note">★ roadmap complete — go build something cute ★</p>}
          </div>
        </div>
      </Win>

      {steps.length > 0 && <Win title="roadmap.exe" right={<button type="button" className="ctl wide" onClick={() => download("roadmap.md", roadmapMarkdown(data, done))}>save .md</button>}>
          <ol className="steps">
            {steps.map(st => <li key={st.skill_id} className={"step" + (done[st.skill_id] ? " done" : "")}>
                <label className="check">
                  <input type="checkbox" checked={!!done[st.skill_id]} onChange={() => toggle(st.skill_id)} aria-label={`Mark ${st.name} as done`} />
                  <span className="box" aria-hidden="true">{done[st.skill_id] ? "✓" : st.order}</span>
                </label>
                <div className="step-body">
                  <div className="step-title">
                    <strong>{st.name}</strong>
                    <span className={"kind " + st.kind}>{st.kind === "missing" ? "learn" : st.kind}</span>
                    <span className="muted">{st.hours} h · weeks {st.start_week}{st.end_week !== st.start_week ? `–${st.end_week}` : ""}</span>
                  </div>
                  <div className="muted">{st.reason}</div>
                  <div className="tags">{st.topics.map(t => <span key={t} className="tag">{t}</span>)}</div>
                  {st.prerequisites.length > 0 && <div className="muted small">needs: {st.prerequisites.join(", ")}</div>}
                  <button type="button" className="link" onClick={() => goNotes(st.skill_id)}>✎ notes</button>
                </div>
              </li>)}
          </ol>
          <p className="muted small">{data.roadmap.hours_note}</p>
        </Win>}
    </div>;
}
const MODES = {
  focus: {
    label: "focus",
    mins: 25
  },
  break: {
    label: "break",
    mins: 5
  }
};
function beep() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "square";
    osc.frequency.value = 660;
    gain.gain.value = 0.04;
    osc.connect(gain).connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.25);
  } catch {}
}
function Pomodoro() {
  const [mode, setMode] = useState("focus");
  const [left, setLeft] = useState(MODES.focus.mins * 60);
  const [running, setRunning] = useState(false);
  const [sessions, setSessions] = useState(0);
  const endAt = useRef(0);
  useEffect(() => {
    if (!running) return;
    const id = setInterval(() => {
      const remaining = Math.max(0, Math.round((endAt.current - Date.now()) / 1000));
      setLeft(remaining);
      if (remaining === 0) {
        beep();
        const next = mode === "focus" ? "break" : "focus";
        if (mode === "focus") setSessions(n => n + 1);
        setMode(next);
        setLeft(MODES[next].mins * 60);
        setRunning(false);
      }
    }, 250);
    return () => clearInterval(id);
  }, [running, mode]);
  function toggle() {
    if (!running) endAt.current = Date.now() + left * 1000;
    setRunning(!running);
  }
  function pick(m) {
    setMode(m);
    setLeft(MODES[m].mins * 60);
    setRunning(false);
  }
  const mm = String(Math.floor(left / 60)).padStart(2, "0");
  const ss = String(left % 60).padStart(2, "0");
  return <Win title="mood.mp3">
      <div className="sky" aria-hidden="true"><span>☁</span><span>☁</span><span>✦</span></div>
      <div className="seg small" role="tablist" aria-label="Timer mode">
        {Object.entries(MODES).map(([id, m]) => <button key={id} type="button" role="tab" aria-selected={mode === id} className={mode === id ? "on" : ""} onClick={() => pick(id)}>{m.label} {m.mins}m</button>)}
      </div>
      <div className="clock" role="timer" aria-live="off">{mm}:{ss}</div>
      <div className="center">
        <button className="btn" onClick={toggle}>{running ? "❚❚ pause" : "▶ start"}</button>{" "}
        <button className="btn ghost" onClick={() => pick(mode)}>↺ reset</button>
      </div>
      <p className="center muted">focus sessions today: {"★".repeat(sessions) || "none yet"}</p>
    </Win>;
}
function PlannerTab({
  data,
  done,
  goal,
  setGoal,
  goAnalyze
}) {
  const [days, setDays] = usePersisted("sga:days", [0, 1, 2, 3, 4]);
  const [week, setWeek] = useState(0);
  const remaining = useMemo(() => data ? data.roadmap.steps.filter(s => !done[s.skill_id]) : [], [data, done]);
  const hpw = data?.roadmap.hours_per_week ?? 10;
  const weeks = useMemo(() => buildSchedule(remaining, days, hpw), [remaining, days, hpw]);
  const finish = finishDate(weeks);
  const remainingH = remaining.reduce((a, s) => a + s.hours, 0);
  if (!data) return <div className="stack"><Empty onGo={goAnalyze} /><Pomodoro /></div>;
  const cur = weeks[Math.min(week, Math.max(0, weeks.length - 1))];
  const toggleDay = d => setDays(days.includes(d) ? days.filter(x => x !== d) : [...days, d]);
  let goalMsg = null;
  if (goal) {
    const target = new Date(goal + "T23:59:59");
    const daysLeft = Math.ceil((target - new Date()) / 86400000);
    if (Number.isNaN(daysLeft) || daysLeft <= 0) goalMsg = {
      ok: false,
      text: "that date is today or in the past — pick a later one."
    };else if (!remainingH) goalMsg = {
      ok: true,
      text: "nothing left to learn — you already made it ★"
    };else {
      const need = remainingH / Math.max(1, daysLeft / 7);
      goalMsg = need <= hpw ? {
        ok: true,
        text: `${daysLeft} days left · you need ~${need.toFixed(1)} h/week and plan ${hpw} h/week. on track ♡`
      } : {
        ok: false,
        text: `${daysLeft} days left · you need ~${need.toFixed(1)} h/week but plan ${hpw}. add time or move the date.`
      };
    }
  }
  return <div className="stack">
      <div className="two">
        <Win title="study_days">
          <p className="muted">which days can you study? hours per day = {hpw} h ÷ chosen days.</p>
          <div className="daypick" role="group" aria-label="Study days">
            {DAYS.map((d, i) => <button key={d} type="button" aria-pressed={days.includes(i)} className={days.includes(i) ? "on" : ""} onClick={() => {
            toggleDay(i);
            setWeek(0);
          }}>{d}</button>)}
          </div>
        </Win>
        <Win title="key_dates!">
          <label className="field">
            <span>my goal date</span>
            <input type="date" value={goal || ""} onChange={e => setGoal(e.target.value)} />
          </label>
          {goalMsg && <p className={goalMsg.ok ? "note" : "note warn"} role="status">{goalMsg.text}</p>}
          {finish && <p className="muted">projected finish at this pace: <b>{fmtDate(finish)}</b></p>}
        </Win>
      </div>

      <Win title="timetable" right={weeks.length > 0 && <>
            <button type="button" className="ctl" aria-label="Previous week" disabled={week <= 0} onClick={() => setWeek(week - 1)}>‹</button>
            <button type="button" className="ctl" aria-label="Next week" disabled={week >= weeks.length - 1} onClick={() => setWeek(week + 1)}>›</button>
          </>}>
        {!days.length && <p className="note warn">pick at least one study day.</p>}
        {days.length > 0 && !weeks.length && <p className="note">nothing left to schedule ★</p>}
        {cur && <>
            <p className="muted">week {Math.min(week, weeks.length - 1) + 1} of {weeks.length} · starts {fmtDate(cur.start)}</p>
            <div className="week">
              {DAYS.map((d, i) => {
            const date = new Date(cur.start);
            date.setDate(date.getDate() + i);
            const cell = cur.cells[i] || [];
            return <div key={d} className={"day" + (days.includes(i) ? "" : " off")}>
                    <div className="day-head">{d} <small>{date.getDate()}</small></div>
                    {cell.map((c, k) => <div key={k} className="slot">{c.name}<small>{c.hours} h</small></div>)}
                    {!cell.length && <div className="rest">{days.includes(i) ? "·" : "rest ☾"}</div>}
                  </div>;
          })}
            </div>
          </>}
      </Win>

      <Pomodoro />
    </div>;
}
const PAPERS = [["blank", "Blank"], ["lines", "Lines"], ["grid", "Grid"], ["dots", "Dots"]];
function Folder({
  kind
}) {
  return <svg viewBox="0 0 48 40" width="44" height="36" aria-hidden="true" className={"folder " + kind}>
      <path d="M3 8h15l4 5h23v23H3z" />
      {kind === "lines" && <path d="M9 22h30M9 27h30M9 32h30" className="mark" />}
      {kind === "grid" && <path d="M9 20h30M9 26h30M9 32h30M16 17v19M24 17v19M32 17v19" className="mark" />}
      {kind === "dots" && [14, 24, 34].flatMap(x => [22, 30].map(y => <circle key={x + "-" + y} cx={x} cy={y} r="1.6" className="dot" />))}
    </svg>;
}
function NotesTab({
  data,
  notes,
  setNotes,
  noteKey,
  setNoteKey
}) {
  const [paper, setPaper] = usePersisted("sga:paper", "lines");
  const options = [{
    id: "general",
    name: "general notes"
  }, ...(data ? data.skills.map(s => ({
    id: s.id,
    name: s.name
  })) : [])];
  const key = options.some(o => o.id === noteKey) ? noteKey : "general";
  return <div className="stack">
      <Win title="notes">
        <div className="folders" role="radiogroup" aria-label="Paper style">
          {PAPERS.map(([id, label]) => <button key={id} type="button" role="radio" aria-checked={paper === id} className={"folder-btn" + (paper === id ? " on" : "")} onClick={() => setPaper(id)}>
              <Folder kind={id} />
              <span>{label}</span>
            </button>)}
        </div>
        <label className="field">
          <span>notes for</span>
          <select value={key} onChange={e => setNoteKey(e.target.value)}>
            {options.map(o => <option key={o.id} value={o.id}>{o.name}</option>)}
          </select>
        </label>
        <textarea className={"paper " + paper} rows={14} aria-label="Notes" placeholder="resources, doubts, mini-project ideas…" value={notes[key] || ""} onChange={e => setNotes({
        ...notes,
        [key]: e.target.value
      })} />
        <p className="muted small">saved automatically in this browser ♡</p>
      </Win>
    </div>;
}
function Chart({
  points
}) {
  const W = 560,
    H = 180,
    P = 28;
  if (points.length < 2) return <p className="muted">run at least two analyses to see your line go up ✦</p>;
  const x = i => P + i * (W - 2 * P) / (points.length - 1);
  const y = v => H - P - v / 100 * (H - 2 * P);
  return <svg viewBox={`0 0 ${W} ${H}`} className="chart" role="img" aria-label={`Match percentage over ${points.length} analyses, from ${points[0].pct} to ${points.at(-1).pct} percent`}>
      {[0, 50, 100].map(v => <g key={v}>
          <line x1={P} x2={W - P} y1={y(v)} y2={y(v)} className="gridline" />
          <text x={4} y={y(v) + 4} className="axis">{v}</text>
        </g>)}
      <polyline points={points.map((p, i) => `${x(i)},${y(p.pct)}`).join(" ")} className="line" />
      {points.map((p, i) => <rect key={i} x={x(i) - 4} y={y(p.pct) - 4} width="8" height="8" className="pt" />)}
    </svg>;
}
function ProgressTab({
  history,
  setHistory
}) {
  const fmt = t => new Date(t).toLocaleString(undefined, {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit"
  });
  return <div className="stack">
      <Win title="vibe.png">
        <Chart points={history} />
      </Win>
      <Win title="history.log" right={history.length > 0 && <button type="button" className="ctl wide" onClick={() => {
      if (confirm("Clear all saved analyses?")) setHistory([]);
    }}>clear</button>}>
        {!history.length && <p className="muted">every analysis you run is saved here (only in this browser).</p>}
        <ul className="hist">
          {[...history].reverse().map(h => <li key={h.t}>
              <span className="muted">{fmt(h.t)}</span>
              <span>{h.target}</span>
              <b>{h.pct}%</b>
              <span className="muted">✓{h.counts.strong} ◐{h.counts.partial} ✕{h.counts.missing}</span>
            </li>)}
        </ul>
      </Win>
    </div>;
}
const TABS = ["analyze", "roadmap", "planner", "notes", "progress"];
const THEMES = [["strawberry", "#ff8fc0"], ["blueberry", "#8fa8ff"], ["matcha", "#7fd4b0"], ["night", "#3b2f6f"]];
function App() {
  const [tab, setTab] = useState("analyze");
  const [roles, setRoles] = useState([]);
  const [skillOptions, setSkillOptions] = useState([]);
  const [loadError, setLoadError] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const resultsRef = useRef(null);
  const [result, setResult] = usePersisted("sga:last", null);
  const [history, setHistory] = usePersisted("sga:history", []);
  const [done, setDone] = usePersisted("sga:done", {});
  const [notes, setNotes] = usePersisted("sga:notes", {});
  const [goal, setGoal] = usePersisted("sga:goal", "");
  const [theme, setTheme] = usePersisted("sga:theme", "strawberry");
  const [noteKey, setNoteKey] = useState("general");
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);
  useEffect(() => {
    Promise.all([getRoles(), getSkills()]).then(([r, s]) => {
      setRoles(r);
      setSkillOptions(s);
    }).catch(() => setLoadError("Cannot reach the analysis server. Start the backend and reload."));
  }, []);
  async function run(payload) {
    setLoading(true);
    setError("");
    try {
      const data = await analyze(payload);
      setResult(data);
      setDone({});
      setHistory(h => [...h, {
        t: Date.now(),
        target: data.target.role || "job description",
        pct: data.match_percentage,
        counts: data.counts
      }].slice(-30));
      requestAnimationFrame(() => resultsRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "start"
      }));
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }
  return <div className="page">
      <div className="decor" aria-hidden="true">
        <span className="star s1">★</span><span className="star s2">★</span><span className="star s3">★</span>
        <span className="moon">☾</span>
      </div>

      <header className="hero">
        <div className="hero-top">
          <span className="brand">✦ skill_gap.exe</span>
          <div className="themes" role="radiogroup" aria-label="Colour theme">
            {THEMES.map(([id, color]) => <button key={id} type="button" role="radio" aria-checked={theme === id} aria-label={`${id} theme`} title={id} className={theme === id ? "on" : ""} style={{
            background: color
          }} onClick={() => setTheme(id)} />)}
          </div>
        </div>
        <h1>know exactly what to learn next ♡</h1>
        <p className="lede">compare your skills with a dream role, tick off a cute roadmap, plan your weeks.</p>
      </header>

      <nav className="tabs" role="tablist" aria-label="Sections">
        {TABS.map(t => <button key={t} role="tab" aria-selected={tab === t} className={tab === t ? "on" : ""} onClick={() => setTab(t)}>{t}</button>)}
      </nav>

      <main>
        {tab === "analyze" && <div className="stack">
            {loadError && <div className="alert" role="alert">{loadError}</div>}
            <InputForm roles={roles} skillOptions={skillOptions} loading={loading} onSubmit={run} />
            {error && <div className="alert" role="alert">{error}</div>}
            <div ref={resultsRef}>{result && <Results data={result} done={done} />}</div>
          </div>}
        {tab === "roadmap" && <RoadmapTab data={result} done={done} setDone={setDone} goAnalyze={() => setTab("analyze")} goNotes={id => {
        setNoteKey(id);
        setTab("notes");
      }} />}
        {tab === "planner" && <PlannerTab data={result} done={done} goal={goal} setGoal={setGoal} goAnalyze={() => setTab("analyze")} />}
        {tab === "notes" && <NotesTab data={result} notes={notes} setNotes={setNotes} noteKey={noteKey} setNoteKey={setNoteKey} />}
        {tab === "progress" && <ProgressTab history={history} setHistory={setHistory} />}
      </main>

      <footer>AI Lab project · HITMS · hour estimates and curated role weights are heuristics, not measurements ✦</footer>
    </div>;
}
ReactDOM.createRoot(document.getElementById("root")).render(<App />);

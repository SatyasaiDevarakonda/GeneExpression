import { useEffect, useMemo, useRef, useState } from 'react'
import { Message, useChat } from '../Chat'
import { streamChat } from '../api'
import './DrugPrediction.css'

// Prediction server (separate Render service). Set VITE_PREDICTION_API in Vercel / .env.local
const API = (import.meta.env.VITE_PREDICTION_API || 'http://localhost:8001').replace(/\/$/, '')

const GENES = ['BAX', 'TP53', 'GSK3B', 'CDKN1A', 'MAPK8', 'PTEN', 'TGM3', 'CAS9', 'RB1', 'ABCG2', 'CXCL8', 'CXCL12',
  'SLC7A5', 'CDK2', 'STAT3', 'JUN', 'AURKA', 'XPC', 'CCR5', 'MSH2', 'SLC10A1', 'AXL', 'VEGFA', 'IL-6']
const ALIAS = { TGM2: 'TGM3', TPF53: 'TP53', IL6: 'IL-6', CASP9: 'CAS9', 'GSK3Β': 'GSK3B' }
// Manual-entry layout: genes grouped by function. key = name sent to the model, label = name shown.
const GENE_GROUPS = [
  ['Drug efflux', [['ABCG2']]],
  ['Uptake transporters', [['SLC7A5'], ['SLC10A1']]],
  ['Signal transduction', [['GSK3B', 'GSK3\u03b2'], ['STAT3'], ['JUN'], ['MAPK8'], ['AXL'], ['PTEN']]],
  ['Cell cycle regulators', [['CDK2'], ['CDKN1A'], ['AURKA']]],
  ['DNA repair', [['XPC'], ['MSH2']]],
  ['Apoptosis', [['CAS9', 'CASP9'], ['BAX']]],
  ['Immune-related genes', [['CCR5'], ['CXCL8'], ['CXCL12'], ['IL-6']]],
  ['Angiogenesis', [['VEGFA']]],
  ['Tumour suppressors', [['RB1'], ['TP53']]],
  ['Epithelial differentiation marker', [['TGM3']]],
]
const norm = s => { const u = String(s ?? '').trim().toUpperCase().replace(/-5$/, ''); return ALIAS[u] || u }
const ordinal = n => ['', '1st', '2nd', '3rd', '4th', '5th'][n] || `${n}th`

let xlsxLib = null
const loadXlsx = async () =>
  xlsxLib || (xlsxLib = await import(/* @vite-ignore */ 'https://cdn.sheetjs.com/xlsx-0.20.3/package/xlsx.mjs'))

async function predict(patients) {
  const r = await fetch(`${API}/api/predict`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ patients }),
  })
  const j = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(j.error || `Prediction failed (${r.status})`)
  return j
}

function rank(drugs) {
  const s = [...drugs].sort((a, b) => b.positive - a.positive)
  let r = 0, last = null
  return s.map(d => { if (d.positive !== last) { r += 1; last = d.positive } return { ...d, rank: r } })
}

/* ---------- Manual entry ---------- */
function Manual({ onRun, busy }) {
  const [pid, setPid] = useState('')
  const [vals, setVals] = useState({})
  const filled = GENES.filter(g => vals[g] !== undefined && vals[g] !== '').length
  const run = () => onRun([{ id: pid || 'Patient 1', values: Object.fromEntries(Object.entries(vals).filter(([, v]) => v !== '')) }])
  return (
    <div className="card">
      <div className="dp-field" style={{ maxWidth: 260 }}>
        <label>Patient ID</label>
        <input placeholder="e.g. HNC061" value={pid} onChange={e => setPid(e.target.value)} />
      </div>
      {GENE_GROUPS.map(([group, genes]) => (
        <fieldset className="dp-group" key={group}>
          <legend>{group}</legend>
          <div className="dp-genes">
            {genes.map(([g, label = g]) => (
              <div className="dp-field" key={g}>
                <label htmlFor={`ct-${g}`}>{label}</label>
                <input id={`ct-${g}`} type="number" step="any" placeholder="Ct" value={vals[g] ?? ''} onChange={e => setVals({ ...vals, [g]: e.target.value })} />
              </div>
            ))}
          </div>
        </fieldset>
      ))}
      <div className="dp-actions">
        <button className="btn primary" disabled={busy || !filled} onClick={run}>{busy ? 'Analysing…' : 'Analyse'}</button>
        <button className="btn" onClick={() => { setVals({}); setPid('') }}>Clear</button>
        <span className="muted small dp-count">{filled} of {GENES.length} entered</span>
      </div>
    </div>
  )
}

/* ---------- File upload ---------- */
function Upload({ onRun, busy }) {
  const [hover, setHover] = useState(false)
  const [parsed, setParsed] = useState(null)
  const [err, setErr] = useState('')
  const input = useRef()
  const known = useMemo(() => new Set(GENES.map(g => g.toUpperCase())), [])

  const read = async file => {
    setErr(''); setParsed(null)
    try {
      const XLSX = await loadXlsx()
      const wb = XLSX.read(await file.arrayBuffer(), { type: 'array' })
      const rows = XLSX.utils.sheet_to_json(wb.Sheets[wb.SheetNames[0]], { header: 1, raw: true, defval: null })
      const hi = rows.findIndex(r => r.some(c => known.has(norm(c))))
      if (hi < 0) throw new Error('No gene columns were found in this file.')
      const head = rows[hi].map(norm)
      let idc = head.findIndex(h => ['ID', 'PATIENT', 'PATIENT ID', 'SAMPLE', 'SAMPLE ID'].includes(h))
      if (idc < 0) idc = 0
      const gc = head.map((h, i) => (known.has(h) ? i : -1)).filter(i => i >= 0)
      const patients = rows.slice(hi + 1).filter(r => r.some(c => c !== null && c !== ''))
        .map((r, k) => ({ id: String(r[idc] ?? `Patient ${k + 1}`),
          values: Object.fromEntries(gc.map(i => [head[i], r[i]]).filter(([, v]) => v !== null && v !== '')) }))
      setParsed({ name: file.name, patients, found: gc.length })
    } catch (e) { setErr(e.message) }
  }

  return (
    <div className="card">
      {err && <div className="dp-alert err">{err}</div>}
      <div className={`dp-drop ${hover ? 'hover' : ''}`} onClick={() => input.current.click()}
        onDragOver={e => { e.preventDefault(); setHover(true) }} onDragLeave={() => setHover(false)}
        onDrop={e => { e.preventDefault(); setHover(false); e.dataTransfer.files[0] && read(e.dataTransfer.files[0]) }}>
        <div className="dp-icon">⇪</div>
        <b>Drop an Excel or CSV file</b>
        <div className="muted small">or click to browse</div>
        <input ref={input} type="file" accept=".xlsx,.xls,.csv" hidden onChange={e => e.target.files[0] && read(e.target.files[0])} />
      </div>
      {parsed && (
        <div className="dp-file">
          <div style={{ flex: 1 }}><b>{parsed.name}</b>
            <div className="muted small">{parsed.patients.length} patient{parsed.patients.length === 1 ? '' : 's'} · {parsed.found} of {GENES.length} genes</div></div>
          <button className="btn primary" disabled={busy || !parsed.patients.length} onClick={() => onRun(parsed.patients)}>
            {busy ? 'Analysing…' : 'Analyse'}</button>
        </div>
      )}
    </div>
  )
}

/* ---------- Results ---------- */
function DrugCard({ d, total, tied }) {
  const good = d.genes.filter(g => g.status === 'responding')
  const bad = d.genes.filter(g => g.status === 'opposing')
  const chip = (g, c) => (
    <span key={g.gene} className={`dp-chip ${c}`} title={`Fold change ${g.fold_change.toFixed(2)}`}>
      {g.gene}<i>{g.fold_change > 1 ? '▲' : '▼'}</i></span>
  )
  return (
    <div className="card dp-drug">
      <div className={`dp-badge ${d.rank === 1 ? 'first' : ''}`}>{d.rank}</div>
      <div>
        <div className="dp-dtop">
          <h3>{d.drug}</h3>
          {tied.length > 0 && <span className="dp-tag">Same response as {tied.join(', ')}</span>}
          <span className="dp-score"><b>{d.positive}</b> / {total} responding</span>
        </div>
        <div className="dp-meter">
          <div className="g" style={{ width: `${(d.positive / total) * 100}%` }} />
          <div className="b" style={{ width: `${(d.opposing / total) * 100}%` }} />
        </div>
        <div className="dp-cols">
          <div><h4 className="good">Responding · {good.length}</h4>
            <div className="dp-chips">{good.length ? good.map(g => chip(g, 'good')) : <span className="muted small">None</span>}</div></div>
          <div><h4 className="bad">Opposing · {bad.length}</h4>
            <div className="dp-chips">{bad.length ? bad.map(g => chip(g, 'bad')) : <span className="muted small">None</span>}</div></div>
        </div>
      </div>
    </div>
  )
}

function Patient({ r }) {
  const ranked = rank(r.drugs)
  const groups = ranked.reduce((a, d) => {
    const l = a[a.length - 1]
    l && l.rank === d.rank ? l.drugs.push(d.drug) : a.push({ rank: d.rank, drugs: [d.drug], n: d.positive })
    return a
  }, [])
  return (
    <div className="grid">
      <div className="dp-ranking">
        {groups.map(g => (
          <div key={g.rank} className={`dp-rk ${g.rank === 1 ? 'first' : ''}`}>
            <div className="pos">{ordinal(g.rank)}{g.drugs.length > 1 ? ' · same response' : ''}</div>
            <div className="names">{g.drugs.join(' · ')}</div>
            <div className="muted small">{g.n} of {r.total_genes} genes</div>
          </div>
        ))}
      </div>
      {ranked.map(d => (
        <DrugCard key={d.drug} d={d} total={r.total_genes}
          tied={ranked.filter(x => x.rank === d.rank && x.drug !== d.drug).map(x => x.drug)} />
      ))}
    </div>
  )
}

/* ---------- AI insights ---------- */
// Only what the explanation needs; the patient ID is never sent.
const slim = r => ({ total_genes: r.total_genes, drugs: r.drugs.map(d => ({ drug: d.drug, positive: d.positive, opposing: d.opposing,
  genes: d.genes.map(g => ({ gene: g.gene, status: g.status, fold_change: g.fold_change })) })) })
const cohortOf = res => (res.length > 1 ? res.map(r => ({ drugs: r.drugs.map(d => ({ drug: d.drug, positive: d.positive })) })) : null)

const RESULT_QUESTIONS = {
  simple: ['Why did the top drug come first?', 'What do the opposing genes mean?', 'What is a fold change?'],
  technical: ['Which genes separate rank 1 from the rest?', 'Where does this result disagree with Fig. 6?',
    'Which pathways do the opposing genes belong to?'],
}
const OTHER_MODE = { simple: 'technical', technical: 'simple' }

/** One conversation about one result: the AI insight first, then the user's questions and answers, in the same scroll.
 * Every question is sent with that result and, once ready, the insight above it. */
function Conversation({ context, mode, insight, intro, hidden }) {
  const seed = insight ? [{ role: 'user', content: 'Explain these prediction results.' }, { role: 'assistant', content: insight }] : []
  const chat = useChat(context, seed)
  const [text, setText] = useState('')
  const feed = useRef(null)
  const asked = chat.messages.length
  // After a question, follow the arriving answer only until the question reaches the top, so it is read from the start.
  // Scrolling by hand stops the following.
  const follow = useRef(false)
  useEffect(() => { if (asked) follow.current = true }, [asked])
  useEffect(() => {
    const el = feed.current, q = el && [...el.querySelectorAll(':scope > .msg.user')].pop()
    if (!q || !follow.current) return
    const target = q.offsetTop - 12
    el.scrollTop = target
    if (el.scrollTop >= target - 2) follow.current = false
  }, [chat.messages])
  const stopFollowing = () => { follow.current = false }
  useEffect(() => { feed.current?.scrollTo({ top: 0 }) }, [mode])   // a new style rewrites the insight: show its start
  const ask = q => chat.send(q, null, mode)
  const submit = e => { e.preventDefault(); if (!chat.loading && text.trim()) { ask(text); setText('') } }
  const last = asked - 1
  return (
    <div className="dp-thread" hidden={hidden}>
      <div className="dp-feed" ref={feed} onWheel={stopFollowing} onTouchStart={stopFollowing}>
        {intro}
        {asked === 0 && (
          <div className="dp-starters">
            <span className="muted small">Ask a follow-up:</span>
            {RESULT_QUESTIONS[mode].map(q => <button type="button" key={q} onClick={() => ask(q)}>{q}</button>)}
          </div>
        )}
        {asked > 0 && (
          <div className="dp-divider"><span>Your questions</span>
            <button type="button" className="btn small" onClick={chat.clear}>Clear questions</button></div>
        )}
        {chat.messages.map((m, i) => (
          <Message key={i} m={m} busy={chat.loading && i === last}
            onFollowup={i === last ? ask : null}
            onReask={i === last ? x => chat.send(x.question, null, OTHER_MODE[x.mode]) : null} />
        ))}
      </div>
      <form className="dp-ask" onSubmit={submit}>
        <input value={text} onChange={e => setText(e.target.value)} maxLength={2000}
          placeholder="Ask anything about this result, a gene or a term…" aria-label="Question about this result" />
        <button className="btn primary" disabled={chat.loading || !text.trim()}>{chat.loading ? 'Answering…' : 'Ask'}</button>
      </form>
    </div>
  )
}

const insightCache = new Map()   // finished insights, so revisiting a patient or style costs no model call

function Assistant({ r, patient, patientKey, cohort, warnings }) {
  const [mode, setMode] = useState('simple')
  const [msg, setMsg] = useState(null)
  const [busy, setBusy] = useState(false)
  const abort = useRef(null)
  const body = useMemo(() => ({ result: slim(r), cohort, warnings }), [r, cohort, warnings])
  const key = useMemo(() => JSON.stringify([mode, body]), [mode, body])
  const resultKey = useMemo(() => JSON.stringify(body), [body])
  const context = useMemo(() => ({ tab: 'predict', ...body }), [body])
  const [full, setFull] = useState(false)   // full-screen reading
  useEffect(() => {
    if (!full) return
    const onKey = e => e.key === 'Escape' && setFull(false)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [full])
  // one chat thread per patient and result, all kept: looking at another patient and back does not lose the
  // conversation. patientKey stays in the browser; it only keeps two patients with identical values apart.
  const threadKey = `${patientKey}|${resultKey}`
  const threads = useRef(new Map())
  threads.current.set(threadKey, context)

  const run = async () => {
    abort.current?.abort()
    const ctl = (abort.current = new AbortController())
    let next = { role: 'assistant', content: '', sources: [], mode }
    const patch = fn => { next = fn(next); if (!ctl.signal.aborted) setMsg(next) }
    setBusy(true)
    setMsg(next)
    try {
      await streamChat({ ...body, mode }, ev => {
        if (ev.type === 'sources') patch(x => ({ ...x, sources: [...x.sources, ...ev.sources] }))
        else if (ev.type === 'token') patch(x => ({ ...x, content: x.content + ev.text }))
        else if (ev.type === 'error') patch(x => ({ ...x, error: ev.message }))
      }, ctl.signal, '/api/predict/insights')
      // only keep real AI answers: failures and the no-key fallback should be retried next time
      if (!next.error && next.content && !next.content.startsWith('AI insights need')) insightCache.set(key, next)
    } catch (e) {
      if (e.name !== 'AbortError') patch(x => ({ ...x, error: e.message }))
    }
    if (!ctl.signal.aborted) setBusy(false)
  }

  // Generates on its own. The short delay avoids a model call for every patient tab clicked through.
  useEffect(() => {
    const saved = insightCache.get(key)
    setMsg(saved || { role: 'assistant', content: '', sources: [], mode })
    setBusy(!saved)
    const timer = saved ? null : setTimeout(run, 600)
    return () => { clearTimeout(timer); abort.current?.abort() }
  }, [key])

  const intro = (
    <section className="dp-insight" aria-label="AI insight">
      <div className="dp-insight-title">
        <h3>Insight</h3>
        <button type="button" className="btn small" onClick={run} disabled={busy}>{busy ? 'Explaining…' : '↻ Regenerate'}</button>
      </div>
      {msg && <Message m={msg} busy={busy} />}
    </section>
  )

  return (
    <div className={`card dp-panel ${full ? 'full' : ''}`}>
      <div className="dp-panel-head">
        <span className="dp-spark" aria-hidden="true">✦</span>
        <div className="dp-panel-name"><b>AI assistant</b><span className="muted small">{patient}</span></div>
        <span className="seg" role="group" aria-label="Answer style">
          <button aria-pressed={mode === 'simple'} onClick={() => setMode('simple')}>Simple</button>
          <button aria-pressed={mode === 'technical'} onClick={() => setMode('technical')}>Technical</button>
        </span>
        <button type="button" className="btn small" onClick={() => setFull(f => !f)} aria-pressed={full}>
          {full ? '✕ Close' : '⛶ Full screen'}</button>
      </div>
      {[...threads.current].map(([k, ctx]) => (
        <Conversation key={k} context={ctx} mode={mode} hidden={k !== threadKey} intro={k === threadKey ? intro : null}
          insight={k === threadKey && !busy && !msg?.error ? msg?.content : ''} />
      ))}
      <div className="muted dp-note">AI-written; check the citations. The patient ID is not sent. Research use only; not medical advice.</div>
    </div>
  )
}

function exportCsv(results) {
  const rows = [['patient', 'rank', 'drug', 'responding', 'responding_genes', 'opposing_genes']]
  results.forEach(r => rank(r.drugs).forEach(d => rows.push([r.id, d.rank, d.drug, d.positive,
    `"${d.genes.filter(g => g.status === 'responding').map(g => g.gene).join('; ')}"`,
    `"${d.genes.filter(g => g.status === 'opposing').map(g => g.gene).join('; ')}"`])))
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([rows.map(x => x.join(',')).join('\n')], { type: 'text/csv' }))
  a.download = 'drug_ranking.csv'; a.click()
}

function Results({ data, setPageContext }) {
  const [i, setI] = useState(0)
  useEffect(() => setI(0), [data])
  const res = data.results
  const cohort = useMemo(() => cohortOf(res), [res])
  const current = res[Math.min(i, res.length - 1)]
  useEffect(() => {   // lets the docked chat answer "why is drug X first?" about what is on screen
    if (!setPageContext) return
    setPageContext(current ? { tab: 'predict', result: slim(current), cohort, warnings: data.warnings } : null)
  }, [current, cohort, data.warnings, setPageContext])
  const top = useRef(null)
  useEffect(() => { top.current?.scrollIntoView?.({ behavior: 'smooth', block: 'start' }) }, [data])   // show the new result
  if (!res.length) return data.warnings.length ? <div className="dp-alert warn">{data.warnings.join(' · ')}</div> : null
  return (
    <div className="dp-results" ref={top}>
      <div className="dp-res-head">
        <h2>Drug ranking{res.length === 1 ? ` · ${res[0].id}` : ''}</h2>
        {res.length > 1 && (
          <div className="dp-patients">
            {res.map((r, k) => <button key={r.id + k} className={k === i ? 'on' : ''} onClick={() => setI(k)}>{r.id}</button>)}
          </div>
        )}
        <button className="btn dp-jump" onClick={() => top.current?.querySelector('.dp-side')?.scrollIntoView({ behavior: 'smooth' })}>
          AI assistant ↓</button>
        <button className="btn" onClick={() => exportCsv(res)}>Export CSV</button>
      </div>
      {data.warnings.length > 0 && <div className="dp-alert warn">{data.warnings.map(w => <div key={w}>{w}</div>)}</div>}
      <div className="dp-split">
        <section className="dp-main" aria-label="Ranking"><Patient r={current} /></section>
        <aside className="dp-side" aria-label="AI assistant">
          <Assistant r={current} patient={current.id} patientKey={`${i}:${current.id}`} cohort={cohort} warnings={data.warnings} />
        </aside>
      </div>
    </div>
  )
}

/* ---------- Tab ---------- */
export default function DrugPrediction({ setPageContext }) {
  const [mode, setMode] = useState('manual')
  const [busy, setBusy] = useState(false)
  const [slow, setSlow] = useState(false)
  const [err, setErr] = useState('')
  const [data, setData] = useState(null)

  useEffect(() => { fetch(`${API}/health`).catch(() => {}) }, [])   // wakes the server early

  const run = async patients => {
    setBusy(true); setErr(''); setSlow(false)
    const t = setTimeout(() => setSlow(true), 4000)
    try { setData(await predict(patients)) } catch (e) { setErr(e.message === 'Failed to fetch' ? 'Could not reach the prediction server.' : e.message) }
    clearTimeout(t); setBusy(false); setSlow(false)
  }

  return (
    <div>
      <div className="dp-entry">
        <div className="dp-seg">
          <button className={mode === 'manual' ? 'on' : ''} onClick={() => setMode('manual')}>Manual entry</button>
          <button className={mode === 'upload' ? 'on' : ''} onClick={() => setMode('upload')}>Upload file</button>
        </div>
        {err && <div className="dp-alert err">{err}</div>}
        {busy && slow && <div className="dp-alert warn">Starting the prediction server — this can take up to a minute the first time.</div>}
        <div style={{ display: mode === 'manual' ? 'block' : 'none' }}><Manual onRun={run} busy={busy} /></div>
        <div style={{ display: mode === 'upload' ? 'block' : 'none' }}><Upload onRun={run} busy={busy} /></div>
      </div>
      {data && <Results data={data} setPageContext={setPageContext} />}
    </div>
  )
}

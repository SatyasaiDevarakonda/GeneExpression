import { useCallback, useEffect, useRef, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { streamChat } from './api'
import { plainSignificance } from './format'

const MARKER = '<<FOLLOWUPS>>'
const OTHER = { simple: 'technical', technical: 'simple' }
const MODE_LABEL = { simple: 'Simple', technical: 'Technical' }

/** Splits the answer from the model's trailing follow-up line, hiding a half-streamed marker too. */
function splitFollowups(text) {
  const i = text.indexOf(MARKER)
  if (i >= 0) {
    const qs = text.slice(i + MARKER.length).split('|').map(s => s.trim()).filter(Boolean).slice(0, 3)
    return { body: text.slice(0, i).trimEnd(), followups: qs }
  }
  const j = text.lastIndexOf('<<')
  if (j >= 0 && MARKER.startsWith(text.slice(j).trim())) return { body: text.slice(0, j).trimEnd(), followups: [] }
  return { body: text, followups: [] }
}

// seed: earlier turns the model should know about but that are not shown in this thread (e.g. the AI insight)
export function useChat(pageContext, seed) {
  const [messages, setMessages] = useState([])
  const [loading, setLoading] = useState(false)
  const [mode, setMode] = useState('technical')
  const abort = useRef(null)
  const ctx = useRef(pageContext)
  ctx.current = pageContext
  const seedRef = useRef(seed)
  seedRef.current = seed
  useEffect(() => () => abort.current?.abort(), [])

  const send = useCallback(async (text, focusGene, modeOverride) => {
    text = text.trim()
    if (!text || loading) return
    const useMode = modeOverride || mode
    // the server accepts at most 20 turns and uses the last 6
    const history = [...(seedRef.current || []), ...messages.map(m => ({ role: m.role, content: m.content }))].slice(-6)
    setMessages(m => [...m, { role: 'user', content: text },
      { role: 'assistant', content: '', sources: [], mode: useMode, question: text, focusGene }])
    setLoading(true)
    const patch = fn => setMessages(ms => ms.map((m, i) => (i === ms.length - 1 ? fn(m) : m)))
    abort.current = new AbortController()
    try {
      await streamChat({ message: text, history, mode: useMode, focus_gene: focusGene || null, page_context: ctx.current || null }, ev => {
        if (ev.type === 'sources') patch(m => ({ ...m, sources: [...m.sources, ...ev.sources.filter(s => !m.sources.some(x => x.label === s.label))] }))
        else if (ev.type === 'token') patch(m => ({ ...m, content: m.content + ev.text }))
        else if (ev.type === 'error') patch(m => ({ ...m, error: ev.message }))
      }, abort.current.signal)
    } catch (e) {
      if (e.name !== 'AbortError') patch(m => ({ ...m, error: e.message }))
    } finally {
      setLoading(false)
    }
  }, [messages, loading, mode])

  const clear = () => { abort.current?.abort(); setMessages([]); setLoading(false) }
  return { messages, loading, mode, setMode, send, clear }
}

const escapeRe = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

/** Assistant message: Markdown with clickable [citation] chips, source excerpt, follow-ups and a mode switch. */
export function Message({ m, onFollowup, onReask, busy }) {
  const [open, setOpen] = useState(null)
  if (m.role === 'user') return <div className="msg user">{m.content}</div>
  const byLabel = Object.fromEntries((m.sources || []).map(s => [s.label, s]))
  const { body, followups } = splitFollowups(m.content)
  // turn known [labels] into links the renderer below shows as citation buttons
  const labels = Object.keys(byLabel).sort((a, b) => b.length - a.length)
  const safe = plainSignificance(body)   // the paper's asterisks are shown as p-values
  // models sometimes put several labels in one bracket, "[A, B]": split those so each stays clickable
  const single = safe.replace(/\[\[([^\[\]]+)\]([^\[\]]*)\]/g, '[$1]$2')  // "[[Label] (Tier A)]"
  const split = single.replace(/\[([^\[\]]+)\](?!\()/g, (whole, inner) => {
    if (byLabel[inner]) return whole
    const parts = inner.split(/[,;]\s+/)
    return parts.length > 1 && parts.every(x => byLabel[x]) ? parts.map(x => `[${x}]`).join(' ') : whole
  })
  const md = labels.length
    ? split.replace(new RegExp(`\\[(${labels.map(escapeRe).join('|')})\\](?!\\()`, 'g'),
      (_, l) => `[${l}](#cite-${encodeURIComponent(l)})`)
    : split
  const openSrc = open && byLabel[open]
  const components = {
    a: ({ href = '', children }) => {
      if (href.startsWith('#cite-')) {
        const label = decodeURIComponent(href.slice(6))
        return <button type="button" className={`cite ${byLabel[label]?.tier === 'W' ? 'web' : ''}`}
          onClick={() => setOpen(open === label ? null : label)}>{label}</button>
      }
      return <a href={href} target="_blank" rel="noreferrer">{children}</a>
    },
    table: ({ children }) => <div className="md-table"><table>{children}</table></div>,
  }
  return (
    <div className="msg bot">
      {m.mode && <span className={`mode-badge ${m.mode}`}>{MODE_LABEL[m.mode]}</span>}
      <div className="md"><ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>{md}</ReactMarkdown></div>
      {!m.content && !m.error && <span className="muted">Thinking…</span>}
      {m.error && <div className="chip warn" style={{ whiteSpace: 'normal' }}>{m.error}</div>}
      {openSrc && (
        <div className="excerpt">
          <span className={`tier ${openSrc.tier}`}>Tier {openSrc.tier}</span> <b>{openSrc.label}</b>
          {openSrc.tier === 'W' && <div className="muted small">General web background, not this study&apos;s data.</div>}
          {openSrc.source === 'Paper summary' && (
            <div className="muted small">Summary written for this app from the paper. Check important details against the PDF.</div>
          )}
          <div className="excerpt-text">{plainSignificance(openSrc.excerpt)}</div>
          {openSrc.url && <a href={openSrc.url} target="_blank" rel="noreferrer">Open source ↗</a>}
        </div>
      )}
      {(followups.length > 0 || (onReask && m.content)) && !busy && (
        <div className="msg-actions">
          {onFollowup && followups.map(q => <button key={q} className="followup" onClick={() => onFollowup(q)}>{q}</button>)}
          {onReask && m.question && m.mode && (
            <button className="reask" onClick={() => onReask(m)}>↻ Show in {MODE_LABEL[OTHER[m.mode]]}</button>
          )}
        </div>
      )}
    </div>
  )
}

const SUGGESTIONS = {
  simple: [
    'What is this project about?',
    'What does "downregulated" mean?',
    'Which genes become more active after chemo?',
    'I don\'t know what apoptosis is',
    'Which drug worked better on the cancer cells?',
    'How did the researchers test the genes?',
  ],
  technical: [
    'Which genes are upregulated after chemotherapy?',
    'Which genes disagree between the sheet and the paper?',
    'Compare docetaxel and methotrexate in KB cells',
    'Which PI3K/AKT genes go down, with Fig. 6 values?',
    'What methodology did the in-vitro paper use?',
    'What does ERCC1 do in OSCC?',
  ],
}

export default function Chat({ chat, focusGene, onClose, page, health, onPredictTab, visible = true }) {
  const [text, setText] = useState('')
  const log = useRef(null)
  useEffect(() => { log.current?.scrollTo({ top: log.current.scrollHeight }) }, [chat.messages, visible])
  const submit = e => { e.preventDefault(); chat.send(text, focusGene); setText('') }
  const last = chat.messages.length - 1
  const suggestions = onPredictTab
    ? ['Why did the top drug come first?', 'Which genes work against the top drug?', ...SUGGESTIONS[chat.mode].slice(0, 2)]
    : SUGGESTIONS[chat.mode]
  return (
    <aside className={`chat ${page ? 'page' : ''}`} aria-label="Chatbot">
      <div className="chat-head">
        <b>Ask the data</b>
        <span className="muted small">{health?.llm ? `Gemini + RAG${health?.vector_index?.backend === 'faiss' ? ' (FAISS)' : ''} + web concepts` : 'retrieval-only (no API key)'}</span>
        <span style={{ marginLeft: 'auto' }} className="seg" role="group" aria-label="Answer style">
          <button aria-pressed={chat.mode === 'technical'} onClick={() => chat.setMode('technical')}
            title="Precise values, evidence tables, tiers and caveats">Technical</button>
          <button aria-pressed={chat.mode === 'simple'} onClick={() => chat.setMode('simple')}
            title="Plain language, no numbers, jargon explained">Simple</button>
        </span>
        <button className="btn small" onClick={chat.clear}>Clear</button>
        {onClose && <button className="btn small" onClick={onClose} aria-label="Close chat">✕</button>}
      </div>
      <div className="chat-log" ref={log}>
        {chat.messages.length === 0 && (
          <div className="muted small">
            {chat.mode === 'simple'
              ? 'Simple mode explains the study in everyday words. Ask about anything, even a term you have never heard.'
              : 'Technical mode gives exact values, evidence tiers and caveats.'}
            {' '}Study facts come only from your gene sheet and the two papers, with clickable citations; general concepts
            can be looked up on the web (marked “Web”). Research use only; not medical advice.
          </div>
        )}
        {chat.messages.map((m, i) => (
          <Message key={i} m={m} busy={chat.loading && i === last}
            onFollowup={i === last ? q => chat.send(q, focusGene) : null}
            onReask={i === last ? msg => chat.send(msg.question, msg.focusGene, OTHER[msg.mode]) : null} />
        ))}
      </div>
      {chat.messages.length === 0 && (
        <div className="suggest">{suggestions.map(s => <button key={s} onClick={() => chat.send(s, focusGene)}>{s}</button>)}</div>
      )}
      <form className="chat-form" onSubmit={submit}>
        <input value={text} onChange={e => setText(e.target.value)} maxLength={2000}
          placeholder={focusGene ? `Ask about ${focusGene}…` : 'Ask about a gene, pathway, drug or any term…'} aria-label="Your question" />
        <button className="btn primary" disabled={chat.loading || !text.trim()}>Send</button>
      </form>
    </aside>
  )
}

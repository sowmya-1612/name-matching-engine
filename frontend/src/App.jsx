import { useState, useCallback } from 'react'
import './App.css'

const API_BASE = import.meta.env.VITE_API_BASE || 'http://127.0.0.1:8000'

const VERDICT_STYLE = {
  'STRONG MATCH': { label: 'MATCH CONFIRMED', cls: 'verdict-strong' },
  'POSSIBLE MATCH': { label: 'POSSIBLE MATCH', cls: 'verdict-possible' },
  'WEAK MATCH': { label: 'WEAK LEAD', cls: 'verdict-weak' },
  'NO MATCH': { label: 'NO MATCH', cls: 'verdict-none' },
}

function Bar({ label, value }) {
  const pct = Math.round((value || 0) * 100)
  return (
    <div className="bar-row">
      <span className="bar-label">{label}</span>
      <div className="bar-track">
        <div className="bar-fill" style={{ width: `${pct}%` }} />
      </div>
      <span className="bar-pct">{pct}%</span>
    </div>
  )
}

function ResultCard({ r, index }) {
  const v = VERDICT_STYLE[r.verdict] || VERDICT_STYLE['NO MATCH']
  return (
    <article className={`case-card ${v.cls}`}>
      <div className={`stamp ${v.cls}`}>{v.label}</div>
      <div className="case-card-head">
        <span className="case-index">#{String(index + 1).padStart(2, '0')}</span>
        <h3>{r.candidate_name}</h3>
        {r.candidate_id && <span className="case-id">{r.candidate_id}</span>}
      </div>

      <div className="codes-row">
        <span className="code-tag">SOUNDEX&nbsp;{r.soundex || '—'}</span>
        <span className="code-tag">METAPHONE&nbsp;{r.metaphone || '—'}</span>
        <span className="prob-tag">{Math.round(r.match_probability * 100)}% MATCH PROBABILITY</span>
      </div>

      <div className="bars">
        <Bar label="Fuzzy ratio" value={r.fuzzy_ratio} />
        <Bar label="Jaro–Winkler" value={r.jaro_winkler} />
        <Bar label="Token sort" value={r.token_sort} />
        <Bar label="Phonetic agreement" value={r.phonetic_score} />
      </div>
    </article>
  )
}

export default function App() {
  const [form, setForm] = useState({ name: '', dob: '', gender: '', address: '', id_number: '' })
  const [topN, setTopN] = useState(10)
  const [results, setResults] = useState(null)
  const [queryEcho, setQueryEcho] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [status, setStatus] = useState(null)
  const [uploadMsg, setUploadMsg] = useState('')

  const checkHealth = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/health`)
      const data = await res.json()
      setStatus(data)
    } catch {
      setStatus({ status: 'unreachable' })
    }
  }, [])

  useState(() => { checkHealth() })

  const update = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }))

  const runTrace = async (e) => {
    e.preventDefault()
    if (!form.name.trim()) {
      setError('Subject name is required to open a trace.')
      return
    }
    setError('')
    setLoading(true)
    setResults(null)
    try {
      const payload = { ...form, top_n: Number(topN) }
      Object.keys(payload).forEach((k) => { if (payload[k] === '') delete payload[k] })
      const res = await fetch(`${API_BASE}/search`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })
      if (!res.ok) throw new Error((await res.json()).detail || 'Search failed')
      const data = await res.json()
      setResults(data.results)
      setQueryEcho(form.name)
    } catch (err) {
      setError(err.message || 'Could not reach the matching engine. Is the backend running?')
    } finally {
      setLoading(false)
    }
  }

  const onUpload = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    const body = new FormData()
    body.append('file', file)
    setUploadMsg('Filing dataset…')
    try {
      const res = await fetch(`${API_BASE}/upload-dataset`, { method: 'POST', body })
      if (!res.ok) throw new Error((await res.json()).detail || 'Upload failed')
      const data = await res.json()
      setUploadMsg(`Loaded ${data.records_loaded} records into the registry.`)
      checkHealth()
    } catch (err) {
      setUploadMsg(err.message)
    }
  }

  const resetDataset = async () => {
    setUploadMsg('Restoring default registry…')
    await fetch(`${API_BASE}/reset-dataset`, { method: 'POST' })
    setUploadMsg('Default synthetic registry restored.')
    checkHealth()
  }

  return (
    <div className="folder">
      <header className="tab-strip">
        <div className="tab-strip-left">
          <span className="case-no">CASE FILE NO. 2026-NM-01</span>
          <h1>Name-Match Engine</h1>
          <p className="subtitle">
            Fuzzy logic &middot; Soundex / Metaphone &middot; probabilistic record linkage
            — for matching names across spelling &amp; transliteration variants.
          </p>
        </div>
        <div className="tab-strip-right">
          <div className={`status-pill ${status?.status === 'ok' ? 'ok' : 'down'}`}>
            <span className="dot" />
            {status?.status === 'ok'
              ? `REGISTRY ONLINE · ${status.records_loaded} RECORDS`
              : 'BACKEND UNREACHABLE'}
          </div>
          <label className="upload-btn">
            UPLOAD CSV
            <input type="file" accept=".csv" onChange={onUpload} hidden />
          </label>
          <button className="link-btn" onClick={resetDataset}>reset to demo data</button>
          {uploadMsg && <span className="upload-msg">{uploadMsg}</span>}
        </div>
      </header>

      <main className="intake-grid">
        <form className="intake-form" onSubmit={runTrace}>
          <h2>Subject intake</h2>
          <label>
            Full name <span className="req">*</span>
            <input value={form.name} onChange={update('name')} placeholder="e.g. Mohammed Khan" />
          </label>
          <div className="field-pair">
            <label>
              Date of birth
              <input type="date" value={form.dob} onChange={update('dob')} />
            </label>
            <label>
              Gender
              <select value={form.gender} onChange={update('gender')}>
                <option value="">—</option>
                <option value="M">M</option>
                <option value="F">F</option>
              </select>
            </label>
          </div>
          <label>
            Address
            <input value={form.address} onChange={update('address')} placeholder="optional, improves precision" />
          </label>
          <label>
            ID number
            <input value={form.id_number} onChange={update('id_number')} placeholder="optional" />
          </label>
          <label>
            Candidates to return: <strong>{topN}</strong>
            <input type="range" min="3" max="30" value={topN} onChange={(e) => setTopN(e.target.value)} />
          </label>

          {error && <p className="error-msg">{error}</p>}

          <button type="submit" className="trace-btn" disabled={loading}>
            {loading ? 'TRACING…' : 'RUN TRACE'}
          </button>
        </form>

        <section className="results-panel">
          {!results && !loading && (
            <div className="empty-state">
              <p>No trace run yet.</p>
              <p className="muted">Open a subject intake on the left and run a trace — matching candidates from the registry will be filed here, ranked by match probability.</p>
            </div>
          )}
          {loading && <div className="empty-state"><p>Cross-referencing registry…</p></div>}
          {results && (
            <>
              <h2>Trace results for &ldquo;{queryEcho}&rdquo; <span className="muted">({results.length} filed)</span></h2>
              <div className="card-stack">
                {results.map((r, i) => <ResultCard key={r.candidate_id || i} r={r} index={i} />)}
              </div>
            </>
          )}
        </section>
      </main>

      <footer>
        <span>Synthetic demo data only — no real personal records are used.</span>
      </footer>
    </div>
  )
}

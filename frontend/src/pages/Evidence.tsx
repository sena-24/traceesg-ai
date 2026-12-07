import { useMemo, useState } from 'react'
import { Check, X } from 'lucide-react'
import { api, fmt, useApi } from '../lib/api'
import { Badge, Card, Conf, Empty, ErrorBox, PageHeader, Spinner, Table } from '../components/ui'

function Graph({ t, pick }: { t: any; pick: (k: string) => void }) {
  const nodes = [
    { k: 'doc', label: t.document.filename, sub: `${t.document.kind}${t.document.source_type === 'secondary' ? ' · secondary' : ''}`, x: 90, y: 60, c: '#175a44' },
    { k: 'loc', label: t.metric.location, sub: 'source location', x: 90, y: 190, c: '#2f8a68' },
    { k: 'q', label: `${t.questions.length} question(s)`, sub: 'answers using it', x: 470, y: 60, c: '#0ea5e9' },
    { k: 'c', label: `${t.conflicts.length} conflict(s)`, sub: 'involving it', x: 470, y: 125, c: t.conflicts.some((c: any) => c.status === 'open') ? '#dc2626' : '#aab3ad' },
    { k: 'a', label: `${t.approvals.length} decision(s)`, sub: 'approval history', x: 470, y: 190, c: '#f59e0b' },
  ]
  return (
    <svg viewBox="0 0 560 250" className="w-full" role="img" aria-label="Evidence trust graph">
      {nodes.map((n) => <line key={n.k} x1="280" y1="125" x2={n.x + (n.x < 280 ? 90 : 0)} y2={n.y + 22} stroke="#d8dedb" strokeWidth="1.5" />)}
      <g><rect x="190" y="95" width="180" height="60" rx="12" fill="#0d3a2c" /><text x="280" y="120" textAnchor="middle" fill="#fff" fontSize="13" fontWeight="600">{t.metric.label.slice(0, 26)}</text><text x="280" y="140" textAnchor="middle" fill="#8bc2a8" fontSize="12">{fmt(t.metric.value)} {t.metric.unit} · {t.metric.year || 'n/a'}</text></g>
      {nodes.map((n) => <g key={n.k} className="cursor-pointer" onClick={() => pick(n.k)}><rect x={n.x - (n.x < 280 ? 80 : 0)} y={n.y} width="170" height="44" rx="10" fill="#fff" stroke={n.c} strokeWidth="1.5" /><text x={n.x - (n.x < 280 ? 80 : 0) + 85} y={n.y + 19} textAnchor="middle" fontSize="11" fontWeight="600" fill="#161b18">{n.label.length > 24 ? n.label.slice(0, 23) + '…' : n.label}</text><text x={n.x - (n.x < 280 ? 80 : 0) + 85} y={n.y + 34} textAnchor="middle" fontSize="10" fill="#7f8a83">{n.sub}</text></g>)}
    </svg>
  )
}

export default function Evidence() {
  const { data: ms, loading, error, reload } = useApi<any[]>('/metrics')
  const [q, setQ] = useState('')
  const [t, setT] = useState<any>(null)
  const [focus, setFocus] = useState('doc')
  const [err, setErr] = useState('')
  const rows = useMemo(() => (ms || []).filter((m) => `${m.label} ${m.document} ${m.facility || ''} ${m.year || ''}`.toLowerCase().includes(q.toLowerCase())), [ms, q])
  async function trace(id: number) { try { setT(await api(`/metrics/${id}/trace`)); setFocus('doc') } catch (e: any) { setErr(e.message) } }
  async function decide(action: string) {
    const note = prompt(`Note for this ${action} decision:`, ''); if (note === null) return
    try { await api(`/metrics/${t.metric.id}/decision`, { body: { action, note } }); await trace(t.metric.id); reload() } catch (e: any) { setErr(e.message) }
  }
  return (
    <>
      <PageHeader title="Evidence Explorer" sub="Click any metric to trace it back to its document, location, questions, conflicts and approvals." />
      <ErrorBox msg={err || error} />
      <div className="grid gap-6 xl:grid-cols-5">
        <Card className="xl:col-span-3">
          <div className="border-b border-ink-100 p-3"><input className="input" placeholder="Filter by metric, document, facility or year…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
          {loading ? <Spinner /> : !rows.length ? <Empty title="No metrics" hint="Run a workflow on uploaded documents to extract metrics." /> : (
            <div className="scroll-thin max-h-[640px] overflow-y-auto"><Table head={['Metric', 'Value', 'Period', 'Source', 'Conf.', 'Status']}>
              {rows.map((m) => <tr key={m.id} onClick={() => trace(m.id)} className={`cursor-pointer hover:bg-forest-50/50 ${t?.metric.id === m.id ? 'bg-forest-50' : ''}`}>
                <td className="td font-medium">{m.label}{m.facility && <div className="text-xs font-normal text-ink-400">{m.facility}</div>}</td><td className="td tabular-nums">{fmt(m.value)} <span className="text-xs text-ink-400">{m.unit}</span></td>
                <td className="td">{m.year || '—'}</td><td className="td max-w-[160px] truncate text-xs text-ink-500">{m.document}<div>{m.location}</div></td><td className="td"><Conf v={m.confidence} /></td><td className="td"><Badge>{m.verification_status}</Badge></td></tr>)}</Table></div>)}
        </Card>
        <Card className="p-5 xl:col-span-2">
          {!t ? <Empty title="Select a metric" hint="The trust graph shows where the number came from." /> : (
            <>
              <Graph t={t} pick={setFocus} />
              <div className="mt-2 rounded-lg bg-ink-50 p-3 text-sm">
                {focus === 'doc' && <><b>{t.document.filename}</b><div className="text-xs text-ink-500">{t.document.source_type} evidence{t.document.url && <> · {t.document.url}</>}{t.document.ocr_used && ' · OCR (lower confidence)'}</div></>}
                {focus === 'loc' && <><div className="text-xs text-ink-500">{t.metric.location}</div><div className="mt-1 font-mono text-xs">“{t.evidence.text}”</div>{t.evidence.duplicate_of && <div className="mt-1 text-xs text-amber-600">Duplicate of evidence line #{t.evidence.duplicate_of}: not independent confirmation.</div>}</>}
                {focus === 'q' && (t.questions.length ? t.questions.map((x: any) => <div key={x.id} className="mb-1 text-xs"><b>{x.text}</b> → {x.answer} <Badge>{x.status}</Badge></div>) : <span className="text-xs text-ink-500">No questionnaire answer uses this evidence.</span>)}
                {focus === 'c' && (t.conflicts.length ? t.conflicts.map((x: any) => <div key={x.id} className="mb-1 text-xs"><Badge>{x.status}</Badge> {x.description}</div>) : <span className="text-xs text-ink-500">No conflicts.</span>)}
                {focus === 'a' && (t.approvals.length ? t.approvals.map((x: any, i: number) => <div key={i} className="text-xs"><Badge>{x.action}</Badge> {x.actor} · {new Date(x.ts + 'Z').toLocaleString()} {x.note && `— ${x.note}`}</div>) : <span className="text-xs text-ink-500">No human decisions recorded yet.</span>)}
              </div>
              <div className="mt-3 grid grid-cols-2 gap-2 text-xs text-ink-500"><div>Raw: <b className="text-ink-900">{t.metric.raw_value} {t.metric.unit}</b></div><div>Normalised: <b className="text-ink-900">{fmt(t.metric.norm_value)} {t.metric.norm_unit}</b></div><div>Estimated: <b className="text-ink-900">{t.metric.estimated ? 'yes' : 'no'}</b></div><div>Citation check: <b className="text-ink-900">{t.metric.citation_valid ? 'passed' : 'failed'}</b></div></div>
              <div className="mt-4 flex gap-2"><button className="btn-primary" onClick={() => decide('approve')}><Check className="h-4 w-4" />Approve</button><button className="btn-danger" onClick={() => decide('reject')}><X className="h-4 w-4" />Reject</button></div>
            </>)}
        </Card>
      </div>
    </>
  )
}

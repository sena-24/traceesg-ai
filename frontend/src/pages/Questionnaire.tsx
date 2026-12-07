import { useRef, useState } from 'react'
import { Check, ChevronDown, RefreshCw, Upload, X } from 'lucide-react'
import { api, pct, useApi } from '../lib/api'
import { Badge, Card, Conf, Empty, ErrorBox, PageHeader, Spinner } from '../components/ui'

export default function Questionnaire() {
  const { data: list, reload: reloadList } = useApi<any[]>('/questionnaires')
  const [sel, setSel] = useState<number | null>(null)
  const id = sel ?? list?.[0]?.id ?? null
  const { data, loading, error, reload } = useApi<any>(id ? `/questionnaires/${id}` : null, [id])
  const [filter, setFilter] = useState('all')
  const [open, setOpen] = useState<number | null>(null)
  const [err, setErr] = useState('')
  const ref = useRef<HTMLInputElement>(null)
  async function up(f: File) { const fd = new FormData(); fd.append('file', f); try { const r = await api('/questionnaires', { form: fd }); setSel(r.id); reloadList() } catch (e: any) { setErr(e.message) } }
  async function remap() { try { await api(`/questionnaires/${id}/remap`, { method: 'POST' }); reload(); reloadList() } catch (e: any) { setErr(e.message) } }
  async function decide(q: any, action: string) {
    const note = prompt(`Note for this ${action} decision (optional):`, ''); if (note === null) return
    let answer: string | undefined
    if (action === 'approve' && !q.chunk_id && !q.metric_id) { const a = prompt('No evidence supports this question. Enter a manual answer to approve (it is logged as manual):'); if (!a) return; answer = a }
    try { await api(`/questions/${q.id}/decision`, { body: { action, note, answer } }); reload(); reloadList() } catch (e: any) { setErr(e.message) }
  }
  const qs: any[] = data?.questions || []
  const rows = qs.filter((q) => filter === 'all' || q.status === filter)
  const cnt = (s: string) => qs.filter((q) => q.status === s).length
  const cur = list?.find((x) => x.id === id)
  return (
    <>
      <PageHeader title="Questionnaire Intelligence" sub="Answers are produced only from cited evidence. Conflicts are never auto-resolved; unsupported questions stay unanswered."
        actions={<><input ref={ref} type="file" hidden accept=".xlsx,.docx,.csv,.txt" onChange={(e) => e.target.files?.[0] && up(e.target.files[0])} /><button className="btn-ghost" onClick={() => ref.current?.click()}><Upload className="h-4 w-4" />Upload questionnaire</button>{id && <button className="btn-primary" onClick={remap}><RefreshCw className="h-4 w-4" />Re-map answers</button>}</>} />
      <ErrorBox msg={err || error} />
      {!list ? <Spinner /> : !list.length ? <Card><Empty title="No questionnaire uploaded" hint="Upload an .xlsx, .docx, .csv or .txt questionnaire. Questions are detected without fixed column names." /></Card> : (
        <>
          <div className="mb-4 flex flex-wrap items-center gap-3">
            <select className="input w-auto" value={id ?? ''} onChange={(e) => setSel(Number(e.target.value))}>{list.map((x) => <option key={x.id} value={x.id}>{x.filename} ({x.total} questions)</option>)}</select>
            {cur && <span className="text-sm text-ink-500">Completion {pct(((cur.status_counts.answered || 0) + (cur.status_counts.approved || 0)) / cur.total)}</span>}
            <div className="ml-auto flex flex-wrap gap-1 text-xs">{['all', 'answered', 'needs_review', 'unanswered', 'approved', 'rejected'].map((s) => <button key={s} onClick={() => setFilter(s)} className={`rounded-full px-3 py-1 ${filter === s ? 'bg-forest-800 text-white' : 'bg-white ring-1 ring-ink-200'}`}>{s.replace('_', ' ')}{s !== 'all' && ` ${cnt(s)}`}</button>)}</div>
          </div>
          <Card className="divide-y divide-ink-100">
            {loading ? <Spinner /> : !rows.length ? <Empty title="No questions in this filter" /> : rows.map((q) => (
              <div key={q.id} className="p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0 flex-1"><div className="text-xs text-ink-400">{q.row_ref}</div><div className="text-sm font-medium">{q.text}</div>
                    <div className={`mt-1.5 text-sm ${q.status === 'unanswered' ? 'italic text-ink-400' : ''}`}>{q.answer || 'No supported answer'}</div></div>
                  <div className="flex items-center gap-3"><Conf v={q.confidence} /><Badge>{q.status}</Badge>
                    <button className="btn-ghost px-2 py-1" aria-label="Approve" onClick={() => decide(q, 'approve')}><Check className="h-4 w-4" /></button><button className="btn-danger px-2 py-1" aria-label="Reject" onClick={() => decide(q, 'reject')}><X className="h-4 w-4" /></button>
                    <button aria-label="Details" onClick={() => setOpen(open === q.id ? null : q.id)}><ChevronDown className={`h-4 w-4 text-ink-400 transition-transform ${open === q.id ? 'rotate-180' : ''}`} /></button></div>
                </div>
                {open === q.id && <div className="mt-3 space-y-1 rounded-lg bg-ink-50 p-3 text-xs text-ink-500"><div><b>Method:</b> {q.method || '—'} · <b>Mapped metric:</b> {q.metric_key || 'none'}</div>{q.note && <div>{q.note}</div>}{q.source ? <div><b>Source:</b> {q.source.document} · {q.source.location}<div className="mt-1 font-mono text-ink-700">“{q.source.text}”</div></div> : <div><b>Source:</b> none</div>}</div>}
              </div>))}
          </Card>
        </>)}
    </>
  )
}

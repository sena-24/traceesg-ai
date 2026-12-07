import { DragEvent, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Eye, FileText, Play, Trash2, UploadCloud, X } from 'lucide-react'
import { api, fmt, getToken, useApi } from '../lib/api'
import { Badge, Card, Conf, Empty, ErrorBox, PageHeader, Spinner, Table } from '../components/ui'

type Up = { name: string; pct: number; err?: string }

function upload(file: File, onProgress: (p: number) => void): Promise<void> {
  return new Promise((res, rej) => {
    const x = new XMLHttpRequest(); const fd = new FormData(); fd.append('files', file)
    x.open('POST', '/api/documents'); x.setRequestHeader('Authorization', `Bearer ${getToken()}`)
    x.upload.onprogress = (e) => e.lengthComputable && onProgress(Math.round((e.loaded / e.total) * 100))
    x.onload = () => { if (x.status < 300) res(); else { let m = 'Upload failed'; try { m = JSON.parse(x.responseText).detail || m } catch { /* ignore */ } rej(new Error(m)) } }
    x.onerror = () => rej(new Error('Network error')); x.send(fd)
  })
}

export default function Documents() {
  const { data: docs, error, loading, reload } = useApi<any[]>('/documents')
  const [ups, setUps] = useState<Up[]>([])
  const [drag, setDrag] = useState(false)
  const [sel, setSel] = useState<any>(null)
  const [err, setErr] = useState('')
  const ref = useRef<HTMLInputElement>(null)
  const nav = useNavigate()
  async function handle(files: FileList | File[]) {
    const list = Array.from(files); setUps(list.map((f) => ({ name: f.name, pct: 0 })))
    await Promise.all(list.map((f, i) => upload(f, (p) => setUps((u) => u.map((x, j) => (j === i ? { ...x, pct: p } : x)))).catch((e) => setUps((u) => u.map((x, j) => (j === i ? { ...x, err: e.message } : x))))))
    reload()
  }
  const onDrop = (e: DragEvent) => { e.preventDefault(); setDrag(false); if (e.dataTransfer.files.length) handle(e.dataTransfer.files) }
  async function open(id: number) { try { setSel(await api(`/documents/${id}`)) } catch (e: any) { setErr(e.message) } }
  async function del(id: number) { if (!confirm('Delete this document and its extracted metrics?')) return; try { await api(`/documents/${id}`, { method: 'DELETE' }); setSel(null); reload() } catch (e: any) { setErr(e.message) } }
  async function process() { try { const r = await api('/workflows', { body: { objective: 'Extract and verify ESG evidence from uploaded documents' } }); nav(`/app/agents?run=${r.id}`) } catch (e: any) { setErr(e.message) } }
  const pending = (docs || []).filter((d) => d.status === 'uploaded').length
  return (
    <>
      <PageHeader title="Document Intelligence" sub="PDF (digital and scanned via OCR), Excel (merged, hidden sheets), Word, CSV, text and images. Extraction runs inside the agent workflow."
        actions={<button className="btn-primary" onClick={process} disabled={!pending}><Play className="h-4 w-4" />Process {pending || ''} pending</button>} />
      <ErrorBox msg={err || error} />
      <div onDragOver={(e) => { e.preventDefault(); setDrag(true) }} onDragLeave={() => setDrag(false)} onDrop={onDrop} onClick={() => ref.current?.click()}
        className={`mb-6 cursor-pointer rounded-xl border-2 border-dashed p-8 text-center transition-colors ${drag ? 'border-forest-500 bg-forest-50' : 'border-ink-200 bg-white hover:border-forest-300'}`}>
        <UploadCloud className="mx-auto mb-2 h-8 w-8 text-forest-500" /><div className="font-medium">Drag and drop files, or click to browse</div><div className="text-xs text-ink-400">pdf · xlsx · docx · csv · txt · png · jpg — max 25 MB each</div>
        <input ref={ref} type="file" multiple hidden accept=".pdf,.xlsx,.docx,.csv,.txt,.png,.jpg,.jpeg" onChange={(e) => e.target.files && handle(e.target.files)} />
      </div>
      {ups.length > 0 && <Card className="mb-6 divide-y divide-ink-100">{ups.map((u, i) => <div key={i} className="flex items-center gap-3 px-4 py-2.5 text-sm"><span className="min-w-0 flex-1 truncate">{u.name}</span>{u.err ? <span className="text-xs text-red-600">{u.err}</span> : <><div className="h-1.5 w-32 overflow-hidden rounded-full bg-ink-100"><div className="h-full bg-forest-500 transition-all" style={{ width: `${u.pct}%` }} /></div><span className="w-9 text-right text-xs tabular-nums">{u.pct}%</span></>}</div>)}</Card>}
      <Card>
        {loading ? <Spinner /> : !docs?.length ? <Empty title="No documents" hint="Upload files above, or load the sample dataset from the Dashboard." /> : (
          <Table head={['Document', 'Type', 'Status', 'Metrics', 'Notes', '']}>
            {docs.map((d) => (
              <tr key={d.id} className="hover:bg-ink-50/50">
                <td className="td"><div className="flex items-center gap-2 font-medium"><FileText className="h-4 w-4 text-ink-300" />{d.filename}</div>{d.url && <div className="text-xs text-ink-400">{d.url} · secondary</div>}</td>
                <td className="td uppercase text-ink-500">{d.kind}{d.ocr_used && <span className="ml-1 text-xs normal-case text-amber-600">OCR</span>}</td>
                <td className="td"><Badge>{d.status}</Badge></td><td className="td tabular-nums">{d.metrics}</td>
                <td className="td max-w-xs text-xs text-ink-500">{d.error || (d.warnings?.length ? `${d.warnings.length} warning(s)` : '')}</td>
                <td className="td text-right"><button className="btn-ghost px-2 py-1" aria-label="View" onClick={() => open(d.id)}><Eye className="h-4 w-4" /></button> <button className="btn-danger px-2 py-1" aria-label="Delete" onClick={() => del(d.id)}><Trash2 className="h-4 w-4" /></button></td>
              </tr>))}
          </Table>)}
      </Card>
      {sel && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/30" onClick={() => setSel(null)}>
          <div className="scroll-thin h-full w-full max-w-3xl overflow-y-auto bg-white p-6 shadow-2xl" onClick={(e) => e.stopPropagation()}>
            <div className="mb-4 flex items-start justify-between"><div><div className="text-lg font-semibold">{sel.filename}</div><div className="text-xs text-ink-400">{sel.kind} · {fmt(sel.size / 1024, 1)} KB · <Badge>{sel.status}</Badge></div></div><button onClick={() => setSel(null)} aria-label="Close"><X className="h-5 w-5" /></button></div>
            {sel.warnings?.map((w: string, i: number) => <div key={i} className="mb-1 rounded bg-amber-50 px-3 py-1.5 text-xs text-amber-800">{w}</div>)}
            <div className="mb-2 mt-4 text-sm font-medium">Extracted metrics ({sel.metric_rows.length})</div>
            {sel.metric_rows.length === 0 ? <div className="text-sm text-ink-400">No ESG metrics extracted from this document.</div> : (
              <Table head={['Metric', 'Value', 'Period', 'Facility', 'Location', 'Conf.']}>{sel.metric_rows.map((m: any) => <tr key={m.id}><td className="td">{m.label}{m.estimated && <span className="ml-1 text-xs text-amber-600">est.</span>}</td><td className="td tabular-nums">{fmt(m.value)} {m.unit}</td><td className="td">{m.year || '—'}</td><td className="td">{m.facility || '—'}</td><td className="td text-xs text-ink-500">{m.location}</td><td className="td"><Conf v={m.confidence} /></td></tr>)}</Table>)}
            <div className="mb-2 mt-6 text-sm font-medium">Document preview (evidence lines)</div>
            <div className="scroll-thin max-h-96 overflow-y-auto rounded-lg border border-ink-100 bg-ink-50 p-3 font-mono text-xs">{sel.preview.map((c: any) => <div key={c.id} className="flex gap-3 py-0.5"><span className="w-28 shrink-0 text-ink-400">{c.location}</span><span>{c.text}</span></div>)}</div>
          </div>
        </div>)}
    </>
  )
}

import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { AlertTriangle, CheckCircle2, ChevronDown, CircleDashed, Loader2, Play, RotateCcw, XCircle } from 'lucide-react'
import { api, fmt, useApi, useRunStream } from '../lib/api'
import { Badge, Card, Empty, ErrorBox, PageHeader } from '../components/ui'

function agentState(name: string, execs: any[], runStatus?: string) {
  const mine = execs.filter((e) => e.agent === name)
  if (!mine.length) return runStatus === 'completed' ? 'skipped' : 'pending'
  const last = mine[mine.length - 1]
  if (last.status === 'running') return 'running'
  if (last.status === 'failed') return runStatus === 'running' || runStatus === 'queued' ? 'retrying' : 'failed'
  return 'success'
}
const ICON: Record<string, any> = { pending: <CircleDashed className="h-4 w-4 text-ink-300" />, skipped: <CircleDashed className="h-4 w-4 text-ink-300" />, running: <Loader2 className="h-4 w-4 animate-spin text-sky-600" />, retrying: <AlertTriangle className="h-4 w-4 text-amber-500" />, failed: <XCircle className="h-4 w-4 text-red-600" />, success: <CheckCircle2 className="h-4 w-4 text-forest-600" /> }

export default function Agents() {
  const [sp, setSp] = useSearchParams()
  const { data: agents } = useApi<any[]>('/agents')
  const { data: runs, reload: reloadRuns } = useApi<any[]>('/workflows')
  const { data: qs } = useApi<any[]>('/questionnaires')
  const runId = sp.get('run') ? Number(sp.get('run')) : null
  const [nonce, setNonce] = useState(0)
  const snap = useRunStream(runId, nonce)
  const [open, setOpen] = useState<string | null>(null)
  const [f, setF] = useState({ objective: 'Extract, verify and report ESG evidence', urls: '', scope3: false, chaosAgent: '', chaosMode: 'transient' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => { if (!runId && runs?.length) setSp({ run: String(runs[0].id) }, { replace: true }) }, [runs, runId, setSp])
  useEffect(() => { if (snap?.run?.status) reloadRuns() }, [snap?.run?.status]) // eslint-disable-line
  const execs: any[] = snap?.executions || []
  const status = snap?.run?.status
  const total = useMemo(() => execs.reduce((a, e) => a + (e.duration_ms || 0), 0), [execs])
  const maxMs = Math.max(1, ...execs.map((e) => e.duration_ms || 0))
  async function start() {
    setErr(''); setBusy(true)
    try {
      const r = await api('/workflows', { body: { objective: f.objective, urls: f.urls.split('\n').map((s) => s.trim()).filter(Boolean), scope3_material: f.scope3, questionnaire_id: qs?.[0]?.id ?? null, inject_failure: f.chaosAgent ? { agent: f.chaosAgent, mode: f.chaosMode } : null } })
      setSp({ run: String(r.id) }); reloadRuns()
    } catch (e: any) { setErr(e.message) } finally { setBusy(false) }
  }
  async function resume() { try { await api(`/workflows/${runId}/resume`, { method: 'POST' }); setNonce((n) => n + 1) } catch (e: any) { setErr(e.message) } }
  return (
    <>
      <PageHeader title="AI Agent Control Center" sub="Twelve LangGraph agents with real execution, retries and logs. Token and cost columns are zero because this build makes no LLM calls." />
      <ErrorBox msg={err} />
      <div className="grid gap-6 xl:grid-cols-3">
        <div className="space-y-6">
          <Card className="space-y-3 p-5">
            <div className="font-medium">New workflow</div>
            <input className="input" value={f.objective} onChange={(e) => setF({ ...f, objective: e.target.value })} placeholder="ESG objective" />
            <textarea className="input h-16 font-mono text-xs" placeholder="Optional source URLs, one per line (robots.txt is respected)" value={f.urls} onChange={(e) => setF({ ...f, urls: e.target.value })} />
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={f.scope3} onChange={(e) => setF({ ...f, scope3: e.target.checked })} />Scope 3 is material (applicability)</label>
            <div className="rounded-lg border border-dashed border-ink-200 p-3"><div className="mb-2 text-xs font-medium uppercase tracking-wide text-ink-400">Failure-recovery test (optional)</div>
              <div className="flex gap-2"><select className="input" value={f.chaosAgent} onChange={(e) => setF({ ...f, chaosAgent: e.target.value })}><option value="">No injected failure</option>{agents?.map((a) => <option key={a.name} value={a.name}>{a.name}</option>)}</select>
                <select className="input w-36" value={f.chaosMode} onChange={(e) => setF({ ...f, chaosMode: e.target.value })}><option value="transient">transient (retry heals)</option><option value="permanent">permanent (then resume)</option></select></div></div>
            <button className="btn-primary w-full" onClick={start} disabled={busy}><Play className="h-4 w-4" />Run workflow</button>
          </Card>
          <Card className="p-2"><div className="px-3 py-2 text-sm font-medium">Run history</div>
            {!runs?.length ? <Empty title="No runs yet" /> : <ul className="max-h-72 overflow-y-auto">{runs.map((r) => <li key={r.id}><button onClick={() => setSp({ run: String(r.id) })} className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm hover:bg-ink-50 ${r.id === runId ? 'bg-forest-50' : ''}`}><span className="min-w-0 truncate">#{r.id} {r.objective}{r.chaos && <span className="ml-1 text-xs text-amber-600">[chaos]</span>}</span><Badge>{r.status}</Badge></button></li>)}</ul>}</Card>
        </div>
        <div className="space-y-6 xl:col-span-2">
          {!runId ? <Card><Empty title="Start a workflow" hint="Upload documents first, then run the multi-agent workflow." /></Card> : (
            <>
              <Card className="p-5">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-2"><div><div className="font-medium">Run #{runId} <Badge>{status || 'queued'}</Badge></div><div className="text-xs text-ink-400">{snap?.run?.objective} · total agent time {fmt(total / 1000, 2)}s · tokens 0 · cost $0.00</div></div>
                  {status === 'failed' && <button className="btn-primary" onClick={resume}><RotateCcw className="h-4 w-4" />Resume from failure</button>}</div>
                {snap?.run?.error && <ErrorBox msg={snap.run.error} />}
                <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                  {agents?.map((a) => { const s = agentState(a.name, execs, status); const mine = execs.filter((e) => e.agent === a.name); const last = mine[mine.length - 1]
                    return (
                      <div key={a.name} className={`rounded-lg border p-3 ${s === 'running' ? 'border-sky-300 bg-sky-50/40' : s === 'failed' ? 'border-red-200 bg-red-50/40' : 'border-ink-200'}`}>
                        <button className="flex w-full items-center justify-between text-left" onClick={() => setOpen(open === a.name ? null : a.name)}>
                          <span className="flex items-center gap-2 text-sm font-medium">{ICON[s]}{a.position}. {a.name.replace(/_/g, ' ')}</span><ChevronDown className={`h-4 w-4 text-ink-300 transition-transform ${open === a.name ? 'rotate-180' : ''}`} /></button>
                        <div className="mt-1.5 flex items-center gap-2 text-xs text-ink-500"><Badge>{s}</Badge>{mine.length > 1 && <span className="text-amber-600">{mine.length} attempts</span>}{last?.duration_ms != null && <span>{last.duration_ms} ms</span>}</div>
                        {last?.output?.summary && <div className="mt-1.5 text-xs text-ink-500">{last.output.summary}</div>}
                        {open === a.name && <div className="mt-2 space-y-1 border-t border-ink-100 pt-2 text-xs text-ink-500"><p>{a.responsibility}</p><p><b>Tools:</b> {a.tools.join(', ')}</p><p><b>Retries:</b> {a.max_retries} · <b>All-time:</b> {a.executions} runs, {a.failures} failures{a.avg_ms ? `, avg ${a.avg_ms} ms` : ''}</p><details><summary className="cursor-pointer">Output schema</summary><pre className="mt-1 max-h-40 overflow-auto rounded bg-ink-50 p-2">{JSON.stringify(a.output_schema?.properties, null, 1)}</pre></details></div>}
                      </div>) })}
                </div>
              </Card>
              <Card className="p-5"><div className="mb-3 font-medium">Execution timeline</div>
                {!execs.length ? <div className="text-sm text-ink-400">Waiting for the first agent…</div> : <div className="space-y-1.5">{execs.map((e) => <div key={e.id} className="flex items-center gap-3 text-xs"><span className="w-32 shrink-0 truncate">{e.agent.replace(/_/g, ' ')}{e.attempt > 1 && ` (try ${e.attempt})`}</span><div className="h-4 flex-1 rounded bg-ink-100"><div className={`h-full rounded ${e.status === 'failed' ? 'bg-red-400' : e.status === 'running' ? 'animate-pulse bg-sky-400' : 'bg-forest-500'}`} style={{ width: `${Math.max(3, ((e.duration_ms || 0) / maxMs) * 100)}%` }} /></div><span className="w-16 text-right tabular-nums text-ink-500">{e.duration_ms ?? '…'} ms</span></div>)}</div>}
              </Card>
              <Card className="p-5"><div className="mb-3 font-medium">Live agent logs</div>
                <div className="scroll-thin h-72 overflow-y-auto rounded-lg bg-ink-900 p-3 font-mono text-xs leading-relaxed text-ink-200">
                  {(snap?.logs || []).map((l: any) => <div key={l.id}><span className="text-ink-500">{new Date(l.ts + 'Z').toLocaleTimeString()}</span> <span className="text-emerald-300">{l.agent}</span> <span className={l.level === 'error' ? 'text-red-400' : l.level === 'warn' ? 'text-amber-300' : ''}>{l.message}</span></div>)}
                  {!snap?.logs?.length && <div className="text-ink-500">No log lines yet.</div>}</div>
              </Card>
            </>)}
        </div>
      </div>
    </>
  )
}

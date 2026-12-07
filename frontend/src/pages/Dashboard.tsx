import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts'
import { AlertTriangle, CheckCircle2, ClipboardCheck, Database, FileText, ShieldCheck, Sparkles } from 'lucide-react'
import { api, fmt, pct, useApi } from '../lib/api'
import { Card, Empty, ErrorBox, PageHeader, Spinner, Stat } from '../components/ui'

const COLORS: Record<string, string> = { compliant: '#2f8a68', missing_disclosure: '#f59e0b', non_compliant: '#dc2626', needs_review: '#0ea5e9', not_applicable: '#aab3ad' }

export default function Dashboard() {
  const { data: d, error, loading, reload } = useApi<any>('/dashboard')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const nav = useNavigate()
  async function demo() { setBusy(true); try { await api('/demo/load', { method: 'POST' }); await reload() } catch (e: any) { setErr(e.message) } finally { setBusy(false) } }
  if (loading) return <Spinner />
  if (!d) return <ErrorBox msg={error} />
  const comp = Object.entries(d.compliance || {}).map(([k, v]) => ({ name: k, value: v as number }))
  return (
    <>
      <PageHeader title="Dashboard" sub="Live status of your evidence workspace. All figures are computed from stored records."
        actions={<><button className="btn-ghost" onClick={demo} disabled={busy}><Sparkles className="h-4 w-4" />Load synthetic sample data</button><Link to="/app/agents" className="btn-primary">Run workflow</Link></>} />
      <ErrorBox msg={err || error} />
      {d.documents === 0 && <Card className="mb-6"><Empty title="No documents yet" hint="Upload your sustainability reports, workbooks and questionnaire, or load the bundled synthetic sample dataset to try the platform." action={<div className="flex gap-2"><button className="btn-primary" onClick={() => nav('/app/documents')}>Upload documents</button><button className="btn-ghost" onClick={demo}>Load sample data</button></div>} /></Card>}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        <Stat label="Documents" value={d.documents} sub={`${d.processed} processed`} icon={<FileText className="h-4 w-4" />} />
        <Stat label="Metrics" value={d.metrics} sub={`${d.citation_valid} citations valid`} icon={<Database className="h-4 w-4" />} />
        <Stat label="Evidence coverage" value={pct(d.evidence_coverage)} sub="answers with a source" icon={<ShieldCheck className="h-4 w-4" />} />
        <Stat label="Questionnaire" value={pct(d.questionnaire_completion)} sub={`${d.answered}/${d.questions} answered`} icon={<ClipboardCheck className="h-4 w-4" />} />
        <Stat label="Verification rate" value={pct(d.verification_rate)} sub="corroborated or approved" icon={<CheckCircle2 className="h-4 w-4" />} />
        <Stat label="Open conflicts" value={d.open_conflicts} sub="need human review" icon={<AlertTriangle className="h-4 w-4" />} />
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-5">
        <Card className="p-5 lg:col-span-2">
          <div className="mb-2 font-medium">Compliance overview</div>
          {comp.length === 0 ? <Empty title="Not evaluated" hint="Run a workflow or open the Compliance Center." /> : (
            <><div className="h-48"><ResponsiveContainer><PieChart><Pie data={comp} dataKey="value" nameKey="name" innerRadius={48} outerRadius={78} paddingAngle={2}>{comp.map((c) => <Cell key={c.name} fill={COLORS[c.name] || '#999'} />)}</Pie><Tooltip /></PieChart></ResponsiveContainer></div>
              <div className="mt-2 space-y-1 text-xs">{comp.map((c) => <div key={c.name} className="flex justify-between"><span className="flex items-center gap-2"><i className="h-2 w-2 rounded-full" style={{ background: COLORS[c.name] }} />{c.name.replace(/_/g, ' ')}</span><b>{fmt(c.value, 0)}</b></div>)}</div></>
          )}
        </Card>
        <Card className="p-5 lg:col-span-3">
          <div className="mb-3 font-medium">Recent activity</div>
          {d.recent.length === 0 ? <Empty title="No activity yet" /> : <ul className="divide-y divide-ink-100">{d.recent.map((a: any, i: number) => (
            <li key={i} className="flex items-start justify-between gap-3 py-2.5 text-sm"><div><span className="font-medium">{a.action.replace(/_/g, ' ')}</span> <span className="text-ink-400">· {a.entity}</span>{a.detail && <div className="max-w-md truncate text-xs text-ink-400">{a.detail}</div>}</div><div className="shrink-0 text-xs text-ink-400">{new Date(a.ts + 'Z').toLocaleString()}</div></li>))}</ul>}
        </Card>
      </div>
    </>
  )
}

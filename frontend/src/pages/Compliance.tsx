import { useMemo, useState } from 'react'
import { ShieldCheck } from 'lucide-react'
import { api, useApi } from '../lib/api'
import { Badge, Card, Empty, ErrorBox, PageHeader, Spinner, Table } from '../components/ui'

const HELP: Record<string, string> = { compliant: 'Evidence found', missing_disclosure: 'No evidence — a gap, not a violation', non_compliant: 'Evidence shows a requirement is not met', needs_review: 'Unresolved conflicts', not_applicable: 'Excluded by applicability check' }

export default function Compliance() {
  const { data: fws } = useApi<any[]>('/compliance/frameworks')
  const { data: finds, loading, error, reload } = useApi<any[]>('/compliance')
  const [fw, setFw] = useState('BRSR')
  const [s3, setS3] = useState(false)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const rows = useMemo(() => (finds || []).filter((f) => f.framework === fw), [finds, fw])
  const sum = (s: string) => rows.filter((r) => r.status === s).length
  async function run() { setBusy(true); try { await api('/compliance/evaluate', { body: { scope3_material: s3 } }); reload() } catch (e: any) { setErr(e.message) } finally { setBusy(false) } }
  return (
    <>
      <PageHeader title="Compliance Center" sub="Configurable, simplified framework mappings (data/frameworks.json). Missing disclosures are distinguished from non-compliance after applicability checks."
        actions={<><label className="flex items-center gap-2 rounded-lg border border-ink-200 bg-white px-3 text-sm"><input type="checkbox" checked={s3} onChange={(e) => setS3(e.target.checked)} />Scope 3 material</label><button className="btn-primary" onClick={run} disabled={busy}><ShieldCheck className="h-4 w-4" />Evaluate all frameworks</button></>} />
      <ErrorBox msg={err || error} />
      <div className="mb-4 flex flex-wrap gap-1">{fws?.map((f) => <button key={f.id} onClick={() => setFw(f.id)} className={`rounded-full px-3.5 py-1.5 text-sm ${fw === f.id ? 'bg-forest-800 text-white' : 'bg-white ring-1 ring-ink-200 hover:bg-ink-50'}`}>{f.name}</button>)}</div>
      {loading ? <Spinner /> : !rows.length ? <Card><Empty title="Not evaluated" hint="Click “Evaluate all frameworks” to map your evidence to disclosures." /></Card> : (
        <>
          <div className="mb-4 grid gap-3 sm:grid-cols-5">{Object.keys(HELP).map((s) => <Card key={s} className="p-3"><Badge>{s}</Badge><div className="mt-2 text-2xl font-semibold tabular-nums">{sum(s)}</div><div className="mt-1 text-[11px] leading-tight text-ink-400">{HELP[s]}</div></Card>)}</div>
          <Card><Table head={['Disclosure', 'Requirement', 'Status', 'Finding']}>{rows.map((r) => <tr key={r.id}><td className="td font-mono text-xs">{r.disclosure_id}</td><td className="td font-medium">{r.title}</td><td className="td"><Badge>{r.status}</Badge></td><td className="td text-sm text-ink-500">{r.detail}</td></tr>)}</Table></Card>
        </>)}
    </>)
}

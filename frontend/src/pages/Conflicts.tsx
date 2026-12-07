import { useState } from 'react'
import { Gavel } from 'lucide-react'
import { api, fmt, useApi } from '../lib/api'
import { Badge, Card, Empty, ErrorBox, PageHeader, Spinner } from '../components/ui'

const LABEL: Record<string, string> = { value_mismatch: 'Value mismatch', estimated_vs_actual: 'Estimated vs actual', facility_discrepancy: 'Facility discrepancy', period_mismatch: 'Period mismatch', unit_inconsistency: 'Unit inconsistency', calculated_vs_reported: 'Calculated vs reported' }

function ConflictCard({ c, done }: { c: any; done: () => void }) {
  const [pick, setPick] = useState<number | null>(null)
  const [note, setNote] = useState('')
  const [err, setErr] = useState('')
  async function resolve() { try { await api(`/conflicts/${c.id}/resolve`, { body: { metric_id: pick, note } }); done() } catch (e: any) { setErr(e.message) } }
  const open = c.status === 'open'
  return (
    <Card className="p-5">
      <div className="flex flex-wrap items-center gap-2"><Badge tone={open ? 'amber' : 'gray'}>{LABEL[c.kind] || c.kind}</Badge><Badge>{c.status}</Badge><span className="text-xs text-ink-400">{c.year || 'period n/a'}{c.facility && ` · ${c.facility}`}</span></div>
      <p className="mt-2 text-sm">{c.description}</p>
      <div className="scroll-thin mt-3 overflow-x-auto"><table className="w-full min-w-[560px] text-sm"><thead className="text-xs uppercase text-ink-400"><tr><th className="py-1 text-left">{open && c.kind !== 'facility_discrepancy' ? 'Use' : ''}</th><th className="text-left">Document</th><th className="text-left">Value</th><th className="text-left">Normalised</th><th className="text-left">Facility</th><th className="text-left">Location</th><th className="text-left">Flags</th></tr></thead>
        <tbody>{c.evidence.map((e: any) => <tr key={e.metric_id} className={`border-t border-ink-100 ${c.resolution_metric_id === e.metric_id ? 'bg-forest-50' : ''}`}>
          <td className="py-2">{open && <input type="radio" name={`c${c.id}`} aria-label="Select value" checked={pick === e.metric_id} onChange={() => setPick(e.metric_id)} />}</td>
          <td className="max-w-[180px] truncate">{e.document}</td><td className="tabular-nums">{fmt(e.value)} {e.unit}</td><td className="tabular-nums">{fmt(e.norm_value)} {e.norm_unit}</td><td>{e.facility || 'company'}</td><td className="text-xs text-ink-500">{e.location}</td><td>{e.estimated && <Badge tone="amber">estimated</Badge>}</td></tr>)}</tbody></table></div>
      {open ? (<div className="mt-3 space-y-2"><ErrorBox msg={err} />
        <input className="input" placeholder="Justification (required, stored in the audit trail)" value={note} onChange={(e) => setNote(e.target.value)} />
        <div className="flex flex-wrap items-center gap-2"><button className="btn-primary" disabled={note.trim().length < 3 || (c.kind !== 'facility_discrepancy' && c.kind !== 'calculated_vs_reported' && pick == null)} onClick={resolve}><Gavel className="h-4 w-4" />Approve resolution</button>
          <span className="text-xs text-ink-400">{c.kind === 'facility_discrepancy' || c.kind === 'calculated_vs_reported' ? 'Acknowledge after review; select a value only if one should be approved.' : 'Choose the value to approve; others are marked superseded.'}</span></div></div>)
        : <div className="mt-3 text-xs text-ink-500">{c.resolved_by ? `Resolved by ${c.resolved_by}: ${c.note || ''}` : 'Informational: values agree after unit conversion.'}</div>}
    </Card>)
}

export default function Conflicts() {
  const { data, loading, error, reload } = useApi<any[]>('/conflicts')
  if (loading) return <Spinner />
  const open = (data || []).filter((c) => c.status === 'open'), rest = (data || []).filter((c) => c.status !== 'open')
  return (
    <>
      <PageHeader title="Conflict Resolution" sub="TraceESG never silently picks a value. Compare the sources, choose, justify, and the decision enters the audit trail." />
      <ErrorBox msg={error} />
      <div className="mb-3 text-sm font-medium">Needs review ({open.length})</div>
      {!open.length ? <Card><Empty title="No open conflicts" hint="Conflicts appear after a workflow compares evidence across documents." /></Card> : <div className="space-y-4">{open.map((c) => <ConflictCard key={c.id} c={c} done={reload} />)}</div>}
      {rest.length > 0 && <><div className="mb-3 mt-8 text-sm font-medium">Resolved and informational ({rest.length})</div><div className="space-y-4">{rest.map((c) => <ConflictCard key={c.id} c={c} done={reload} />)}</div></>}
    </>)
}

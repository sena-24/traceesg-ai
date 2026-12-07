import { useState } from 'react'
import { fmt, useApi } from '../lib/api'
import { Badge, Card, Empty, ErrorBox, PageHeader, Spinner, Table } from '../components/ui'

const TABS = [['runs', 'Workflow history'], ['audit', 'Audit lineage'], ['approvals', 'Approval history'], ['errors', 'Error log']] as const
const T = (x: string) => new Date(x + 'Z').toLocaleString()

export default function Audit() {
  const { data, loading, error } = useApi<any>('/audit')
  const [tab, setTab] = useState<string>('runs')
  if (loading) return <Spinner />
  const rows = data?.[tab] || []
  return (
    <>
      <PageHeader title="Audit & Monitoring" sub="Every upload, workflow, agent failure, approval and conflict resolution is recorded with actor and time." />
      <ErrorBox msg={error} />
      <div className="mb-4 flex flex-wrap gap-1">{TABS.map(([k, l]) => <button key={k} onClick={() => setTab(k)} className={`rounded-full px-3.5 py-1.5 text-sm ${tab === k ? 'bg-forest-800 text-white' : 'bg-white ring-1 ring-ink-200'}`}>{l} <span className="opacity-60">{data?.[k]?.length ?? 0}</span></button>)}</div>
      <Card>{!rows.length ? <Empty title="Nothing recorded yet" /> : (
        <>
          {tab === 'runs' && <Table head={['Run', 'Objective', 'Status', 'Agents done', 'Started', 'Error']}>{rows.map((r: any) => <tr key={r.id}><td className="td">#{r.id}{r.chaos && <span className="ml-1 text-xs text-amber-600">[chaos]</span>}</td><td className="td">{r.objective}</td><td className="td"><Badge>{r.status}</Badge></td><td className="td tabular-nums">{r.completed.length}/12</td><td className="td text-xs text-ink-500">{T(r.started_at)}</td><td className="td max-w-xs text-xs text-red-600">{r.error}</td></tr>)}</Table>}
          {tab === 'audit' && <Table head={['When', 'Actor', 'Action', 'Entity', 'Detail']}>{rows.map((a: any) => <tr key={a.id}><td className="td whitespace-nowrap text-xs text-ink-500">{T(a.ts)}</td><td className="td text-xs">{a.actor}</td><td className="td font-medium">{a.action.replace(/_/g, ' ')}</td><td className="td text-xs">{a.entity}{a.entity_id ? ` #${a.entity_id}` : ''}</td><td className="td max-w-md truncate text-xs text-ink-500">{a.detail}</td></tr>)}</Table>}
          {tab === 'approvals' && <Table head={['When', 'Actor', 'Decision', 'Entity', 'Note']}>{rows.map((a: any) => <tr key={a.id}><td className="td whitespace-nowrap text-xs text-ink-500">{T(a.ts)}</td><td className="td text-xs">{a.actor}</td><td className="td"><Badge>{a.action === 'approve' ? 'approved' : a.action === 'reject' ? 'rejected' : 'resolved'}</Badge></td><td className="td text-xs">{a.entity_type} #{a.entity_id}</td><td className="td text-xs text-ink-500">{a.note}</td></tr>)}</Table>}
          {tab === 'errors' && <Table head={['When', 'Run', 'Agent', 'Attempt', 'Error']}>{rows.map((e: any) => <tr key={e.id}><td className="td whitespace-nowrap text-xs text-ink-500">{T(e.started_at)}</td><td className="td">#{e.run_id}</td><td className="td font-medium">{e.agent}</td><td className="td tabular-nums">{fmt(e.attempt, 0)}</td><td className="td font-mono text-xs text-red-600">{e.error}</td></tr>)}</Table>}
        </>)}</Card>
    </>)
}

import { useState } from 'react'
import { Download, FilePlus2 } from 'lucide-react'
import { api, download, useApi } from '../lib/api'
import { Badge, Card, Empty, ErrorBox, PageHeader, Spinner, Table } from '../components/ui'

export default function Reports() {
  const { data, loading, error, reload } = useApi<any[]>('/reports')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  async function gen() { setBusy(true); setErr(''); try { await api('/reports', { method: 'POST' }); reload() } catch (e: any) { setErr(e.message) } finally { setBusy(false) } }
  async function dl(r: any) { try { await download(`/reports/${r.id}/download`, `${r.title.replace(/\s+/g, '_')}_${r.id}.${r.fmt}`) } catch (e: any) { setErr(e.message) } }
  return (
    <>
      <PageHeader title="Reports Center" sub="Reports are generated from stored records only: consolidated metrics with sources, open conflicts, calculations, compliance findings and the filled questionnaire (XLSX)."
        actions={<button className="btn-primary" onClick={gen} disabled={busy}><FilePlus2 className="h-4 w-4" />Generate report</button>} />
      <ErrorBox msg={err || error} />
      <Card>{loading ? <Spinner /> : !data?.length ? <Empty title="No reports yet" hint="Generate one manually or run a workflow (the Report agent generates it)." /> : (
        <Table head={['Report', 'Format', 'Run', 'Created', '']}>{data.map((r) => <tr key={r.id}><td className="td font-medium">{r.title} #{r.id}</td><td className="td"><Badge tone="green">{r.fmt}</Badge></td><td className="td">{r.run_id ? `#${r.run_id}` : 'manual'}</td><td className="td text-ink-500">{new Date(r.created_at + 'Z').toLocaleString()}</td><td className="td text-right"><button className="btn-ghost" onClick={() => dl(r)}><Download className="h-4 w-4" />Download</button></td></tr>)}</Table>)}</Card>
    </>)
}

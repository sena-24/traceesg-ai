import { useMemo } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { AlertTriangle } from 'lucide-react'
import { fmt, useApi } from '../lib/api'
import { Badge, Card, Empty, ErrorBox, PageHeader, Spinner, Table } from '../components/ui'

const C = ['#0d3a2c', '#2f8a68', '#8bc2a8', '#f59e0b']

function Chart({ title, keys, series, unit }: { title: string; keys: string[]; series: any[]; unit: string }) {
  const years = [...new Set(series.filter((s) => keys.includes(s.key) && s.year).map((s) => s.year))].sort()
  const data = years.map((y) => ({ year: y, ...Object.fromEntries(keys.map((k) => [k, series.find((s) => s.key === k && s.year === y)?.value ?? null])) }))
  const name = (k: string) => series.find((s) => s.key === k)?.label || k
  return (
    <Card className="p-5"><div className="mb-3 flex items-baseline justify-between"><div className="font-medium">{title}</div><div className="text-xs text-ink-400">{unit}</div></div>
      {!data.length ? <Empty title="No data" /> : <div className="h-60"><ResponsiveContainer><BarChart data={data}><CartesianGrid strokeDasharray="3 3" stroke="#ebefed" vertical={false} /><XAxis dataKey="year" tick={{ fontSize: 12 }} /><YAxis tick={{ fontSize: 12 }} tickFormatter={(v) => v.toLocaleString()} /><Tooltip formatter={(v: any) => fmt(v)} />{keys.length > 1 && <Legend />}{keys.map((k, i) => <Bar key={k} dataKey={k} name={name(k)} fill={C[i % C.length]} radius={[4, 4, 0, 0]} />)}</BarChart></ResponsiveContainer></div>}
      {series.filter((s) => keys.includes(s.key) && s.status === 'conflict').map((s) => <div key={s.key + s.year} className="mt-2 flex items-center gap-1.5 text-xs text-amber-700"><AlertTriangle className="h-3.5 w-3.5" />{s.label} {s.year}: not plotted — unresolved conflict</div>)}
    </Card>
  )
}

export default function Analytics() {
  const { data, loading, error } = useApi<any>('/analytics')
  const s = data?.series || []
  const calcs = useMemo(() => data?.calculations || [], [data])
  if (loading) return <Spinner />
  return (
    <>
      <PageHeader title="ESG Analytics" sub="Consolidated values by period. Metrics with unresolved conflicts are not plotted; calculations use deterministic formulas and versioned factors." />
      <ErrorBox msg={error} />
      {!s.length ? <Card><Empty title="No analytics yet" hint="Run a workflow on uploaded documents." /></Card> : (
        <div className="grid gap-6 lg:grid-cols-2">
          <Chart title="Scope 1 emissions" keys={['scope1_emissions']} series={s} unit="tCO₂e" />
          <Chart title="Scope 2 emissions" keys={['scope2_location', 'scope2_market', 'scope2_emissions']} series={s} unit="tCO₂e" />
          <Chart title="Energy consumption" keys={['energy_consumption']} series={s} unit="GJ" />
          <Chart title="Water consumption" keys={['water_consumption']} series={s} unit="kL" />
          <Chart title="Waste generated" keys={['waste_generated']} series={s} unit="tonnes" />
          <Chart title="Scope 3 emissions (reported)" keys={['scope3_emissions']} series={s} unit="tCO₂e" />
        </div>)}
      <Card className="mt-6">
        <div className="border-b border-ink-100 p-4"><div className="font-medium">Deterministic calculations</div>
          <div className="mt-1 text-xs text-amber-700">Factor set {data?.factor_version}: illustrative defaults. Replace with official factors (CEA, IPCC, DEFRA) before real reporting.</div></div>
        {!calcs.length ? <Empty title="No calculations" hint="Calculations need activity data (fuel, electricity, travel, revenue)." /> : (
          <Table head={['Calculation', 'Period', 'Result', 'Formula', 'Inputs', 'Note']}>{calcs.map((c: any) => <tr key={c.id}><td className="td font-medium">{c.name}</td><td className="td">{c.year}</td><td className="td tabular-nums font-semibold">{fmt(c.result)} <span className="text-xs font-normal text-ink-400">{c.unit}</span></td><td className="td font-mono text-xs">{c.formula}<div className="text-ink-400">{c.method_version}</div></td><td className="td text-xs text-ink-500">{Object.entries(c.inputs).map(([k, v]: any) => <div key={k}>{k}: {fmt(v)}</div>)}</td><td className="td text-xs text-ink-500">{c.note}</td></tr>)}</Table>)}
      </Card>
    </>
  )
}

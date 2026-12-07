import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import { ArrowRight, Calculator, FileSearch, GitCompare, Leaf, Network, ShieldCheck, ClipboardCheck } from 'lucide-react'
import { api, getToken } from '../lib/api'

const AGENTS = ['Orchestrator', 'Planner', 'Research', 'Web Search', 'Web Scraping', 'Doc Extraction', 'ESG Mapping', 'Verification', 'RAG', 'Calculation', 'Compliance', 'Report']
const FEATURES = [
  { i: Network, t: 'Evidence trust graph', d: 'Every metric traces to its document, page or cell, extracted value, unit, period and facility.' },
  { i: FileSearch, t: 'Universal extraction', d: 'Digital and scanned PDFs (OCR), multi-sheet Excel with merged and hidden cells, and Word files.' },
  { i: ClipboardCheck, t: 'Grounded questionnaires', d: 'Answers are generated only from cited evidence. Anything unsupported stays unanswered.' },
  { i: Calculator, t: 'Deterministic maths', d: 'Scope 1/2/3 and intensity KPIs with versioned factors. No LLM arithmetic.' },
  { i: GitCompare, t: 'Conflict engine', d: 'Value, unit, period, estimate and facility conflicts are surfaced for human review, never silently resolved.' },
  { i: ShieldCheck, t: 'Compliance intelligence', d: 'Separates missing disclosures from non-compliance across BRSR, GRI, IFRS S1/S2, ESRS and GHG Protocol.' },
]

export default function Landing() {
  const [s, setS] = useState<any>(null)
  const [active, setActive] = useState(0)
  useEffect(() => { api('/public/stats').then(setS).catch(() => setS(null)) }, [])
  useEffect(() => { const t = setInterval(() => setActive((a) => (a + 1) % AGENTS.length), 900); return () => clearInterval(t) }, [])
  const cta = getToken() ? { to: '/app', label: 'Open dashboard' } : { to: '/register', label: 'Get started' }
  return (
    <div className="min-h-full bg-white">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-5 py-5">
        <div className="flex items-center gap-2 font-semibold"><span className="grid h-8 w-8 place-items-center rounded-lg bg-forest-800 text-emerald-300"><Leaf className="h-4 w-4" /></span>TraceESG <span className="text-forest-600">AI</span></div>
        <div className="flex items-center gap-2">{!getToken() && <Link to="/login" className="btn-ghost">Sign in</Link>}<Link to={cta.to} className="btn-primary">{cta.label}</Link></div>
      </header>
      <section className="relative overflow-hidden border-b border-ink-100 bg-gradient-to-b from-forest-50 to-white">
        <div className="mx-auto max-w-6xl px-5 pb-20 pt-16 text-center">
          <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
            <span className="rounded-full border border-forest-200 bg-white px-3 py-1 text-xs font-medium text-forest-700">Multi-agent ESG intelligence · evidence first</span>
            <h1 className="mx-auto mt-6 max-w-3xl text-4xl font-semibold tracking-tight text-ink-900 sm:text-6xl">Every ESG answer, <span className="text-forest-600">traced to its source.</span></h1>
            <p className="mx-auto mt-5 max-w-2xl text-lg text-ink-500">TraceESG reads your reports, spreadsheets and scans, fills your questionnaires, calculates emissions deterministically and shows exactly where every number came from.</p>
            <div className="mt-8 flex justify-center gap-3"><Link to={cta.to} className="btn-primary px-5 py-3">{cta.label} <ArrowRight className="h-4 w-4" /></Link><a href="#how" className="btn-ghost px-5 py-3">How it works</a></div>
          </motion.div>
        </div>
      </section>
      <section id="how" className="mx-auto max-w-6xl px-5 py-16">
        <h2 className="text-center text-2xl font-semibold tracking-tight">Twelve agents, one auditable workflow</h2>
        <p className="mx-auto mt-2 max-w-xl text-center text-sm text-ink-500">Each agent has a defined responsibility, typed I/O, retries and execution logs. The planner routes around agents the job does not need.</p>
        <div className="mt-8 flex flex-wrap justify-center gap-2" aria-label="Workflow animation">
          {AGENTS.map((a, i) => (
            <div key={a} className="flex items-center gap-2">
              <motion.div animate={{ scale: active === i ? 1.06 : 1 }} className={`rounded-lg border px-3 py-2 text-sm transition-colors ${active === i ? 'border-forest-600 bg-forest-800 text-white' : i < active ? 'border-forest-200 bg-forest-50 text-forest-700' : 'border-ink-200 bg-white text-ink-500'}`}>{i + 1}. {a}</motion.div>
              {i < AGENTS.length - 1 && <ArrowRight className="hidden h-3.5 w-3.5 text-ink-300 sm:block" />}
            </div>
          ))}
        </div>
      </section>
      <section className="mx-auto grid max-w-6xl gap-4 px-5 pb-16 sm:grid-cols-2 lg:grid-cols-3">
        {FEATURES.map(({ i: Icon, t, d }) => (
          <div key={t} className="card p-5"><div className="mb-3 grid h-9 w-9 place-items-center rounded-lg bg-forest-50 text-forest-700"><Icon className="h-4 w-4" /></div><div className="font-medium">{t}</div><p className="mt-1 text-sm text-ink-500">{d}</p></div>
        ))}
      </section>
      <section className="bg-forest-950 py-14 text-white">
        <div className="mx-auto max-w-6xl px-5">
          <div className="grid grid-cols-2 gap-6 text-center sm:grid-cols-5">
            {[['Documents', s?.documents], ['Metrics extracted', s?.metrics], ['Workflow runs', s?.workflow_runs], ['Agent executions', s?.agent_executions], ['Conflicts detected', s?.conflicts_detected]].map(([l, v]) => (
              <div key={l as string}><div className="text-3xl font-semibold tabular-nums text-emerald-300">{v ?? '—'}</div><div className="mt-1 text-xs uppercase tracking-wide text-forest-300">{l}</div></div>
            ))}
          </div>
          <p className="mt-6 text-center text-xs text-forest-300">Live counts from this deployment’s database. Nothing here is a marketing figure.</p>
        </div>
      </section>
      <footer className="py-8 text-center text-xs text-ink-400">TraceESG AI · built for the Impactree.ai assignment</footer>
    </div>
  )
}

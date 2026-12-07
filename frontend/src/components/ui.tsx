import { ReactNode } from 'react'
import { Loader2, Inbox, AlertCircle } from 'lucide-react'

const TONES: Record<string, string> = {
  green: 'bg-forest-50 text-forest-700 ring-forest-200', amber: 'bg-amber-50 text-amber-700 ring-amber-200', red: 'bg-red-50 text-red-700 ring-red-200',
  gray: 'bg-ink-100 text-ink-500 ring-ink-200', blue: 'bg-sky-50 text-sky-700 ring-sky-200',
}
const STATUS: Record<string, string> = {
  processed: 'green', answered: 'green', approved: 'green', compliant: 'green', corroborated: 'green', success: 'green', completed: 'green', resolved: 'green',
  needs_review: 'amber', single_source: 'amber', open: 'amber', running: 'blue', queued: 'blue', uploaded: 'blue', missing_disclosure: 'amber', unverified: 'gray',
  failed: 'red', non_compliant: 'red', conflict: 'red', rejected: 'red', unanswered: 'gray', not_applicable: 'gray', duplicate: 'gray', info: 'gray', pending: 'gray', skipped: 'gray',
}
export const Badge = ({ children, tone }: { children: ReactNode; tone?: string }) => (
  <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${TONES[tone || STATUS[String(children)] || 'gray']}`}>{typeof children === 'string' ? children.replace(/_/g, ' ') : children}</span>
)
export const Card = ({ children, className = '' }: { children: ReactNode; className?: string }) => <div className={`card ${className}`}>{children}</div>
export const PageHeader = ({ title, sub, actions }: { title: string; sub?: string; actions?: ReactNode }) => (
  <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
    <div><h1 className="text-2xl font-semibold tracking-tight text-ink-900">{title}</h1>{sub && <p className="mt-1 max-w-2xl text-sm text-ink-500">{sub}</p>}</div>
    <div className="flex flex-wrap gap-2">{actions}</div>
  </div>
)
export const Spinner = () => <div className="flex items-center gap-2 p-6 text-sm text-ink-400"><Loader2 className="h-4 w-4 animate-spin" /> Loading…</div>
export const ErrorBox = ({ msg }: { msg: string }) => msg ? <div className="mb-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700"><AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />{msg}</div> : null
export const Empty = ({ title, hint, action }: { title: string; hint?: string; action?: ReactNode }) => (
  <div className="flex flex-col items-center justify-center px-6 py-14 text-center"><Inbox className="mb-3 h-8 w-8 text-ink-300" /><div className="font-medium text-ink-700">{title}</div>{hint && <div className="mt-1 max-w-sm text-sm text-ink-400">{hint}</div>}{action && <div className="mt-4">{action}</div>}</div>
)
export const Stat = ({ label, value, sub, icon }: { label: string; value: ReactNode; sub?: string; icon?: ReactNode }) => (
  <Card className="p-4"><div className="flex items-center justify-between text-xs font-medium uppercase tracking-wide text-ink-400">{label}{icon}</div><div className="mt-2 text-2xl font-semibold tabular-nums">{value}</div>{sub && <div className="mt-1 text-xs text-ink-400">{sub}</div>}</Card>
)
export const Table = ({ head, children }: { head: string[]; children: ReactNode }) => (
  <div className="scroll-thin overflow-x-auto"><table className="w-full min-w-[640px]"><thead className="border-b border-ink-100 bg-ink-50/60"><tr>{head.map((h) => <th key={h} className="th">{h}</th>)}</tr></thead><tbody className="divide-y divide-ink-100">{children}</tbody></table></div>
)
export const Conf = ({ v }: { v: number | null | undefined }) => {
  const p = Math.round((v || 0) * 100)
  return <div className="flex items-center gap-2"><div className="h-1.5 w-14 overflow-hidden rounded-full bg-ink-100"><div className={`h-full ${p >= 80 ? 'bg-forest-500' : p >= 50 ? 'bg-amber-400' : 'bg-red-400'}`} style={{ width: `${p}%` }} /></div><span className="text-xs tabular-nums text-ink-500">{p}%</span></div>
}

import { useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { Activity, BarChart3, Bot, FileText, GitCompare, LayoutDashboard, LogOut, Menu, Network, ClipboardCheck, ScrollText, ShieldCheck, Leaf, X } from 'lucide-react'
import { clearSession, getUser } from '../lib/api'

const NAV = [
  { to: '/app', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/app/documents', label: 'Documents', icon: FileText },
  { to: '/app/agents', label: 'Agent Control', icon: Bot },
  { to: '/app/evidence', label: 'Evidence Explorer', icon: Network },
  { to: '/app/questionnaire', label: 'Questionnaire', icon: ClipboardCheck },
  { to: '/app/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/app/conflicts', label: 'Conflicts', icon: GitCompare },
  { to: '/app/compliance', label: 'Compliance', icon: ShieldCheck },
  { to: '/app/reports', label: 'Reports', icon: ScrollText },
  { to: '/app/audit', label: 'Audit & Monitoring', icon: Activity },
]

export default function Shell() {
  const [open, setOpen] = useState(false)
  const nav = useNavigate()
  const user = getUser()
  const side = (
    <div className="flex h-full flex-col bg-forest-950 text-forest-100">
      <div className="flex items-center gap-2 px-5 py-5"><div className="grid h-8 w-8 place-items-center rounded-lg bg-emerald-500/20 text-emerald-300"><Leaf className="h-4 w-4" /></div><span className="text-[15px] font-semibold tracking-tight text-white">TraceESG <span className="text-emerald-400">AI</span></span></div>
      <nav className="flex-1 space-y-0.5 overflow-y-auto px-3 py-2">
        {NAV.map(({ to, label, icon: Icon, end }) => (
          <NavLink key={to} to={to} end={end} onClick={() => setOpen(false)} className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors ${isActive ? 'bg-white/10 font-medium text-white' : 'text-forest-200/80 hover:bg-white/5 hover:text-white'}`}>
            <Icon className="h-4 w-4" />{label}
          </NavLink>
        ))}
      </nav>
      <div className="border-t border-white/10 p-4 text-xs">
        <div className="truncate font-medium text-white">{user?.name}</div><div className="truncate text-forest-300">{user?.organization}</div>
        <button className="mt-3 flex items-center gap-2 text-forest-300 hover:text-white" onClick={() => { clearSession(); nav('/') }}><LogOut className="h-3.5 w-3.5" /> Sign out</button>
      </div>
    </div>
  )
  return (
    <div className="flex h-full">
      <aside className="hidden w-60 shrink-0 lg:block">{side}</aside>
      {open && <div className="fixed inset-0 z-40 lg:hidden"><div className="absolute inset-0 bg-black/40" onClick={() => setOpen(false)} /><div className="relative h-full w-64">{side}</div></div>}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 border-b border-ink-200/70 bg-white px-4 py-3 lg:hidden">
          <button aria-label="Menu" onClick={() => setOpen(!open)}>{open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}</button><span className="font-semibold">TraceESG AI</span>
        </header>
        <main className="scroll-thin flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8"><div className="mx-auto max-w-7xl"><Outlet /></div></main>
      </div>
    </div>
  )
}

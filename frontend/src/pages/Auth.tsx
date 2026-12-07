import { FormEvent, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Leaf, Loader2 } from 'lucide-react'
import { api, setSession } from '../lib/api'
import { ErrorBox } from '../components/ui'

export default function Auth({ mode }: { mode: 'login' | 'register' }) {
  const nav = useNavigate()
  const [f, setF] = useState({ name: '', organization: '', email: '', password: '' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const reg = mode === 'register'
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value })
  async function submit(e: FormEvent) {
    e.preventDefault(); setErr(''); setBusy(true)
    try { const r = await api(`/auth/${mode}`, { body: reg ? f : { email: f.email, password: f.password } }); setSession(r.token, r.user); nav('/app') }
    catch (e: any) { setErr(e.message) } finally { setBusy(false) }
  }
  return (
    <div className="grid min-h-full lg:grid-cols-2">
      <div className="hidden flex-col justify-between bg-forest-950 p-10 text-white lg:flex">
        <Link to="/" className="flex items-center gap-2 font-semibold"><Leaf className="h-5 w-5 text-emerald-400" />TraceESG AI</Link>
        <div><p className="text-3xl font-semibold leading-tight">Defensible ESG numbers start with traceable evidence.</p><p className="mt-3 text-sm text-forest-300">Upload documents, let the agents extract and cross-check, and approve what goes into your report.</p></div>
        <div className="text-xs text-forest-400">Conflicts are never silently resolved.</div>
      </div>
      <div className="flex items-center justify-center p-6">
        <form onSubmit={submit} className="w-full max-w-sm space-y-4">
          <div><h1 className="text-2xl font-semibold tracking-tight">{reg ? 'Create your workspace' : 'Welcome back'}</h1><p className="mt-1 text-sm text-ink-500">{reg ? 'Each organization gets an isolated evidence workspace.' : 'Sign in to continue.'}</p></div>
          <ErrorBox msg={err} />
          {reg && <><input className="input" placeholder="Your name" value={f.name} onChange={set('name')} required /><input className="input" placeholder="Organization" value={f.organization} onChange={set('organization')} required /></>}
          <input className="input" type="email" placeholder="Email" value={f.email} onChange={set('email')} required autoComplete="email" />
          <input className="input" type="password" placeholder={reg ? 'Password (min 8 characters)' : 'Password'} value={f.password} onChange={set('password')} required minLength={reg ? 8 : 1} autoComplete={reg ? 'new-password' : 'current-password'} />
          <button className="btn-primary w-full" disabled={busy}>{busy && <Loader2 className="h-4 w-4 animate-spin" />}{reg ? 'Create account' : 'Sign in'}</button>
          <p className="text-center text-sm text-ink-500">{reg ? <>Already registered? <Link className="font-medium text-forest-700" to="/login">Sign in</Link></> : <>New here? <Link className="font-medium text-forest-700" to="/register">Create an account</Link></>}</p>
        </form>
      </div>
    </div>
  )
}

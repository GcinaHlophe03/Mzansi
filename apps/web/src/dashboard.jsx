import React, { useEffect, useState } from 'react'
import { ArrowLeft, ArrowRight, CircleUserRound, Store } from 'lucide-react'
import { nextPage, request } from './api'
import { useSession } from './session'

export function SummaryCards({ cards }) {
  return <div className="dashboard-stats">{cards.map(([label, value]) => <div key={label}>
    <span>{label}</span><strong>{value ?? '—'}</strong>
  </div>)}</div>
}

export function AdminDashboard() {
  const { session, save, authenticated } = useSession('mzansi-staff-session')
  const [summary, setSummary] = useState(null)
  const [page, setPage] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [revision, setRevision] = useState(0)

  useEffect(() => {
    if (!session?.user.is_staff) return
    const controller = new AbortController()
    Promise.all([
      authenticated('/directory/dashboard/admin/', { signal: controller.signal }),
      authenticated('/directory/dashboard/admin/reviews/', { signal: controller.signal }),
    ]).then(([stats, reviews]) => {
      if (controller.signal.aborted) return
      setSummary(stats); setPage(reviews)
    }).catch(failure => {
      if (!controller.signal.aborted) setError(failure.message)
    })
    return () => controller.abort()
  }, [authenticated, session?.user.id, session?.user.is_staff, revision])

  async function signIn(event) {
    event.preventDefault()
    const body = Object.fromEntries(new FormData(event.currentTarget))
    setBusy(true); setError('')
    try {
      const auth = await request('/auth/login/', { method: 'POST', body })
      if (!auth.user.is_staff) throw new Error('Use your Django staff account to open this dashboard.')
      save(auth)
    } catch (failure) { setError(failure.message) } finally { setBusy(false) }
  }

  async function signOut() {
    try {
      await authenticated('/auth/logout/', { method: 'POST', body: { refresh: session.refresh } })
    } finally {
      save(null); setPage(null); setSummary(null); setError(''); setNotice('')
    }
  }

  return <main className="container main">
    <div className="dashboard-heading">
      <a className="text-link" href="/"><ArrowLeft size={17}/> Back to Mzansi</a>
      {session?.user.is_staff && <button className="button outline" onClick={() => signOut().catch(() => {})}>Sign out</button>}
    </div>
    <section className="inner-page">
      <h1>Admin dashboard</h1>
      {!session?.user.is_staff ? <form className="staff-form" onSubmit={signIn}>
        <h2>Staff sign-in</h2><p>Use your existing Django admin email and password.</p>
        <label>Email<input name="email" type="email" required autoComplete="username"/></label>
        <label>Password<input name="password" type="password" required autoComplete="current-password"/></label>
        <button className="button dark" disabled={busy}><CircleUserRound size={17}/> Sign in</button>
      </form> : <>
        <SummaryCards cards={[
          ['Awaiting review', summary?.submitted], ['Live directory stores', summary?.live], ['Active categories', summary?.categories],
        ]}/>
        <div className="dashboard-heading"><h2>Business review queue</h2>
          <button className="button outline" disabled={busy} onClick={() => { setError(''); setRevision(value => value + 1) }}>Refresh</button>
        </div>
        {!page && !error && <p role="status">Loading review queue…</p>}
        {page?.results.length === 0 && <div className="empty"><Store size={23}/><p>No businesses are awaiting review.</p></div>}
        {page?.results.map(store => <article className="owner-row review-row" key={store.id}>
          <div><h3>{store.name}</h3><p>{[store.vendor_name, store.city, store.province].filter(Boolean).join(' · ')}</p>
            <p>{store.short_description || store.description}</p>
            <p>{store.vendor_ready ? 'Vendor verified' : 'Vendor activation and verification required'}</p>
          </div>
          <div className="workspace-actions">
            <a className="text-link" href={store.admin_url}>Open in Django admin <ArrowRight size={16}/></a>
            <button className="button dark" disabled={busy || !store.vendor_ready} onClick={async () => {
              setBusy(true); setError(''); setNotice('')
              try {
                await authenticated('/directory/dashboard/admin/reviews/' + store.id + '/publish/', { method: 'POST' })
                setNotice(store.name + ' is live in the directory.')
                setRevision(value => value + 1)
              } catch (failure) { setError(failure.message) } finally { setBusy(false) }
            }}>Publish</button>
          </div>
        </article>)}
        {page?.next && <button className="button outline" disabled={busy} onClick={async () => {
          setBusy(true); setError('')
          try {
            const next = await authenticated(nextPage(page.next))
            setPage({ ...next, results: [...page.results, ...next.results] })
          } catch (failure) { setError(failure.message) } finally { setBusy(false) }
        }}>Load more</button>}
      </>}
      {error && <p className="notice" role="alert">{error}</p>}
      {notice && <p className="notice" role="status">{notice}</p>}
    </section>
  </main>
}

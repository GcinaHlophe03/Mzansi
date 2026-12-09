import { PublicHours } from './hours'
import React, { useEffect, useRef, useState } from 'react'
import { ArrowLeft, ArrowRight, CircleUserRound, Store } from 'lucide-react'
import { nextPage, request } from './api'
import { useSession } from './session'
import { ActivityPanel } from './activity'
import { StaffReports } from './reports'
import { StaffPeoplePanel } from './staff-people'
import { StaffSupportPanel } from './support'
import { PromotionEditor } from './promotions'
import { FeaturedPlacement } from './featured'

export function SummaryCards({ cards }) {
  return <div className="dashboard-stats">{cards.map(([label, value]) => <div key={label}>
    <span>{label}</span><strong>{value ?? '—'}</strong>
  </div>)}</div>
}

export function AdminDashboard() {
  const { session, save, authenticated } = useSession('mzansi-staff-session')
  const [showPeople, setShowPeople] = useState(false)
  const [showSupport, setShowSupport] = useState(false)
  const [showPromotions, setShowPromotions] = useState(false)
  const [showFeatured, setShowFeatured] = useState(false)
  const [summary, setSummary] = useState(null)
  const [page, setPage] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [revision, setRevision] = useState(0)
  const [queueState, setQueueState] = useState('SUBMITTED')
  const [application, setApplication] = useState(null)
  const [decision, setDecision] = useState('APPROVED')
  const [note, setNote] = useState('')
  const applicationPanel = useRef(null)
  const applicationId = application?.id
  useEffect(() => {
    if (applicationId) applicationPanel.current?.focus()
  }, [applicationId])

  const [promoPage, setPromoPage] = useState(null)
  const [promoError, setPromoError] = useState('')
  const [promoMore, setPromoMore] = useState(false)
  const [promoRevision, setPromoRevision] = useState(0)
  const promoPath = '/directory/dashboard/admin/promotions/'
  useEffect(() => {
    if (!showPromotions || !session?.user.is_staff) return
    const controller = new AbortController()
    authenticated(promoPath, { signal: controller.signal }).then(result => {
      if (!controller.signal.aborted) setPromoPage(result)
    }).catch(failure => { if (!controller.signal.aborted) setPromoError(failure.message) })
    return () => controller.abort()
  }, [authenticated, showPromotions, session?.user.id, session?.user.is_staff, promoRevision])
  async function loadMorePromos() {
    if (!promoPage?.next || promoMore) return
    setPromoMore(true)
    try {
      const next = await authenticated(nextPage(promoPage.next))
      setPromoPage({ ...next, results: [...promoPage.results, ...next.results] })
    } catch (failure) { setPromoError(failure.message) } finally { setPromoMore(false) }
  }

  async function openApplication(id) {
    setBusy(true); setError('')
    try {
      setApplication(await authenticated('/directory/dashboard/admin/reviews/' + id + '/'))
      setDecision('APPROVED'); setNote('')
    } catch (failure) { setError(failure.message) } finally { setBusy(false) }
  }

  async function saveDecision(event) {
    event.preventDefault()
    setBusy(true); setError(''); setNotice('')
    try {
      setApplication(await authenticated('/directory/dashboard/admin/reviews/' + application.id + '/decision/', {
        method: 'POST', body: { decision, note },
      }))
      setNotice(decision === 'APPROVED' ? 'Business approved and published in the directory.' : 'Decision saved. The owner can see your note.')
      setRevision(value => value + 1)
    } catch (failure) { setError(failure.message) } finally { setBusy(false) }
  }

  useEffect(() => {
    if (!session?.user.is_staff) return
    const controller = new AbortController()
    Promise.all([
      authenticated('/directory/dashboard/admin/', { signal: controller.signal }),
      authenticated('/directory/dashboard/admin/reviews/?state=' + queueState, { signal: controller.signal }),
    ]).then(([stats, reviews]) => {
      if (controller.signal.aborted) return
      setSummary(stats); setPage(reviews)
    }).catch(failure => {
      if (!controller.signal.aborted) setError(failure.message)
    })
    return () => controller.abort()
  }, [authenticated, session?.user.id, session?.user.is_staff, revision, queueState])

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
      save(null); setShowPromotions(false); setPromoPage(null); setPromoError(''); setApplication(null); setPage(null); setSummary(null); setError(''); setNotice('')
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
          ['Businesses', summary?.businesses], ['Items and services', summary?.listings],
        ]}/>
        <ActivityPanel client={authenticated} admin/>
        <div className="dashboard-heading"><h2>Business applications</h2>
          <div className="workspace-actions">
            <label>Review status <select value={queueState} onChange={event => {
              setQueueState(event.target.value); setPage(null); setApplication(null); setError('')
            }}>
              <option value="SUBMITTED">Awaiting review</option><option value="CHANGES">Changes requested</option>
              <option value="APPROVED">Approved</option><option value="REJECTED">Rejected</option>
            </select></label>
            <button className="button outline" disabled={busy} onClick={() => { setError(''); setRevision(value => value + 1) }}>Refresh</button>
          </div>
        </div>
        {!page && !error && <p role="status">Loading applications…</p>}
        {page?.results.length === 0 && <div className="empty"><Store size={23}/><p>No applications in this view.</p></div>}
        {page?.results.map(store => <article className="owner-row review-row" key={store.id}>
          <div><h3>{store.name}</h3><p>{[store.vendor_name, store.city, store.province].filter(Boolean).join(' · ')}</p>
            <p>{store.short_description || store.description}</p>
          </div>
          <button className="button outline" disabled={busy} onClick={() => openApplication(store.id)}>
            View application <ArrowRight size={16}/>
          </button>
        </article>)}
        {application && <section className="business-editor staff-application" tabIndex={-1} ref={applicationPanel} aria-label="Application details">
          <div className="dashboard-heading"><h2>{application.name}</h2>
            <button className="text-link" disabled={busy} onClick={() => setApplication(null)}>Close application</button>
          </div>
          <dl>
            <dt>Legal business name</dt><dd>{application.vendor_name}</dd>
            <dt>Business type</dt><dd>{application.business_type}</dd>
            <dt>Registration number</dt><dd>{application.registration_number || 'Not provided'}</dd>
            <dt>Category</dt><dd>{application.category_name || 'Not provided'}</dd>
            <dt>Location</dt><dd>{[application.city, application.province].filter(Boolean).join(', ') || 'Not provided'}</dd>
            <dt>Contact</dt><dd>{[application.support_email, application.support_phone].filter(Boolean).join(' · ') || 'Not provided'}</dd>
            {application.whatsapp_number && <><dt>WhatsApp</dt><dd>{application.whatsapp_number}</dd></>}
            <dt>Website</dt><dd>{application.website_url || 'Not provided'}</dd>
            <dt>Business description</dt><dd>{application.description || 'Not provided'}</dd>
          </dl>
          <PublicHours page={{ data: { hours: application.hours || [] } }}/>
          <div className="review-photos">
            {application.logo && <img src={application.logo} alt="Submitted business logo"/>}
            {application.banner && <img src={application.banner} alt="Submitted business cover"/>}
          </div>
          {application.can_decide && <form className="review-form" onSubmit={saveDecision}>
            <label>Decision<select value={decision} onChange={event => setDecision(event.target.value)}>
              <option value="APPROVED">Approve and publish</option><option value="CHANGES">Request changes</option>
              <option value="REJECTED">Reject listing</option>
            </select></label>
            <label>Note to owner<textarea value={note} onChange={event => setNote(event.target.value)}
              required={decision !== 'APPROVED'} maxLength={1000} rows={3}/></label>
            <button className="button dark" disabled={busy}>Save decision</button>
          </form>}
          {application.reviews.length > 0 && <div className="review-history"><h3>Review history</h3>
            {application.reviews.map((entry, index) => <div key={entry.created_at + index}>
              <strong>{{ APPROVED: 'Approved', CHANGES: 'Changes requested', REJECTED: 'Rejected' }[entry.decision]}</strong>
              <time dateTime={entry.created_at}>{new Date(entry.created_at).toLocaleDateString('en-ZA')}</time>
              {entry.note && <p>{entry.note}</p>}
            </div>)}
          </div>}
        </section>}
        {page?.next && <button className="button outline" disabled={busy} onClick={async () => {
          setBusy(true); setError('')
          try {
            const next = await authenticated(nextPage(page.next))
            setPage({ ...next, results: [...page.results, ...next.results] })
          } catch (failure) { setError(failure.message) } finally { setBusy(false) }
        }}>Load more</button>}
        <div className="dashboard-heading staff-people-heading"><h2>User accounts</h2>
          <button className="button outline" aria-expanded={showPeople} onClick={() => setShowPeople(value => !value)}>{showPeople ? 'Hide accounts' : 'View accounts'}</button>
        </div>
        {showPeople && <StaffPeoplePanel key={session.user.id} client={authenticated}/>}
        <div className="dashboard-heading staff-people-heading"><h2>Business support</h2>
          <button className="button outline" aria-expanded={showSupport} onClick={() => setShowSupport(value => !value)}>{showSupport ? 'Hide support inbox' : 'View support inbox'}</button>
        </div>
        {showSupport && <StaffSupportPanel key={session.user.id} client={authenticated}/>}
        <div className="dashboard-heading staff-people-heading"><h2>Promotion placement</h2>
          <button className="button outline" aria-expanded={showPromotions} onClick={() => setShowPromotions(value => !value)}>{showPromotions ? 'Hide promotions' : 'Manage promotions'}</button>
        </div>
        {showPromotions && <PromotionEditor key={session.user.id} staff path={promoPath} client={authenticated}
          page={{ data: promoPage, error: promoError, more: promoMore, loadMore: loadMorePromos, retry: () => { setPromoError(''); setPromoRevision(value => value + 1) } }}/>}
        <div className="dashboard-heading staff-people-heading"><h2>Premium businesses</h2>
          <button className="button outline" aria-expanded={showFeatured} onClick={() => setShowFeatured(value => !value)}>{showFeatured ? 'Hide placement' : 'Arrange premium businesses'}</button>
        </div>
        {showFeatured && <FeaturedPlacement key={session.user.id} client={authenticated}/>}
        <StaffReports key={session.user.id} client={authenticated}/>
      </>}
      {error && <p className="notice" role="alert">{error}</p>}
      {notice && <p className="notice" role="status">{notice}</p>}
    </section>
  </main>
}

import { DashboardTitle } from './workspace'
import { TransferQueue } from './eft'
import { Landmark } from 'lucide-react'
import React, { useEffect, useRef, useState } from 'react'
import { ArrowLeft, ArrowRight, BarChart3, CircleUserRound, ClipboardList, Flag, Megaphone, MessageCircle, Star, Store, Users, Wallet } from 'lucide-react'
import { request } from './api'
import { useSession } from './session'
import { usePage } from './use-page'
import { PublicHours } from './hours'
import { ActivityPanel } from './activity'
import { StaffReports } from './reports'
import { StaffPeoplePanel } from './staff-people'
import { StaffSupportPanel } from './support'
import { PromotionEditor } from './promotions'
import { FeaturedPlacement } from './featured'
import { SubscriptionLedger } from './subscription-ledger'

const adminPath = '/directory/dashboard/admin/'
const sections = [
  ['applications', 'Business applications', ClipboardList],
  ['overview', 'Overview', BarChart3],
  ['eft', 'EFT approvals', Landmark],
  ['finance', 'Subscription finances', Wallet],
  ['accounts', 'User accounts', Users],
  ['support', 'Business support', MessageCircle],
  ['promotions', 'Homepage promotions', Megaphone],
  ['premium', 'Premium placement', Star],
  ['reports', 'Listing reports', Flag],
]

function currentSection() {
  const hash = window.location.hash.slice(1)
  return sections.some(([id]) => id === hash) ? hash : 'applications'
}

export function SummaryCards({ cards }) {
  return <div className="dashboard-stats">{cards.map(([label, value]) => <div key={label}>
    <span>{label}</span><strong>{value ?? <i className="skeleton" aria-label="Loading"/>}</strong>
  </div>)}</div>
}

export function AdminDashboard() {
  const { session, save, authenticated } = useSession('mzansi-staff-session')
  const [section, setSection] = useState(currentSection)
  const [authError, setAuthError] = useState('')
  const [busy, setBusy] = useState(false)
  const content = useRef(null)

  useEffect(() => {
    const navigate = () => setSection(currentSection())
    window.addEventListener('hashchange', navigate)
    return () => window.removeEventListener('hashchange', navigate)
  }, [])

  useEffect(() => {
    if (window.location.hash) content.current?.focus({ preventScroll: true })
  }, [section, session?.user.id])

  async function signIn(event) {
    event.preventDefault()
    const body = Object.fromEntries(new FormData(event.currentTarget))
    setBusy(true)
    setAuthError('')
    try {
      const auth = await request('/auth/login/', { method: 'POST', body })
      if (!auth.user.is_staff) throw new Error('Use your Django staff account to open this dashboard.')
      save(auth)
    } catch (failure) { setAuthError(failure.message) } finally { setBusy(false) }
  }

  async function signOut() {
    setBusy(true)
    try {
      await authenticated('/auth/logout/', { method: 'POST', body: { refresh: session.refresh } })
    } finally {
      save(null)
      setBusy(false)
      setAuthError('')
    }
  }

  return <main className="container main">
    <div className="dashboard-heading">
      <a className="text-link" href="/"><ArrowLeft size={17}/> Back to Mzansi</a>
      {session?.user.is_staff && <button className="button outline" disabled={busy} onClick={() => signOut().catch(() => {})}>Sign out</button>}
    </div>
    <section className="inner-page workspace-page">
      <DashboardTitle admin/>
      {session?.user.is_staff ? <div className="staff-layout">
        <label className="section-picker">Admin section
          <select value={section} onChange={e => { window.location.hash = e.target.value }}>
            {sections.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
          </select>
        </label>
        <nav className="staff-sidebar" aria-label="Admin navigation">
          {sections.map(([id, label, Icon]) => <a key={id} href={'#' + id} aria-current={section === id ? 'page' : undefined}>
            <Icon size={18} aria-hidden="true"/> {label}
          </a>)}
        </nav>
        <section className="staff-content" ref={content} tabIndex={-1} aria-label={sections.find(([id]) => id === section)[1]}>
          <StaffSection key={session.user.id + ':' + section} section={section} client={authenticated}/>
        </section>
      </div> : <form className="staff-form" onSubmit={signIn}>
        <h2>Staff sign-in</h2><p>Use your existing Django admin email and password.</p>
        <label>Email<input name="email" type="email" required autoComplete="username"/></label>
        <label>Password<input name="password" type="password" required autoComplete="current-password"/></label>
        <button className="button dark" disabled={busy}><CircleUserRound size={17}/> Sign in</button>
        {authError && <p className="notice" role="alert">{authError}</p>}
      </form>}
    </section>
  </main>
}

function StaffSection({ section, client }) {
  switch (section) {
    case 'eft': return <TransferQueue client={client}/>
    case 'finance': return <SubscriptionLedger client={client}/>
    case 'overview': return <AdminOverview client={client}/>
    case 'accounts': return <><h2>User accounts</h2><StaffPeoplePanel client={client}/></>
    case 'support': return <><h2>Business support</h2><StaffSupportPanel client={client}/></>
    case 'promotions': return <AdminPromotions client={client}/>
    case 'premium': return <FeaturedPlacement client={client}/>
    case 'reports': return <StaffReports client={client}/>
    default: return <Applications client={client}/>
  }
}

function AdminOverview({ client }) {
  const overview = usePage(adminPath, client)
  const summary = overview.data
  return <>
    <div className="dashboard-heading staff-section-heading"><h2>Overview</h2><a className="text-link" href="#applications">Open application queue <ArrowRight size={17}/></a></div>
    {overview.error && <p className="notice" role="alert">Overview totals could not load. {overview.error} <button className="text-link" onClick={overview.retry}>Try again</button></p>}
    <SummaryCards cards={[
      ['Awaiting review', summary?.submitted], ['Live directory stores', summary?.live], ['Active categories', summary?.categories],
      ['Businesses', summary?.businesses], ['Items and services', summary?.listings],
    ]}/>
    <ActivityPanel client={client} admin/>
  </>
}

function AdminPromotions({ client }) {
  const path = adminPath + 'promotions/'
  const page = usePage(path, client)
  return <PromotionEditor staff path={path} page={page} client={client}/>
}

const queueFilters = {
  SUBMITTED: 'Awaiting review',
  ALL: 'All submitted applications',
  CHANGES: 'Changes requested',
  APPROVED: 'Approved',
  REJECTED: 'Declined',
}

function Applications({ client }) {
  const [filter, setFilter] = useState('SUBMITTED')
  const queue = usePage(adminPath + 'reviews/?state=' + filter, client)
  const [application, setApplication] = useState(null)
  const [decision, setDecision] = useState('APPROVED')
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const applicationPanel = useRef(null)
  const applicationId = application?.id
  useEffect(() => {
    if (applicationId) applicationPanel.current?.focus()
  }, [applicationId])

  async function openApplication(id) {
    setBusy(true); setError(''); setNotice('')
    try {
      setApplication(await client(adminPath + 'reviews/' + id + '/'))
      setDecision('APPROVED'); setNote('')
    } catch (failure) { setError(failure.message) } finally { setBusy(false) }
  }

  async function saveDecision(event) {
    event.preventDefault()
    setBusy(true); setError(''); setNotice('')
    try {
      setApplication(await client(adminPath + 'reviews/' + application.id + '/decision/', {
        method: 'POST', body: { decision, note },
      }))
      setNotice(decision === 'APPROVED' ? 'Business approved and published in the directory.' : 'Decision saved. The owner can see your note.')
      queue.retry()
    } catch (failure) { setError(failure.message) } finally { setBusy(false) }
  }

  const page = queue.data
  const empty = filter === 'SUBMITTED'
    ? 'No applications are awaiting review. Saved drafts appear here after the business owner submits them.'
    : 'No applications match this review status.'
  return <>
    <div className="dashboard-heading staff-section-heading"><h2>Business applications</h2>
      <div className="workspace-actions">
        <label>Review status <select value={filter} disabled={busy || queue.more} onChange={event => {
          setFilter(event.target.value); setApplication(null); setError(''); setNotice('')
        }}>
          {Object.entries(queueFilters).map(([value, label]) => <option value={value} key={value}>{label}</option>)}
        </select></label>
        <button className="button outline" disabled={busy || queue.more} onClick={queue.retry}>Refresh applications</button>
      </div>
    </div>
    {queue.error && <p className="notice" role="alert">Applications could not load. {
      queue.errorStatus === 403 ? 'Your staff account needs permission to view stores.' : queue.error
    } <button className="text-link" onClick={queue.retry}>Retry applications</button></p>}
    {error && <p className="notice" role="alert">{error}</p>}
    {notice && <p className="notice" role="status">{notice}</p>}
    {!page && !queue.error && <p role="status" className="loading-line">Loading applications…</p>}
    {page?.count > 0 && <p className="staff-queue-count">{page.count} {page.count === 1 ? 'application' : 'applications'}</p>}
    {page?.results.length === 0 && <div className="empty"><Store size={23}/><p>{empty}</p></div>}
    {page?.results.map(store => <article className="owner-row review-row" key={store.id}>
      <div><h3>{store.name}</h3><p>{[store.vendor_name, store.city, store.province].filter(Boolean).join(' · ')}</p>
        {store.directory_submitted_at && <p>Submitted {new Date(store.directory_submitted_at).toLocaleDateString('en-ZA')}</p>}
        {filter === 'ALL' && <p>{queueFilters[store.directory_review_state] || queueFilters.SUBMITTED}</p>}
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
        <dt>Permission to register</dt><dd>{application.directory_authorized_at
          ? 'Confirmed ' + new Date(application.directory_authorized_at).toLocaleDateString('en-ZA')
          : 'No confirmation recorded'}</dd>
        <dt>Business type</dt><dd>{application.business_type}</dd>
        <dt>Registration number</dt><dd>{application.registration_number || 'Not provided'}</dd>
        <dt>Category</dt><dd>{application.category_name || 'Not provided'}</dd>
        <dt>Location</dt><dd>{[application.street_address, application.city, application.province].filter(Boolean).join(', ') || 'Not provided'}</dd>
        <dt>Contact</dt><dd>{[application.support_email, application.support_phone].filter(Boolean).join(' · ') || 'Not provided'}</dd>
        {application.whatsapp_number && <><dt>WhatsApp</dt><dd>{application.whatsapp_number}</dd></>}
        <dt>Website</dt><dd>{application.website_url || 'Not provided'}</dd>
        <dt>Business description</dt><dd>{application.description || 'Not provided'}</dd>
      </dl>
      <PublicHours page={{ data: { hours: application.hours || [] } }}/>
      {application.verification_documents?.length > 0 && <div className="review-history">
        <h3>Private verification documents</h3>
        {application.verification_documents.map(document => <div key={document.id}>
          <strong>{document.document_type_display}</strong><p>{document.status.toLowerCase().replaceAll('_', ' ')}</p>
          <button type="button" className="text-link" disabled={busy} onClick={async () => {
            setError('')
            try {
              const { url } = await client(adminPath + 'reviews/' + application.id + '/documents/' + document.id + '/')
              window.location.assign(url)
            } catch (failure) { setError(failure.message) }
          }}>Download document</button>
        </div>)}
      </div>}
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
      {application.reviews?.length > 0 && <div className="review-history"><h3>Review history</h3>
        {application.reviews.map((entry, index) => <div key={entry.created_at + index}>
          <strong>{{ APPROVED: 'Approved', CHANGES: 'Changes requested', REJECTED: 'Rejected' }[entry.decision]}</strong>
          <time dateTime={entry.created_at}>{new Date(entry.created_at).toLocaleDateString('en-ZA')}</time>
          {entry.note && <p>{entry.note}</p>}
        </div>)}
      </div>}
    </section>}
    {page?.next && <button className="button outline" disabled={busy || queue.more} onClick={queue.loadMore}>Load more applications</button>}
  </>
}

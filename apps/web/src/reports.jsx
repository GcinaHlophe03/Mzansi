import React, { useEffect, useState } from 'react'
import { nextPage } from './api'

const statuses = { OPEN: 'Open', UNDER_REVIEW: 'Under review', RESOLVED: 'Resolved', DISMISSED: 'Dismissed' }
const reasons = {
  MISLEADING: 'Misleading information', FRAUD: 'Suspected fraud', HARASSMENT: 'Harassment',
  COUNTERFEIT: 'Counterfeit goods', PROHIBITED: 'Prohibited goods or services', SPAM: 'Spam', OTHER: 'Other',
}
const reportsPath = '/directory/dashboard/admin/reports/'

export function BusinessReport({ slug, client, signIn }) {
  const [open, setOpen] = useState(false)
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [sent, setSent] = useState(false)

  async function submit(event) {
    event.preventDefault()
    const body = Object.fromEntries(new FormData(event.currentTarget))
    setBusy(true)
    setError('')
    try {
      await client('/directory/stores/' + encodeURIComponent(slug) + '/report/', { method: 'POST', body })
      setSent(true)
    } catch (failure) {
      setError(failure.message)
    } finally {
      setBusy(false)
    }
  }

  if (!client) return <button className="text-link" onClick={signIn}>Sign in to report this business</button>
  if (sent) return <p className="notice" role="status">Your report is with the Mzansi moderation team.</p>
  return <div className="business-report">
    <button className="text-link" disabled={busy} aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Cancel report' : 'Report this business'}</button>
    {open && <form className="review-form" onSubmit={submit}>
      <label>Reason<select name="reason" value={reason} required onChange={event => setReason(event.target.value)}>
        <option value="">Choose a reason</option>
        {Object.entries(reasons).map(([value, label]) => <option value={value} key={value}>{label}</option>)}
      </select></label>
      <label>Details for moderators<textarea name="description" rows={4} maxLength={2000} required={reason === 'OTHER'}/></label>
      <p>Include what happened or what appears wrong. Leave out passwords and payment details.</p>
      {error && <p className="notice" role="alert">{error}</p>}
      <button className="button dark" disabled={busy}>{busy ? 'Sending…' : 'Send report'}</button>
    </form>}
  </div>
}

export function StaffReports({ client }) {
  const [filter, setFilter] = useState('OPEN')
  const [page, setPage] = useState(null)
  const [revision, setRevision] = useState(0)
  const [selected, setSelected] = useState(null)
  const [decision, setDecision] = useState('INVESTIGATE')
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    client(reportsPath + '?status=' + filter, { signal: controller.signal }).then(data => {
      if (!controller.signal.aborted) setPage(data)
    }).catch(failure => {
      if (!controller.signal.aborted) setError(failure.message)
    })
    return () => controller.abort()
  }, [client, filter, revision])

  async function save(event) {
    event.preventDefault()
    const body = Object.fromEntries(new FormData(event.currentTarget))
    if (decision === 'HIDE' && !body.confirm_hide) return
    delete body.confirm_hide
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await client(reportsPath + selected.id + '/decision/', { method: 'POST', body })
      setSelected(null)
      setPage(null)
      setRevision(value => value + 1)
      setNotice(decision === 'HIDE' ? 'Listing hidden from the directory.' : 'Report decision saved.')
    } catch (failure) {
      setError(failure.message)
    } finally {
      setBusy(false)
    }
  }

  async function loadMore() {
    setBusy(true)
    setError('')
    try {
      const next = await client(nextPage(page.next))
      setPage({ ...next, results: [...page.results, ...next.results] })
    } catch (failure) {
      setError(failure.message)
    } finally {
      setBusy(false)
    }
  }

  return <section aria-labelledby="listing-reports">
    <div className="dashboard-heading"><h2 id="listing-reports">Listing reports</h2>
      <div className="workspace-actions">
        <label>Report status<select value={filter} disabled={busy} onChange={event => {
          setPage(null); setSelected(null); setError(''); setNotice(''); setFilter(event.target.value)
        }}>{Object.entries(statuses).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
        <button className="button outline" disabled={busy} onClick={() => { setError(''); setSelected(null); setRevision(value => value + 1) }}>Refresh reports</button>
      </div>
    </div>
    {notice && <p className="notice" role="status">{notice}</p>}
    {error && !selected && <p className="notice" role="alert">{error}</p>}
    {!page && !error && <p role="status" className="loading-line">Loading listing reports…</p>}
    {page?.results.length === 0 && <p>No reports with this status.</p>}
    {page?.results.map(report => <article className="owner-row review-row" key={report.id}>
      <div><h3>{report.store_name || 'Business listing'}</h3><p>{report.reason_label} · {new Date(report.created_at).toLocaleDateString('en-ZA')}</p></div>
      <button className="button outline" disabled={busy} aria-expanded={selected?.id === report.id} onClick={() => {
        setSelected(report); setDecision(report.status === 'OPEN' ? 'INVESTIGATE' : 'RESOLVE'); setError(''); setNotice('')
      }}>View report</button>
    </article>)}
    {page?.next && <button className="button outline" disabled={busy} onClick={loadMore}>Load more reports</button>}
    {selected && <section className="application-panel" key={selected.id}>
      <div className="section-heading"><h3>Report for {selected.store_name || 'business listing'}</h3>
        <button className="text-link" disabled={busy} onClick={() => { setSelected(null); setError('') }}>Close report</button>
      </div>
      <p>{selected.reason_label} · {statuses[selected.status]}</p>
      {selected.store_slug && <a className="text-link" href={'/#business/' + encodeURIComponent(selected.store_slug)}>Open public listing</a>}
      <p className="report-description">{selected.description || 'No additional details provided.'}</p>
      {selected.decision_note && <p>Decision note — {selected.decision_note}</p>}
      {['OPEN', 'UNDER_REVIEW'].includes(selected.status) && <form className="review-form" onSubmit={save}>
        <label>Report decision<select name="action" value={decision} onChange={event => setDecision(event.target.value)}>
          {selected.status === 'OPEN' && <option value="INVESTIGATE">Start review</option>}
          <option value="RESOLVE">Resolve report</option>
          <option value="DISMISS">Dismiss report</option>
          <option value="HIDE">Hide listing and resolve</option>
        </select></label>
        {decision !== 'INVESTIGATE' && <label>Internal decision note<textarea name="note" required maxLength={2000} rows={3}/></label>}
        {decision === 'HIDE' && <label className="report-confirm"><input type="checkbox" name="confirm_hide" required/> Confirm the listing should be removed from public view</label>}
        {error && <p className="notice" role="alert">{error}</p>}
        <button className="button dark" disabled={busy}>{busy ? 'Saving…' : 'Save report decision'}</button>
      </form>}
    </section>}
  </section>
}

import React, { useState } from 'react'
import { usePage } from './use-page'

const rand = new Intl.NumberFormat('en-ZA', { style: 'currency', currency: 'ZAR' })
const date = new Intl.DateTimeFormat('en-ZA', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Africa/Johannesburg' })

export function SubscriptionLedger({ client }) {
  const [month, setMonth] = useState(() => {
    const parts = new Intl.DateTimeFormat('en-ZA', {
      year: 'numeric', month: '2-digit', timeZone: 'Africa/Johannesburg',
    }).formatToParts(new Date())
    return ['year', 'month'].map(type => parts.find(part => part.type === type).value).join('-')
  })
  const [mode, setMode] = useState('live')
  const params = new URLSearchParams({ month, mode })
  const page = usePage('/directory/dashboard/admin/finance/subscriptions/?' + params, client)

  return <>
    <div className="dashboard-heading staff-section-heading">
      <h2>Subscription finances</h2>
      <button type="button" className="button outline" onClick={page.retry}>Refresh</button>
    </div>
    <div className="workspace-actions ledger-filters">
      <label>Month<input type="month" value={month} onChange={event => { if (event.target.value) setMonth(event.target.value) }}/></label>
      <label>Payment mode<select value={mode} onChange={event => setMode(event.target.value)}>
        <option value="live">Live payments</option><option value="sandbox">Sandbox test payments</option>
      </select></label>
    </div>
    <p>Confirmed subscription charges in South African time. Gross amounts are before fees, refunds, and payout adjustments.</p>
    {mode === 'sandbox' && <p className="notice">These are test payments.</p>}
    {page.error && <p role="alert" className="notice">{page.error} <button className="text-link" onClick={page.retry}>Try again</button></p>}
    {!page.data && !page.error && <p role="status" className="loading-line">Loading subscription payments…</p>}
    {page.data && <>
      <div className="dashboard-stats">
        <div><span>Gross subscription charges</span><strong>{rand.format(page.data.gross_received)}</strong></div>
        <div><span>Confirmed payments</span><strong>{page.data.count}</strong></div>
      </div>
      {page.data.results.length ? <div className="accounts-table"><table aria-label="Confirmed subscription payments">
        <thead><tr><th scope="col">Confirmed</th><th scope="col">Business</th><th scope="col">Plan</th><th scope="col">Amount</th><th scope="col">Provider</th><th scope="col">Reference</th></tr></thead>
        <tbody>{page.data.results.map(row => <tr key={row.id}>
          <td>{date.format(new Date(row.received_at))}</td><td>{row.business}</td><td>{row.plan}</td><td>{rand.format(row.amount)}</td><td>{row.provider}</td><td>{row.payment_reference}</td>
        </tr>)}</tbody>
      </table></div> : <p>No confirmed subscription payments for this month.</p>}
      {page.data.next && <button className="button outline load-more" onClick={page.loadMore} disabled={page.more}>More payments</button>}
    </>}
  </>
}

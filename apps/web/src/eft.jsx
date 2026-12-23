import React, { useState } from 'react'
import { Landmark, Copy, CheckCircle2 } from 'lucide-react'
import { usePage } from './use-page'

export function Method({ options, card, choose }) {
  if (!options?.eft_enabled) return null
  return options.card_enabled ? <label>Payment method
    <select value={card ? 'card' : 'eft'} onChange={e => choose(e.target.value === 'card')}>
      <option value="eft">Bank transfer (EFT) · One month</option>
      <option value="card">Hosted checkout · Automatic renewal</option>
    </select>
  </label> : <strong><Landmark size={16}/> Bank transfer (EFT)</strong>
}

export function Instructions({ transfer, plan }) {
  const [copy, setCopy] = useState('')
  const bank = transfer.recipient
  return <section className="bank-panel">
    <h3>{plan}</h3>
    {bank ? <>
      <p>Transfer <b>R{transfer.amount}</b> in your banking app. Use this exact beneficiary reference so we can match your payment.</p>
      <button type="button" className="reference" onClick={async () => {
        try { await navigator.clipboard.writeText(transfer.reference); setCopy('Reference copied') }
        catch { setCopy('Select and copy the reference manually.') }
      }}><b>{transfer.reference}</b> <Copy size={16}/> Copy</button>
      <div aria-live="polite">{copy}</div>
      <dl>{[['Bank',bank.bank_name],['Account holder',bank.account_holder],['Account number',bank.account_number],
        ['Branch code',bank.branch_code],['Account type',bank.account_type]].map(([k,v]) =>
        <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      <p>Already paid? Please wait for staff to confirm the deposit. Only pay once. We never ask for a PIN, OTP, card number or proof of payment.</p>
    </> : <p>Payment instructions have changed. Contact support with reference {transfer.reference} before paying.</p>}
  </section>
}

const path = '/directory/dashboard/admin/eft/'
export function TransferQueue({ client }) {
  const page = usePage(path, client)
  const [message, setMessage] = useState('')
  return <>
    <div className="dashboard-heading"><h2>EFT approvals</h2><button className="button outline" onClick={page.retry}>Refresh</button></div>
    <p>Check the cleared credit in Mzansi’s bank account. Approval activates one month of access. Never approve from a screenshot.</p>
    {message && <p className="notice" role="status"><CheckCircle2 size={16}/> {message}</p>}
    {page.error && <p role="alert" className="notice">{page.errorStatus === 403 ? 'Ask an administrator for the Reconcile manual EFT payments permission.' : page.error}</p>}
    {!page.error && !page.data && <p role="status" className="loading-line">Loading transfers…</p>}
    {page.data?.eft_enabled === false && <p className="notice">EFT is off. Complete the receiving account details in Render to enable transfers.</p>}
    {page.data?.eft_enabled && <p><strong>Live EFT enabled</strong> · Transfers use real funds, even while card checkout is in test mode.</p>}
    {page.data?.count === 0 && <div className="empty"><Landmark/><h3>No transfers awaiting review</h3></div>}
    {page.data?.results.map(item => <Review key={item.id} item={item} client={client} done={msg => {
      setMessage(msg); page.retry()
    }}/>)}
    {page.data?.next && <button className="button outline" disabled={page.more} onClick={page.loadMore}>Load more</button>}
  </>
}

function Review({ item, client, done }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function decide(e) {
    e.preventDefault()
    const body = Object.fromEntries(new FormData(e.currentTarget))
    body.action = e.nativeEvent.submitter?.value
    const approve = body.action === 'APPROVE'
    if (busy || !body.action) return
    if (!approve) { delete body.amount; delete body.bank_id }
    if (!window.confirm(approve ? 'Confirm the cleared R' + item.amount + ' deposit for ' + item.business + '?' :
      'Close this unpaid request? Confirm no deposit has cleared and the owner knows to stop payment.')) return
    setBusy(true); setError('')
    try {
      await client(path + item.id + '/', {method:'POST', body})
      done(item.business + (approve ? ' · Payment confirmed' : ' · Request declined'))
    } catch (err) { setError(err.message); setBusy(false) }
  }
  return <details className="bank-panel">
    <summary>{item.business} · R{item.amount} · {item.eft_reference}</summary>
    <p>{item.plan} · Requested {new Date(item.created_at).toLocaleDateString('en-ZA')}</p>
    <form className="bank-form" onSubmit={decide}>
      <label>Beneficiary reference<input required name="reference" autoComplete="off"/></label>
      <label>Cleared amount (ZAR)<input name="amount" type="number" min="0.01" step="0.01"/></label>
      <label>Unique bank transaction ID<input name="bank_id" maxLength={80} autoComplete="off"/></label>
      {error && <p role="alert">{error}</p>}
      <div className="workspace-actions"><button className="button dark" value="APPROVE" disabled={busy}>Confirm deposit</button>
        <button className="button outline" value="REJECT" disabled={busy}>Decline unpaid request</button></div>
    </form>
  </details>
}

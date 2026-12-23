import { Instructions, Method } from './eft'
import React, { useState } from 'react'

const labels = { FREE: 'Free plan', PENDING: 'Awaiting payment confirmation', ACTIVE: 'Monthly membership active',
  CANCELLED: 'Automatic renewal cancelled', EXPIRED: 'Paid period ended' }

export const billingAvailabilityMessages = {
  LIVE_BILLING_EXISTS: 'Contact support to reconcile your existing live payment before starting another.',
  BUSINESS_BILLING_DISABLED: 'Business billing is disabled on the server.',
  PAYSTACK_MODE_MISMATCH: 'Payment mode and Paystack key do not match. Contact support.',
  PAYFAST_DISABLED: 'Payfast is disabled on the server.',
  PAYFAST_CONFIGURATION_INCOMPLETE: 'The server is missing Payfast settings. Contact Mzansi support.',
  NO_ELIGIBLE_PLANS: 'The server has no eligible paid plans for checkout. Contact Mzansi support.',
  APPLICATION_REQUIRED: 'Submit your business application before starting a paid plan.',
}

export function openCheckout(checkout) {
  const action = new URL(checkout.url)
  if (checkout.method === "GET" && action.origin === "https://checkout.paystack.com" && !action.username && !action.password) {
    window.location.assign(action.href)
    return
  }
  if (checkout.method !== 'POST' || action.protocol !== 'https:' ||
      !['www.payfast.co.za', 'sandbox.payfast.co.za'].includes(action.host) ||
      action.pathname !== '/eng/process') {
    throw new Error('The payment page is unavailable.')
  }
  const form = document.createElement('form')
  form.method = 'POST'
  form.action = action.href
  for (const [name, value] of Object.entries(checkout.fields)) {
    const field = document.createElement('input')
    Object.assign(field, { type: 'hidden', name, value })
    form.append(field)
  }
  document.body.append(form)
  form.submit()
}

export function BusinessBilling({ store, page, client, close }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [confirmCancel, setConfirmCancel] = useState(false)
  const [selectedPlan, setSelectedPlan] = useState('')
  const data = page.data
  const [card, setCard] = useState(false)
  const eft = data?.eft_enabled && (!card || !data.card_enabled)
  const offers = data?.offers || (data?.offer ? [data.offer] : [])
  const offer = offers.find(plan => plan.code === selectedPlan) || offers[0]
  async function submit(action) {
    setBusy(true)
    setError('')
    try {
      const body = { action }
      if (action === 'CLOSE_UNPAID_PAYFAST') {
        body.pending_id = data.unpaid_payfast.id
        body.confirmed_unpaid = true
      }
      if (action === 'RESUME' || action === 'DISCARD_TEST') body.pending_id = data.pending_id
      if (action === 'ENROL' || action === 'EFT') Object.assign(body, { plan_code: offer.code, amount: offer.monthly_price })
      const result = await client('/directory/my-businesses/' + store.id + '/billing/', { method: 'POST', body })
      if (result.checkout_form) openCheckout(result.checkout_form)
      else page.retry()
    } catch (failure) {
      setError(failure.message)
    } finally {
      setBusy(false)
    }
  }
  const price = offer && new Intl.NumberFormat('en-ZA', { style: 'currency', currency: 'ZAR' }).format(offer.monthly_price)
  return <section className="business-editor">
    <div className="section-heading"><h2>Billing for {store.name}</h2>
      <button type="button" className="button outline" disabled={busy} onClick={close}>Close billing</button>
    </div>
    {page.error && <p role="alert">{page.error} <button className="text-link" onClick={page.retry}>Retry</button></p>}
    {!data && !page.error && <p role="status" className="loading-line">Loading billing…</p>}
    {data && <>
      <p><strong>{labels[data.status]}</strong>{data.active_plan && data.status !== 'FREE' && data.status !== 'PENDING' && ' · ' + data.active_plan}</p>
      {data.paid_through && <p>Paid period ends {new Date(data.paid_through).toLocaleDateString('en-ZA', {
        timeZone: 'Africa/Johannesburg', dateStyle: 'long',
      })}</p>}
      {!eft && !data.eft && data.sandbox && (offer || data.pending_id) && <p className="notice">Test mode checkout uses test payments.</p>}
      {data.unpaid_payfast && <div className="bank-panel">
        <h3>Unfinished Payfast checkout</h3>
        <p>{data.unpaid_payfast.plan} · R{data.unpaid_payfast.amount} · {data.unpaid_payfast.date}</p>
        <p>If you paid, authorised recurring billing or are unsure, contact support before paying again. Closing this request only clears it on Mzansi.</p>
        <button className="button dark" type="button" disabled={busy} onClick={() => {
          if (window.confirm('I did not pay or authorise a subscription on Payfast. Close this unfinished checkout on Mzansi?')) submit('CLOSE_UNPAID_PAYFAST')
        }}>Close unpaid Payfast checkout</button>
      </div>}
      {data.declined_reference && <p className="notice">Transfer request {data.declined_reference} was declined. If you already paid, contact support with this reference before making another payment.</p>}
      {data.eft && <Instructions transfer={data.eft} plan={data.pending_plan}/>}
      {data.manual && data.status === 'ACTIVE' && <p>Paid by EFT. Renew here when this period ends. No automatic debit.</p>}
      {!data.eft && !(data.unpaid_payfast && !data.sandbox) && data.status === 'PENDING' && <div className="review-form">
        <h3>{data.pending_plan}</h3>
        <p>If you already paid, refresh billing status before trying again.</p>
        {data.can_resume && <button type="button" className="button dark" disabled={busy}
          onClick={() => submit('RESUME')}>Resume payment on Paystack</button>}
        {data.sandbox && data.pending_id ? <button type="button" className="button outline" disabled={busy}
          onClick={() => {
            if (window.confirm('Discard this unfinished test checkout and return to plan selection?')) submit('DISCARD_TEST')
          }}>Discard test checkout and choose a plan</button>
          : !data.can_resume && <p>Contact Mzansi support if payment remains pending.</p>}
      </div>}
      {!offer && !data.unpaid_payfast && ['FREE','EXPIRED'].includes(data.status) && <p>{billingAvailabilityMessages[data.availability] || 'No paid plan is available for this business yet.'}</p>}
      {offer && <form className="review-form" onSubmit={event => { event.preventDefault(); if (confirmed) submit(eft ? 'EFT' : 'ENROL') }}>
        {offers.length > 1 && <label>Monthly plan<select value={offer.code} onChange={event => {
          setSelectedPlan(event.target.value); setConfirmed(false)
        }}>{offers.map(plan => <option key={plan.code} value={plan.code}>{plan.name}</option>)}</select></label>}
        <h3>{offer.name} · {price} per month</h3>
        {offer.description && <p>{offer.description}</p>}
        <Method options={data} card={card} choose={value => { setCard(value); setConfirmed(false) }}/>
        {eft ? <p>Pay {price} once by EFT for one month from confirmation. This is a real transfer. Renew manually after expiry.</p> : <p>Your card will be charged {price} today and monthly until you cancel renewal. You can cancel future charges here and keep access through your paid period.</p>}
        <label className="report-confirm"><input type="checkbox" required checked={confirmed}
          onChange={event => setConfirmed(event.target.checked)}/> <span>I agree to {eft ? "one month by EFT" : "monthly renewal"} and the <a href="/subscription-terms/" target="_blank" rel="noreferrer">subscription terms</a></span></label>
        <button className="button dark" disabled={busy}>{busy ? 'Starting checkout…' : eft ? 'Get EFT details' : data.sandbox ? 'Continue to test payment' : 'Continue to checkout'}</button>
      </form>}
      {data.can_cancel && <form className="review-form" onSubmit={event => { event.preventDefault(); if (confirmCancel) submit('CANCEL_RENEWAL') }}>
        <label className="report-confirm"><input type="checkbox" required checked={confirmCancel}
          onChange={event => setConfirmCancel(event.target.checked)}/> Stop future monthly charges</label>
        <button className="button outline" disabled={busy}>{busy ? 'Confirming cancellation…' : 'Cancel automatic renewal'}</button>
      </form>}
      <button type="button" className="text-link" disabled={busy} onClick={page.retry}>Refresh billing status</button>
    </>}
    {error && <p className="notice" role="alert">{error}</p>}
  </section>
}

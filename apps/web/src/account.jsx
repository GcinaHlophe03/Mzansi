import React, { useState } from 'react'

export function AccountForm({ page, client }) {
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  async function save(event) {
    event.preventDefault()
    const body = Object.fromEntries(new FormData(event.currentTarget))
    setBusy(true); setMessage(''); setError('')
    try {
      await client('/auth/me/', { method: 'PATCH', body })
      setMessage('Account details saved.')
    } catch (failure) { setError(failure.message) } finally { setBusy(false) }
  }
  if (page.error) return <p className="notice" role="alert">{page.error} <button className="text-link" onClick={page.retry}>Try again</button></p>
  if (!page.data) return <p role="status" className="loading-line">Loading account…</p>
  return <form className="staff-form" onSubmit={save}>
    <p>{page.data.email} · {page.data.email_verified ? 'Email verified' : 'Email unverified'}</p>
    <label>First name<input name="first_name" defaultValue={page.data.first_name} maxLength={150} autoComplete="given-name"/></label>
    <label>Last name<input name="last_name" defaultValue={page.data.last_name} maxLength={150} autoComplete="family-name"/></label>
    <button className="button dark" disabled={busy}>{busy ? 'Saving…' : 'Save account details'}</button>
    {message && <p role="status">{message}</p>}
    {error && <p role="alert">{error}</p>}
  </form>
}

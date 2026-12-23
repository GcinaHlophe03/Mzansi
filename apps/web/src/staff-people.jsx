import React, { useEffect, useState } from 'react'
import { nextPage } from './api'

export function StaffPeoplePanel({ client }) {
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    client('/directory/dashboard/admin/users/?' + new URLSearchParams({ search: query }), { signal: controller.signal })
      .then(data => { if (!controller.signal.aborted) setPage(data) })
      .catch(failure => { if (!controller.signal.aborted) setError(failure.message) })
    return () => controller.abort()
  }, [client, query])

  async function load() {
    setBusy(true)
    setError('')
    try {
      const next = await client(nextPage(page.next))
      setPage({ ...next, results: [...page.results, ...next.results] })
    } catch (failure) { setError(failure.message) } finally { setBusy(false) }
  }

  return <section aria-label="User accounts" className="staff-people">
    <form className="search" onSubmit={event => {
      event.preventDefault()
      const value = new FormData(event.currentTarget).get('search').trim()
      if (value === query) return
      setPage(null); setError(''); setQuery(value)
    }}>
      <input name="search" aria-label="Search user name or email" placeholder="Search name or email"/>
      <button className="button outline" disabled={busy}>Search users</button>
    </form>
    {error && <p className="notice" role="alert">{error}</p>}
    {!page && !error && <p role="status" className="loading-line">Loading accounts…</p>}
    {page && <>
      <p>{page.count} matching accounts</p>
      <div className="accounts-table"><table>
        <thead><tr><th scope="col">Account</th><th scope="col">Email verified</th><th scope="col">Status</th>
          <th scope="col">Businesses</th><th scope="col">Listings</th></tr></thead>
        <tbody>{page.results.map(person => <tr key={person.id}>
          <td><strong>{[person.first_name, person.last_name].filter(Boolean).join(' ') || person.email}</strong>
            {(person.first_name || person.last_name) && <div>{person.email}</div>}{person.is_staff && <small>Staff</small>}</td>
          <td>{person.email_verified ? 'Verified' : 'Unverified'}</td>
          <td>{person.is_active ? person.account_status.toLowerCase() : 'Disabled'}</td>
          <td>{person.businesses}</td><td>{person.listings}</td>
        </tr>)}</tbody>
      </table></div>
      {page.next && <button className="button outline load-more" onClick={load} disabled={busy}>More accounts</button>}
    </>}
  </section>
}

import React, { useEffect, useState } from 'react'
import { nextPage } from './api'

const path = '/directory/dashboard/admin/featured/'

export function FeaturedPlacement({ client }) {
  const [page, setPage] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    client(path, { signal: controller.signal }).then(data => {
      if (!controller.signal.aborted) setPage(data)
    }).catch(failure => { if (!controller.signal.aborted) setError(failure.message) })
    return () => controller.abort()
  }, [client, revision])

  async function save(event, store) {
    event.preventDefault()
    const rank = new FormData(event.currentTarget).get('rank')
    setBusy(true); setError(''); setMessage('')
    try {
      await client(path + store.id + '/', { method: 'PATCH', body: { feature_priority: rank ? Number(rank) : null } })
      setMessage('Placement saved.'); setRevision(value => value + 1)
    } catch (failure) { setError(failure.message) } finally { setBusy(false) }
  }
  async function more() {
    setBusy(true); setError('')
    try {
      const next = await client(nextPage(page.next))
      setPage({ ...next, results: [...page.results, ...next.results] })
    } catch (failure) { setError(failure.message) } finally { setBusy(false) }
  }
  return <section className="business-editor">
    <h2>Premium placement</h2>
    <p>Lower numbers appear first among premium businesses in the directory. The Featured page ranks businesses by verified reviews.</p>
    {error && <p role="alert">{error}</p>}
    {message && <p role="status">{message}</p>}
    {!page && !error && <p role="status" className="loading-line">Loading eligible businesses…</p>}
    {page?.count === 0 && <p>There are no published premium businesses yet.</p>}
    {page?.results.map(store => <form className="owner-row" key={store.id + ':' + store.feature_priority} onSubmit={event => save(event, store)}>
      <div><strong>{store.name}</strong><p>{store.city}</p></div>
      <label>Directory order<input name="rank" type="number" min="0" max="2147483647" defaultValue={store.feature_priority ?? ''}/></label>
      <button className="button outline" disabled={busy}>Save placement</button>
    </form>)}
    {page?.next && <button className="button outline" disabled={busy} onClick={more}>More businesses</button>}
  </section>
}

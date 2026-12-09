import React, { useCallback, useEffect, useState } from 'react'
import { nextPage } from './api'

export function SupportThread({ path, client }) {
  const [page, setPage] = useState(null)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    client(path, { signal: controller.signal }).then(result => {
      if (!controller.signal.aborted) setPage(result)
    }).catch(failure => { if (!controller.signal.aborted) setError(failure.message) })
    return () => controller.abort()
  }, [client, path, revision])

  const refresh = useCallback(() => { setError(''); setRevision(value => value + 1) }, [])

  async function send(event) {
    event.preventDefault()
    if (!text.trim()) return
    setBusy(true)
    setError('')
    try {
      await client(path, { method: 'POST', body: { body: text } })
      setText('')
      refresh()
    } catch (failure) { setError(failure.message) } finally { setBusy(false) }
  }

  async function older() {
    setBusy(true)
    try {
      const result = await client(nextPage(page.next))
      setPage({ ...result, results: [...page.results, ...result.results] })
    } catch (failure) { setError(failure.message) } finally { setBusy(false) }
  }

  return <div className="support-thread">
    <button type="button" className="text-link" disabled={busy} onClick={refresh}>Refresh messages</button>
    {error && <p role="alert" className="notice">{error}</p>}
    {!page && !error && <p role="status">Loading messages…</p>}
    {page?.next && <button type="button" className="button outline" disabled={busy} onClick={older}>Older messages</button>}
    {page?.count === 0 && <p>Send a message to start the conversation.</p>}
    <ol aria-label="Support conversation">{[...(page?.results || [])].reverse().map(message => <li key={message.id}>
      <strong>{message.is_mine ? 'You' : 'Other participant'}</strong>
      <p>{message.body}</p>
      <time dateTime={message.created_at}>{new Date(message.created_at).toLocaleString('en-ZA')}</time>
    </li>)}</ol>
    {page && <form className="review-form" onSubmit={send}>
      <label>Support message<textarea value={text} onChange={event => setText(event.target.value)} required maxLength={2000} rows={3}/></label>
      <button className="button dark" disabled={busy || !text.trim()}>Send message</button>
    </form>}
  </div>
}

export function StaffSupportPanel({ client }) {
  const [page, setPage] = useState(null)
  const [thread, setThread] = useState(null)
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    client('/directory/dashboard/admin/support/', { signal: controller.signal }).then(result => {
      if (!controller.signal.aborted) setPage(result)
    }).catch(failure => { if (!controller.signal.aborted) setError(failure.message) })
    return () => controller.abort()
  }, [client, revision])
  return <section aria-label="Business support inbox">
    <button type="button" className="text-link" onClick={() => { setError(''); setThread(null); setRevision(value => value + 1) }}>Refresh support inbox</button>
    {error && <p className="notice" role="alert">{error}</p>}
    {!page && !error && <p role="status">Loading support inbox…</p>}
    {page?.count === 0 && <p>No business support messages yet.</p>}
    {page?.results.map(entry => <article className="owner-row" key={entry.id}>
      <div><strong>{entry.business}</strong><p>{entry.owner}</p></div>
      <button className="button outline" type="button" onClick={() => setThread(entry)}>Open support chat</button>
    </article>)}
    {page?.next && <button className="button outline" type="button" onClick={async () => {
      try {
        const next = await client(nextPage(page.next))
        setPage({ ...next, results: [...page.results, ...next.results] })
      } catch (failure) { setError(failure.message) }
    }}>More conversations</button>}
    {thread && <div className="business-editor">
      <h3>Support conversation with {thread.business}</h3>
      <SupportThread key={thread.id} client={client} path={'/directory/dashboard/admin/support/' + thread.id + '/'}/>
    </div>}
  </section>
}

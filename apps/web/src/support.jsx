import React, { useState } from 'react'
import { usePage } from './use-page'
import { ChatAttachmentInput, ChatAttachments, chatMessageBody } from './chat-attachments'

export function SupportThread({ path, client }) {
  const messages = usePage(path, client, false, 10000)
  const page = messages.data
  const [text, setText] = useState('')
  const [file, setFile] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function send(event) {
    event.preventDefault()
    if (busy || (!text.trim() && !file)) return
    const form = event.currentTarget
    setBusy(true)
    setError('')
    try {
      await client(path, { method: 'POST', body: chatMessageBody(text, file) })
      form.reset()
      setText('')
      setFile(null)
      messages.retry()
    } catch (failure) { setError(failure.message) } finally { setBusy(false) }
  }

  return <div className="support-thread">
    <button type="button" className="text-link" disabled={busy} onClick={messages.retry}>Refresh messages</button>
    {(error || messages.error) && <p role="alert" className="notice">{error || messages.error}</p>}
    {!page && !messages.error && <p role="status" className="loading-line">Loading messages…</p>}
    {page?.next && <button type="button" className="button outline" disabled={busy || messages.more} onClick={messages.loadMore}>Older messages</button>}
    {page?.count === 0 && <p>Send a message to start the conversation.</p>}
    <ol aria-label="Support conversation">{[...(page?.results || [])].reverse().map(message => <li key={message.id}>
      <strong>{message.is_mine ? 'You' : 'Other participant'}</strong>
      {message.body && <p>{message.body}</p>}
      <ChatAttachments files={message.attachments} client={client} path={path}/>
      <time dateTime={message.created_at}>{new Date(message.created_at).toLocaleString('en-ZA')}</time>
    </li>)}</ol>
    {page && <form className="review-form" onSubmit={send}>
      <label>Support message<textarea value={text} onChange={event => setText(event.target.value)} maxLength={2000} rows={3}/></label>
      <ChatAttachmentInput onChange={setFile} disabled={busy}/>
      <button className="button dark" disabled={busy || (!text.trim() && !file)}>Send message</button>
    </form>}
  </div>
}

export function StaffSupportPanel({ client }) {
  const inbox = usePage('/directory/dashboard/admin/support/', client, false, 20000)
  const page = inbox.data
  const [thread, setThread] = useState(null)
  return <section aria-label="Business support inbox">
    <button type="button" className="text-link" onClick={inbox.retry}>Refresh support inbox</button>
    {inbox.error && <p className="notice" role="alert">{inbox.error}</p>}
    {!page && !inbox.error && <p role="status" className="loading-line">Loading support inbox…</p>}
    {page?.count === 0 && <p>No business support messages yet.</p>}
    {page?.results.map(entry => <article className="owner-row" key={entry.id}>
      <div><strong>{entry.business}</strong><p>{entry.owner}</p></div>
      <button className="button outline" type="button" onClick={() => setThread(entry)}>Open support chat</button>
    </article>)}
    {page?.next && <button className="button outline" type="button" disabled={inbox.more} onClick={inbox.loadMore}>More conversations</button>}
    {thread && <div className="business-editor">
      <h3>Support conversation with {thread.business}</h3>
      <SupportThread key={thread.id} client={client} path={'/directory/dashboard/admin/support/' + thread.id + '/'}/>
    </div>}
  </section>
}

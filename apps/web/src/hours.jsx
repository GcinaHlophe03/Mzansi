import { Clock } from "lucide-react"
import React, { useState } from 'react'

const weekdays = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

function hoursPayload(form) {
  const fields = new FormData(form)
  return { hours: weekdays.flatMap((_, weekday) => {
    const status = fields.get('status-' + weekday)
    if (!status) return []
    const is_closed = status === 'closed'
    return [{ weekday, is_closed,
      opens_at: is_closed ? null : fields.get('opens-' + weekday),
      closes_at: is_closed ? null : fields.get('closes-' + weekday),
    }]
  }) }
}

function DayEditor({ day, weekday }) {
  const [status, setStatus] = useState(day ? day.is_closed ? 'closed' : 'open' : '')
  return <fieldset className="hours-day">
    <legend>{weekdays[weekday]}</legend>
    <label>Status<select name={'status-' + weekday} value={status} onChange={event => setStatus(event.target.value)}>
      <option value="">Unspecified</option><option value="open">Open</option><option value="closed">Closed</option>
    </select></label>
    {status === 'open' && <>
      <label>Opens<input required type="time" name={'opens-' + weekday} defaultValue={day?.opens_at?.slice(0, 5)}/></label>
      <label>Closes<input required type="time" name={'closes-' + weekday} defaultValue={day?.closes_at?.slice(0, 5)}/></label>
    </>}
  </fieldset>
}

export function HoursEditor({ store, page, client, close }) {
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState(null)
  async function save(event) {
    event.preventDefault()
    const body = hoursPayload(event.currentTarget)
    if (body.hours.some(day => !day.is_closed && day.opens_at === day.closes_at)) {
      setMessage({ error: true, text: 'Choose different opening and closing times for each open day.' })
      return
    }
    setBusy(true)
    setMessage(null)
    try {
      await client('/directory/my-businesses/' + store.id + '/hours/', { method: 'PUT', body })
      setMessage({ text: 'Opening hours saved.' })
    } catch (error) {
      setMessage({ error: true, text: error.message })
    } finally {
      setBusy(false)
    }
  }
  return <section className="business-editor">
    <div className="section-heading"><h2>Opening hours for {store.name}</h2>
      <button className="button outline" disabled={busy} onClick={close}>Close</button>
    </div>
    {page.error && <p role="alert">{page.error} <button className="text-link" onClick={page.retry}>Retry</button></p>}
    {!page.data && !page.error && <p role="status" className="loading-line">Loading opening hours…</p>}
    {page.data && <form onSubmit={save}>
      <p>Use local South African time. A closing time earlier than opening means the business closes the next day.</p>
      <fieldset className="hours-grid" disabled={busy} aria-label="Weekly opening hours">
        {weekdays.map((day, index) => <DayEditor key={day} weekday={index} day={page.data.hours.find(item => item.weekday === index)}/>)}
      </fieldset>
      {message && <p className="notice" role={message.error ? 'alert' : 'status'}>{message.text}</p>}
      <button className="button dark" disabled={busy}>{busy ? 'Saving…' : 'Save hours'}</button>
    </form>}
  </section>
}

export function PublicHours({ page }) {
  if (page.error) return <p role="status">Opening hours are temporarily unavailable. <button className="text-link" onClick={page.retry}>Retry</button></p>
  if (!page.data?.hours.length) return null
  return <section className="profile-hours">
    <h2><Clock size={21}/> Opening hours</h2>
    <dl>{page.data.hours.map(day => <div key={day.weekday}>
      <dt>{weekdays[day.weekday]}</dt>
      <dd>{day.is_closed ? 'Closed' : day.opens_at && day.closes_at
        ? day.opens_at.slice(0, 5) + '–' + day.closes_at.slice(0, 5) + (day.closes_at < day.opens_at ? ' (next day)' : '')
        : 'Hours unavailable'}</dd>
    </div>)}</dl>
  </section>
}

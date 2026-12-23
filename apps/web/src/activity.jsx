import React, { useEffect, useState } from 'react'

const labels = {
  views: 'Profile views',
  contact_clicks: 'Contact clicks',
  favorites_added: 'Favorites added',
  conversations: 'New conversations',
  messages: 'Messages',
  new_accounts: 'New accounts',
  store_submissions: 'Stores submitted',
}
const dateFormat = new Intl.DateTimeFormat('en-ZA', { day: 'numeric', month: 'short', timeZone: 'UTC' })
const dateLabel = date => dateFormat.format(new Date(date + 'T00:00:00Z'))

export function ActivityPanel({ client, admin = false }) {
  const [days, setDays] = useState(30)
  const [metric, setMetric] = useState('views')
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    setError(''); setData(null)
    const path = '/directory/dashboard/' + (admin ? 'admin' : 'business') + '/activity/?days=' + days
    client(path, { signal: controller.signal }).then(result => {
      if (!controller.signal.aborted) setData(result)
    }).catch(failure => { if (!controller.signal.aborted) setError(failure.message) })
    return () => controller.abort()
  }, [admin, client, days, revision])

  const max = Math.max(1, ...(data?.daily.map(row => row[metric] || 0) || []))
  return <section className="activity-panel" aria-labelledby={admin ? 'platform-activity' : 'store-activity'}>
    <div className="dashboard-heading">
      <h2 id={admin ? 'platform-activity' : 'store-activity'}>{admin ? 'Directory activity' : 'Business activity'}</h2>
      <label>Period <select value={days} onChange={event => setDays(Number(event.target.value))}>
        {[7, 30, 90].map(value => <option value={value} key={value}>Last {value} days</option>)}
      </select></label>
    </div>
    {error && <p className="notice" role="alert">{error} <button className="text-link" onClick={() => setRevision(value => value + 1)}>Try again</button></p>}
    {!data && !error && <p role="status" className="loading-line">Loading activity…</p>}
    {data && <>
      <div className="activity-metrics">{Object.entries(data.totals).map(([key, value]) => <button
        type="button" key={key} onClick={() => setMetric(key)} aria-pressed={metric === key}
      ><strong>{value.toLocaleString('en-ZA')}</strong><span>{labels[key]}</span></button>)}</div>
      <div className="activity-chart" aria-hidden="true">
        {data.daily.map(row => <div key={row.date} title={dateLabel(row.date) + ': ' + row[metric]}
          style={{ '--activity-height': Math.max(2, row[metric] / max * 100) + '%' }}/>)}
      </div>
      <div className="activity-axis"><span>{dateLabel(data.daily[0].date)}</span><span>{dateLabel(data.daily.at(-1).date)}</span></div>
      <details className="activity-table">
        <summary>Daily totals for {labels[metric].toLowerCase()}</summary>
        <table><thead><tr><th>Date</th><th>{labels[metric]}</th></tr></thead>
          <tbody>{data.daily.map(row => <tr key={row.date}><td>{dateLabel(row.date)}</td><td>{row[metric]}</td></tr>)}</tbody></table>
      </details>
    </>}
  </section>
}

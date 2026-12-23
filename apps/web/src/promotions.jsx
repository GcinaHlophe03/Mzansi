import React, { useEffect, useState } from 'react'

const southAfricaOffset = '+02:00'

function saDateInput(value) {
  if (!value) return ''
  const time = new Date(value).getTime() + 2 * 60 * 60 * 1000
  return new Date(time).toISOString().slice(0, 16)
}

export function promotionLink(store) {
  return store.directory_path + '?section=promotions'
}

export function PromotionCarousel({ page, home = false }) {
  const slides = page.data?.results || []
  const [position, setPosition] = useState(0)
  const [paused, setPaused] = useState(() => window.matchMedia('(prefers-reduced-motion: reduce)').matches)
  const [hovered, setHovered] = useState(false)
  const [focused, setFocused] = useState(false)
  useEffect(() => {
    if (paused || hovered || focused || slides.length <= 1 || !home) return
    const timer = setInterval(() => setPosition(index => (index + 1) % slides.length), 6500)
    return () => clearInterval(timer)
  }, [paused, hovered, focused, slides.length, home])
  if (page.error) return <p role="alert" className="notice">Promotions could not load. <button type="button" className="text-link" onClick={page.retry}>Try again</button></p>
  if (!slides.length) return null
  const current = slides[position % slides.length]
  const image = current.store.banner || current.store.logo
  return <section className="promotion-carousel" aria-label={home ? 'Featured business promotions' : 'Business promotions'}
    onFocus={() => setFocused(true)} onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) setFocused(false) }}
    onMouseEnter={() => setHovered(true)} onMouseLeave={() => setHovered(false)}>
    {image && <img src={image} alt="" className="promotion-backdrop"/>}
    <div className="promotion-slide">
      <span className="promo-badge">Promo</span>
      <p>{current.store.name}</p><h2>{current.title}</h2>
      {current.description && <p>{current.description}</p>}
      {home && <a className="button coral" href={promotionLink(current.store)}>See business promotions</a>}
    </div>
    {slides.length > 1 && <div className="promotion-controls">
      <button className="button outline" type="button" onClick={() => setPosition(index => (index + slides.length - 1) % slides.length)}>Previous</button>
      <span aria-live={paused || !home ? 'polite' : 'off'}>{position % slides.length + 1} of {slides.length}</span>
      <button className="button outline" type="button" onClick={() => setPosition(index => (index + 1) % slides.length)}>Next</button>
      {home && <button className="button outline" type="button" onClick={() => setPaused(value => !value)}>{paused ? 'Play' : 'Pause'}</button>}
    </div>}
  </section>
}

export function PromotionEditor({ path, client, staff = false, page }) {
  const [item, setItem] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  function open(value) { setItem(value); setError(''); setMessage('') }
  async function save(event) {
    event.preventDefault()
    if (busy) return
    setBusy(true); setError(''); setMessage('')
    const data = Object.fromEntries(new FormData(event.currentTarget))
    data.is_visible = data.is_visible === 'on'
    for (const key of ['starts_at', 'ends_at']) data[key] = data[key] ? data[key] + southAfricaOffset : null
    if (staff) data.homepage_rank = data.homepage_rank ? Number(data.homepage_rank) : null
    try {
      await client(path + (item.id ? item.id + '/' : ''), { method: item.id ? 'PATCH' : 'POST', body: data })
      setItem(null); setMessage('Promotion saved.'); page.retry()
    } catch (failure) { setError(failure.message) } finally { setBusy(false) }
  }
  return <section className="business-editor">
    <div className="section-heading"><h2>{staff ? 'Homepage promotions' : 'Promotions'}</h2>
      <button className="button outline" type="button" disabled={busy} onClick={() => open({})}>New promotion</button>
    </div>
    {staff ? <p>Visible promotions on published businesses appear on the homepage during their scheduled dates. Enter a homepage order to place one ahead of unranked promotions.</p> :
      <p>Turn on Show promotion to display it on your published profile and the homepage during its scheduled dates. Your plan must include promotions.</p>}
    {page.error && <p role="alert">{page.error}</p>}
    {!page.data && !page.error && <p role="status" className="loading-line">Loading promotions…</p>}
    {page.data?.count === 0 && <p>No promotions yet.</p>}
    {page.data?.results.map(promo => <div className="owner-row" key={promo.id}>
      <div><strong>{promo.title}</strong>{staff && <p>{promo.business} · {promo.homepage_rank === null ? 'Automatic homepage placement' : 'Homepage order ' + promo.homepage_rank}</p>}</div>
      <button className="button outline" type="button" onClick={() => open(promo)} disabled={busy}>Edit promotion</button>
    </div>)}
    {page.data?.next && <button className="button outline" type="button" onClick={page.loadMore} disabled={page.more}>More promotions</button>}
    {item && <form key={item.id || 'new'} className="review-form" onSubmit={save}>
      {staff && <label>Public business slug<input name="business" required maxLength={255} defaultValue={item.business}/></label>}
      <label>Title<input name="title" required maxLength={100} defaultValue={item.title}/></label>
      <label>Description<textarea name="description" maxLength={240} defaultValue={item.description}/></label>
      <label>Starts in South African time<input name="starts_at" type="datetime-local" defaultValue={saDateInput(item.starts_at)}/></label>
      <label>Ends in South African time<input name="ends_at" type="datetime-local" defaultValue={saDateInput(item.ends_at)}/></label>
      {staff && <label>Homepage order<input name="homepage_rank" type="number" min="0" max="2147483647" defaultValue={item.homepage_rank ?? ''}/></label>}
      <label className="inline-check"><input type="checkbox" name="is_visible" defaultChecked={item.is_visible ?? true}/> Show promotion</label>
      <div className="workspace-actions">
        <button className="button dark" disabled={busy}>Save promotion</button>
        <button className="button outline" disabled={busy} type="button" onClick={() => open(null)}>Cancel</button>
        {item.id && <button className="text-link" disabled={busy} type="button" onClick={async () => {
          if (!window.confirm('Delete this promotion?')) return
          setBusy(true); setError('')
          try { await client(path + item.id + '/', { method: 'DELETE' }); open(null); page.retry() }
          catch (failure) { setError(failure.message) } finally { setBusy(false) }
        }}>Delete promotion</button>}
      </div>
    </form>}
    {error && <p className="notice" role="alert">{error}</p>}
    {message && <p className="notice" role="status">{message}</p>}
  </section>
}

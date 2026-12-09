import React, { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { ArrowDown, ArrowLeft, ArrowRight, Bookmark, Grid2X2, ImagePlus, CircleUserRound, Compass, Heart, Mail, MapPin, MessageCircle, Phone, Search, Send, Store, X } from 'lucide-react'
import { nextPage, request } from './api'
import { useSession } from './session'
import './style.css'

function usePage(path, client, all = false) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)
  const [more, setMore] = useState(false)
  useEffect(() => {
    setData(null)
    setError('')
    if (!path) return
    const controller = new AbortController()
    async function load() {
      let page = await client(path, { signal: controller.signal })
      while (all && page.next) {
        const next = await client(nextPage(page.next), { signal: controller.signal })
        page = { ...next, results: [...page.results, ...next.results] }
      }
      if (!controller.signal.aborted) setData(page)
    }
    load().catch(err => {
      if (!controller.signal.aborted) setError(err.message)
    })
    return () => controller.abort()
  }, [path, client, revision, all])

  async function loadMore() {
    if (!data?.next || more) return
    setMore(true)
    try {
      const page = await client(nextPage(data.next))
      setData(old => old === data ? { ...page, results: [...old.results, ...page.results] } : old)
    } catch (err) { setError(err.message) } finally { setMore(false) }
  }
  return { data, error, loadMore, more, retry: () => setRevision(value => value + 1) }
}

const categoryPhotos = new Set([
  'food-dining', 'home-services', 'beauty-wellness', 'automotive', 'technology',
  'health', 'fashion-retail', 'education', 'professional-services',
])

function categoryPhoto(slug) {
  return categoryPhotos.has(slug) ? '/categories/' + slug + '.webp' : '/directory-hero.webp'
}

function DirectoryImage({ src, alternative, fallback, alt = '', lazy = true }) {
  const candidates = [...new Set([src, alternative, fallback].filter(Boolean))]
  return <FallbackImage key={candidates.join('|')} candidates={candidates} alt={alt} lazy={lazy}/>
}

function FallbackImage({ candidates, alt, lazy }) {
  const [index, setIndex] = useState(0)
  return candidates[index]
    ? <img src={candidates[index]} alt={alt} loading={lazy ? 'lazy' : 'eager'} onError={() => setIndex(index + 1)}/>
    : <Store size={32} aria-hidden="true"/>
}

const businessLink = slug => '#business/' + encodeURIComponent(slug)

function App() {
  const [route, setRoute] = useState(window.location.hash.slice(1) || 'discover')
  const [authMode, setAuthMode] = useState('')
  const [notice, setNotice] = useState('')
  const [returnTo, setReturnTo] = useState('')
  const categories = usePage('/categories/', request, true)
  const { session, save, authenticated } = useSession()
  const user = session?.user
  const favorites = usePage(user ? '/directory/favorites/' : null, authenticated, true)
  useEffect(() => {
    function navigate() {
      setRoute(window.location.hash.slice(1) || 'discover')
      setNotice('')
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', navigate)
    return () => window.removeEventListener('hashchange', navigate)
  }, [])
  const showAuth = (mode = 'login', destination = '') => {
    setReturnTo(destination)
    setAuthMode(mode)
  }

  async function logout() {
    try {
      await authenticated('/auth/logout/', { method: 'POST', body: { refresh: session.refresh } })
    } catch {
      setNotice('You signed out of this tab.')
    } finally {
      save(null)
    }
  }

  async function favorite(store) {
    if (!user) { showAuth('login', window.location.hash); return }
    const existing = favorites.data?.results.some(item => item.slug === store.slug)
    await authenticated('/directory/favorites/' + encodeURIComponent(store.slug) + '/', { method: existing ? 'DELETE' : 'PUT' })
    favorites.retry()
  }

  async function startChat(store) {
    if (!user) { showAuth('login', businessLink(store.slug)); return }
    const chat = await authenticated('/directory/conversations/', { method: 'POST', body: { store_slug: store.slug } })
    window.location.hash = 'messages/' + chat.id
  }

  const emailAction = ['/verify-email', '/reset-password'].includes(window.location.pathname)
  const active = route.split('/')[0]
  return <>
    <header className="header">
      <div className="container header-inner">
        <a className="brand" href="#discover" aria-label="Mzansi home"><span className="brand-icon"><MapPin size={21} strokeWidth={2.5}/></span>mzansi<span className="brand-dot">.</span></a>
        <nav aria-label="Main navigation">
          <a href="#discover" aria-current={['discover', 'business', 'browse'].includes(active) ? 'page' : undefined}><Compass size={18}/> Explore</a>
          <a href="#categories" aria-current={active === 'categories' ? 'page' : undefined}><Grid2X2 size={18}/> Categories</a>
          <a href="#favorites" aria-current={active === 'favorites' ? 'page' : undefined}><Heart size={18}/> Favorites</a>
          <a href="#messages" aria-current={active === 'messages' ? 'page' : undefined}><MessageCircle size={18}/> Messages</a>
        </nav>
        {user ? <div className="account-links"><a className="button outline" href="#my-business"><Store size={17}/> My business</a><button className="button outline account" onClick={logout}><CircleUserRound size={17}/> Sign out</button></div> :
          <button className="button dark account" onClick={() => showAuth()}><CircleUserRound size={17}/> Sign in</button>}
      </div>
    </header>
    <main className="container main">
      {notice && <p role="status" className="notice">{notice}</p>}
      {emailAction ? <EmailAction/> :
        active === 'categories' ? <Categories page={categories}/> :
        active === 'my-business' ? <section className="inner-page"><h1>My business</h1>{user ?
          <BusinessWorkspace client={authenticated} categories={categories}/> :
          <SignInCard action="Get started" label="Sign in or create an account to add your business." onSignIn={() => showAuth('business-register', '#my-business')}/>}</section> : active === 'business' ? <Business key={route} slug={route.slice(9)} onFavorite={favorite} onChat={startChat} saved={favorites.data?.results || []}/> :
        active === 'favorites' ? <section className="inner-page"><h1>Your favorites</h1>{user ?
          <StoreResults page={favorites} saved={favorites.data?.results || []} onFavorite={favorite} empty="Save businesses you like and find them here."/> :
          <SignInCard label="Sign in to see your saved businesses." onSignIn={() => showAuth('login', '#favorites')}/>}</section> :
        active === 'messages' ? <section className="inner-page"><h1>Messages</h1>{user ?
          <Inbox id={route.split('/')[1]} client={authenticated}/> :
          <SignInCard label="Sign in to talk to businesses and see your conversations." onSignIn={() => showAuth('login', '#messages')}/>}</section> :
        <Discover key={route} onFavorite={favorite} saved={favorites.data?.results || []} browse={active === 'browse'} category={route.split('/')[1]} categories={categories}/>}
    </main>
    <footer><div className="container footer-inner"><a className="brand small" href="#discover">mzansi<span className="brand-dot">.</span></a><span>Local businesses across South Africa</span></div></footer>
    {authMode && <AuthDialog mode={authMode} setMode={setAuthMode} close={() => setAuthMode('')}
      onLogin={(value, business) => { save(value); setAuthMode(''); if (business || returnTo) window.location.hash = business ? '#my-business' : returnTo }}/>}
  </>
}

function Discover({ onFavorite, saved, browse, category, categories }) {
  const [input, setInput] = useState('')
  const [query, setQuery] = useState('')
  const params = new URLSearchParams()
  if (query) params.set('search', query)
  if (category) params.set('category', category)
  const page = usePage('/stores/' + (params.size ? '?' + params : ''), request)
  const selectedCategory = categories.data?.results.find(item => item.slug === category)
  const results = useRef(null)
  function search(event) {
    event.preventDefault()
    setQuery(input.trim())
    results.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }
  return <>
    {!browse && <>
      <section className="directory-hero">
        <span className="eyebrow"><MapPin size={15}/> SOUTH AFRICA</span>
        <h1>Discover local businesses</h1>
        <p>Find services, shops and independent businesses near you.</p>
        <form className="search" onSubmit={search}>
          <Search size={20}/><input aria-label="Search businesses" placeholder="Try a business name or service" value={input} onChange={event => setInput(event.target.value)}/>
          <button className="button coral">Search <ArrowRight size={17}/></button>
        </form>
        <a className="list-business-link" href="#my-business">List your business <ArrowRight size={16}/></a>
      </section>
      <Categories page={categories} compact/>
    </>}
    <section className="directory" ref={results}>
      <div className="section-heading">
        <div><span className="eyebrow"><span className="dot"/> THE DIRECTORY</span><h2>{query ? 'Search results' : selectedCategory?.name || 'Explore businesses'}</h2></div>
        {!browse && <a className="text-link" href="#browse">Browse directory <ArrowRight size={17}/></a>}
      </div>
      {category && <a className="text-link category-back" href="#categories"><ArrowLeft size={16}/> All categories</a>}
      {browse && <form className="search browse-search" onSubmit={search}><Search size={19}/><input aria-label="Search businesses" placeholder="Search by name or service" value={input} onChange={event => setInput(event.target.value)}/><button className="button coral">Search</button></form>}
      {query && <p className="query-label">Showing results for “{query}” <button className="text-link" onClick={() => { setInput(''); setQuery('') }}>Clear search</button></p>}
      <StoreResults page={page} saved={saved} onFavorite={onFavorite} empty={query ? 'No businesses match your search.' : category ? 'No published businesses in this category yet.' : 'There are no published businesses to browse yet.'}/>
    </section>
  </>
}

function Categories({ page, compact = false }) {
  const rows = page.data?.results || []
  const roots = rows.filter(item => item.parent === null)
  return <section className={compact ? 'directory category-directory' : 'inner-page category-directory'}>
    <div className="section-heading">
      {compact ? <h2>Browse categories</h2> : <h1>Business categories</h1>}
      {compact && <a className="text-link" href="#categories">All categories <ArrowRight size={17}/></a>}
    </div>
    {page.error && <p className="notice" role="alert">{page.error} <button className="text-link" onClick={page.retry}>Try again</button></p>}
    {!page.data && !page.error && <p role="status">Loading categories…</p>}
    {page.data && !roots.length && <p>No categories are available yet.</p>}
    <div className="category-grid">
      {(compact ? roots.slice(0, 8) : roots).map(category => <article className="category-card" key={category.id}>
        <a className="category-cover" href={'#browse/' + category.slug}>
          <DirectoryImage src={category.image} fallback={categoryPhoto(category.slug)}/>
          <span>{category.name} <ArrowRight size={16}/></span>
        </a>
        {!compact && <div className="category-details">
          {category.description && <p>{category.description}</p>}
          <div className="category-children">{rows.filter(item => item.parent === category.id).map(item =>
            <a key={item.id} href={'#browse/' + item.slug}>{item.name}</a>
          )}</div>
        </div>}
      </article>)}
    </div>
  </section>
}

function BusinessWorkspace({ client, categories }) {
  const businesses = usePage('/directory/my-businesses/', client)
  const [editing, setEditing] = useState(null)
  const [showForm, setShowForm] = useState(false)
  const [editorVersion, setEditorVersion] = useState(0)
  const [message, setMessage] = useState('')
  function open(business) { setEditing(business); setEditorVersion(value => value + 1); setShowForm(true); setMessage('') }
  return <div className="business-workspace">
    <div className="section-heading"><p>Manage your directory profiles and business photos.</p>
      <button className="button dark" onClick={() => open(null)}>Add business</button>
    </div>
    {message && <p className="notice" role="status">{message}</p>}
    {businesses.error && <p className="notice" role="alert">{businesses.error} <button className="text-link" onClick={businesses.retry}>Try again</button></p>}
    {!businesses.data && !businesses.error && <p role="status">Loading your businesses…</p>}
    {businesses.data?.results.length === 0 && !showForm && <div className="empty"><Store size={24}/><p>Add a business to create your first listing.</p></div>}
    {businesses.data?.results.map(store => <div className="owner-row" key={store.id}>
      <div><strong>{store.name}</strong><p>{store.status === 'DRAFT' ? 'Draft · Pending review' : store.status.toLowerCase()}</p></div>
      <button className="button outline" onClick={() => open(store)}>Edit profile</button>
    </div>)}
    {businesses.data?.next && <button className="button outline" disabled={businesses.more} onClick={businesses.loadMore}>Load more</button>}
    {showForm && <BusinessForm key={editorVersion} store={editing} categories={categories.data?.results || []} client={client}
      onSave={(store, created) => { setEditing(store); businesses.retry(); setMessage(created ? 'Business draft created.' : 'Business updated.') }}
      onClose={() => setShowForm(false)}/>}
  </div>
}

const provinces = [
  'Eastern Cape', 'Free State', 'Gauteng', 'KwaZulu-Natal', 'Limpopo',
  'Mpumalanga', 'Northern Cape', 'North West', 'Western Cape',
]

const businessTypes = {
  SOLE_PROPRIETOR: 'Sole proprietor',
  PRIVATE_COMPANY: 'Private company',
  CLOSE_CORPORATION: 'Close corporation',
  PARTNERSHIP: 'Partnership',
  NON_PROFIT: 'Non-profit',
  OTHER: 'Other',
}

function ImagePicker({ field, existing, selected, disabled, onSelect }) {
  const [preview, setPreview] = useState('')
  useEffect(() => {
    if (!selected) { setPreview(''); return }
    const url = URL.createObjectURL(selected)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [selected])
  const label = field === 'logo' ? 'Business logo' : 'Cover photo'
  return <div className="photo-picker">
    <label className="photo-picker-label">
      <span className={'owner-media-image ' + field}><DirectoryImage src={preview || existing} lazy={false}/></span>
      <span><ImagePlus size={17}/> {label}</span>
      <input aria-label={label} type="file" disabled={disabled} accept="image/jpeg,image/png,image/webp,image/gif"
        onChange={event => { const file = event.target.files[0]; if (file) onSelect(field, file); event.target.value = '' }}/>
    </label>
    {selected && <div className="photo-selection"><span>{selected.name}</span><button type="button" className="text-link" disabled={disabled} onClick={() => onSelect(field, null)}>Clear selection</button></div>}
  </div>
}

function BusinessForm({ store, categories, client, onSave, onClose }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [files, setFiles] = useState({})

  function selectImage(field, file) {
    setError('')
    if (file && file.size > 10 * 1024 * 1024) {
      setError('Choose an image under 10 MB.')
      return
    }
    setFiles(current => ({ ...current, [field]: file }))
  }

  async function save(event) {
    event.preventDefault()
    const data = Object.fromEntries(new FormData(event.currentTarget))
    setBusy(true)
    setError('')
    try {
      let saved = await client('/directory/my-businesses/' + (store ? store.id + '/' : ''), {
        method: store ? 'PATCH' : 'POST', body: data,
      })
      const failed = []
      for (const field of ['logo', 'banner']) {
        if (!files[field]) continue
        const body = new FormData()
        body.set('file', files[field])
        try {
          const result = await client('/seller/stores/' + saved.id + '/' + field + '/', { method: 'POST', body })
          saved = { ...saved, [field]: result[field] }
          setFiles(current => ({ ...current, [field]: null }))
        } catch (err) {
          failed.push((field === 'logo' ? 'Logo' : 'Cover photo') + ' upload failed. ' + err.message)
        }
      }
      onSave(saved, !store)
      if (failed.length) setError(failed.join(' ') + ' Your profile was saved. Save changes to retry the selected images.')
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  return <section className="business-editor">
    <div className="section-heading"><h2>{store ? 'Edit business' : 'Register your business'}</h2>
      <button className="icon-button" aria-label="Close business form" disabled={busy} onClick={onClose}><X size={19}/></button>
    </div>
    <form onSubmit={save}>
      <fieldset className="business-form-section">
        <legend>Public listing</legend>
        <div className="contact-fields">
          <label>Business display name<input name="name" required maxLength={255} defaultValue={store?.name}/></label>
          <label>Category<select name="category" aria-label="Category" required defaultValue={store?.category || ''}>
            <option value="" disabled>Choose a category</option>
            {categories.map(category => <option value={category.slug} key={category.id}>{category.name}</option>)}
          </select></label>
        </div>
        <label>Short summary<input name="short_description" maxLength={300} defaultValue={store?.short_description} placeholder="A brief introduction for your directory card"/></label>
        <label>About your business<textarea name="description" rows={4} maxLength={2000} defaultValue={store?.description}/></label>
      </fieldset>
      <fieldset className="business-form-section">
        <legend>Photos</legend>
        <p>Choose a logo and cover photo. JPG, PNG, WebP or GIF, up to 10 MB each.</p>
        <div className="owner-media">{['logo', 'banner'].map(field => <ImagePicker key={field} field={field}
          existing={store?.[field]} selected={files[field]} disabled={busy} onSelect={selectImage}/>)}</div>
      </fieldset>
      <fieldset className="business-form-section">
        <legend>Location and contact</legend>
        <div className="contact-fields">
          <label>Town or city<input name="city" maxLength={150} defaultValue={store?.city}/></label>
          <label>Province<select name="province" aria-label="Province" defaultValue={store?.province || ''}>
            <option value="">Choose a province</option>
            {provinces.map(name => <option key={name}>{name}</option>)}
          </select></label>
          <label>Public email<input name="support_email" type="email" defaultValue={store?.support_email}/></label>
          <label>Public phone<input name="support_phone" type="tel" maxLength={32} defaultValue={store?.support_phone}/></label>
        </div>
        <label>Website<input name="website_url" type="url" maxLength={200} placeholder="https://example.co.za" defaultValue={store?.website_url}/></label>
      </fieldset>
      <fieldset className="business-form-section">
        <legend>Legal business details</legend>
        <p>These details are used for vendor review.</p>
        <label>Legal name<input name="legal_name" required maxLength={255} defaultValue={store?.legal_name}/></label>
        <div className="contact-fields">
          <label>Business type<select name="business_type" aria-label="Business type" defaultValue={store?.business_type || 'SOLE_PROPRIETOR'}>
            {Object.entries(businessTypes).map(([key, label]) => <option value={key} key={key}>{label}</option>)}
          </select></label>
          <label>Registration number, if applicable<input name="registration_number" maxLength={100} defaultValue={store?.registration_number || ''}/></label>
        </div>
      </fieldset>
      {error && <p className="notice" role="alert">{error}</p>}
      <button className="button dark" disabled={busy}>{busy ? 'Saving…' : store ? 'Save changes' : 'Save business draft'}</button>
    </form>
  </section>
}

function StoreResults({ page, saved, onFavorite, empty }) {
  const items = page.data?.results || []
  return <>
    {page.error && <div className="notice" role="alert">{page.error} <button className="text-link" onClick={page.retry}>Try again</button></div>}
    {!page.data && !page.error && <div className="loading-grid" role="status" aria-label="Loading businesses"><i/><i/><i/></div>}
    {page.data && !items.length && <div className="empty"><Store size={25}/><p>{empty}</p></div>}
    <div className="cards">{items.map(store => <article className="card" key={store.id}>
      <a className="card-image" href={businessLink(store.slug)}><DirectoryImage src={store.banner} alternative={store.logo} fallback={categoryPhoto(store.category)}/></a>
      <FavoriteButton store={store} saved={saved} onFavorite={onFavorite}/>
      <a className="card-copy" href={businessLink(store.slug)}><div><h3>{store.name}</h3><p>{store.short_description || store.vendor_name}</p></div><ArrowRight size={20}/></a>
    </article>)}</div>
    {page.data?.next && <button className="button outline load-more" onClick={page.loadMore} disabled={page.more}>Load more <ArrowDown size={16}/></button>}
  </>
}

function FavoriteButton({ store, saved, onFavorite }) {
  const selected = saved.some(item => item.slug === store.slug)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  return <div className="favorite-action"><button className={'icon-button' + (selected ? ' selected' : '')} disabled={busy} aria-pressed={selected}
    aria-label={selected ? 'Remove favorite' : 'Save to favorites'} onClick={async () => {
      setBusy(true); setError('')
      try { await onFavorite(store) } catch (err) { setError(err.message) } finally { setBusy(false) }
    }}><Heart size={20} fill={selected ? 'currentColor' : 'none'}/></button>
    {error && <span className="favorite-error" role="alert">{error}</span>}</div>
}

function Business({ slug, onFavorite, onChat, saved }) {
  const page = usePage('/stores/' + slug + '/', request)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const store = page.data
  return <section className="inner-page">
    <a className="text-link" href="#discover"><ArrowLeft size={18}/> All businesses</a>
    {page.error && <p className="notice" role="alert">{page.error} <button className="text-link" onClick={page.retry}>Try again</button></p>}
    {!store && !page.error && <p role="status">Loading business…</p>}
    {store && <article className="profile">
      <div className="profile-banner"><DirectoryImage src={store.banner} fallback={categoryPhoto(store.category)} lazy={false}/></div>
      <div className="profile-content">
        <div className="profile-heading"><span className="profile-icon"><DirectoryImage src={store.logo}/></span>
          <div><h1>{store.name}</h1><p>{store.short_description}</p>
          {(store.city || store.province) && <p className="profile-location"><MapPin size={15}/> {[store.city, store.province].filter(Boolean).join(', ')}</p>}</div>
          <FavoriteButton store={store} saved={saved} onFavorite={onFavorite}/>
        </div>
        {store.description && <p className="description">{store.description}</p>}
        <div className="actions">
          <button className="button coral" disabled={busy} onClick={async () => { setBusy(true); setError(''); try { await onChat(store) } catch (err) { setError(err.message) } finally { setBusy(false) } }}><MessageCircle size={18}/> Message business</button>
          {store.support_phone && <a className="button outline" href={'tel:' + store.support_phone.replace(/[^+\d]/g, '')}><Phone size={17}/> Call</a>}
          {store.website_url && /^https?:\/\//i.test(store.website_url) && <a className="button outline" href={store.website_url} rel="noopener noreferrer" target="_blank">Visit website <ArrowRight size={16}/></a>}
          {store.support_email && <a className="button outline" href={'mailto:' + store.support_email}><Mail size={17}/> Email</a>}
        </div>
        {error && <p className="notice" role="alert">{error}</p>}
      </div>
    </article>}
  </section>
}

function SignInCard({ label, onSignIn, action = 'Sign in' }) {
  return <div className="empty"><Bookmark size={25}/><p>{label}</p><button className="button dark" onClick={onSignIn}>{action}</button></div>
}

function Inbox({ id, client }) {
  const chats = usePage('/directory/conversations/', client)
  return <div className="inbox">
    <aside aria-label="Conversations">
      <h2>Conversations</h2>
      {chats.error && <p role="alert">{chats.error} <button className="text-link" onClick={chats.retry}>Retry</button></p>}
      {!chats.data && !chats.error && <p role="status">Loading conversations…</p>}
      {chats.data?.results.length === 0 && <p>Start a conversation from a business profile.</p>}
      {chats.data?.results.map(chat => <a className={id === chat.id ? 'current' : ''} href={'#messages/' + chat.id} key={chat.id}><MessageCircle size={17}/> {chat.business}</a>)}
      {chats.data?.next && <button className="button outline" disabled={chats.more} onClick={chats.loadMore}>More conversations</button>}
    </aside>
    {id ? <Thread key={id} id={id} client={client} chat={chats.data?.results.find(item => item.id === id)}/> :
      <div className="empty thread-empty"><MessageCircle size={29}/><p>Select a conversation to read your messages.</p></div>}
  </div>
}

function Thread({ id, client, chat }) {
  const path = '/directory/conversations/' + encodeURIComponent(id) + '/messages/'
  const messages = usePage(path, client)
  const [text, setText] = useState('')
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)
  const end = useRef(null)
  const scrollToLatest = useRef(true)
  useEffect(() => {
    if (messages.data && scrollToLatest.current) {
      end.current?.scrollIntoView({ block: 'nearest' })
      scrollToLatest.current = false
    }
  }, [messages.data])
  return <section className="thread">
    <div className="thread-heading"><h2>{chat?.business || 'Conversation'}</h2><button className="text-link" onClick={messages.retry}>Refresh</button></div>
    <div className="thread-history" aria-label="Messages">
      {messages.error && <p role="alert">{messages.error}</p>}
      {!messages.data && !messages.error && <p role="status">Loading messages…</p>}
      {messages.data?.next && <button className="text-link" disabled={messages.more} onClick={messages.loadMore}>Earlier messages</button>}
      {messages.data?.results.length === 0 && <p>Send the first message.</p>}
      {[...(messages.data?.results || [])].reverse().map(message => <div className={'bubble' + (message.is_mine ? ' mine' : '')} key={message.id}>
        <p>{message.body}</p><time dateTime={message.created_at}>{new Date(message.created_at).toLocaleString('en-ZA', { dateStyle: 'short', timeStyle: 'short' })}</time>
      </div>)}
      <div ref={end}/>
    </div>
    {messages.data && (chat?.status === 'CLOSED' ? <p className="notice">This conversation is closed.</p> : <form className="composer" onSubmit={async event => {
      event.preventDefault()
      if (!text.trim() || sending) return
      setSending(true); setError('')
      try { await client(path, { method: 'POST', body: { body: text.trim() } }); setText(''); scrollToLatest.current = true; messages.retry() }
      catch (err) { setError(err.message) } finally { setSending(false) }
    }}>
      <textarea aria-label="Write a message" placeholder="Write a message…" value={text} maxLength={2000} onChange={event => setText(event.target.value)} rows={2}/>
      <button className="button coral" disabled={sending || !text.trim()}><Send size={17}/> Send</button>
      {error && <p role="alert">{error}</p>}
    </form>)}
  </section>
}

function EmailAction() {
  const verify = window.location.pathname === '/verify-email'
  const token = new URLSearchParams(window.location.search).get('token')
  const [busy, setBusy] = useState(false)
  const [complete, setComplete] = useState(false)
  const [error, setError] = useState('')
  return <section className="inner-page email-action">
    <h1>{verify ? 'Verify your email' : 'Reset your password'}</h1>
    {complete ?
      <p role="status">{verify ? 'Your email is verified.' : 'Your password was reset.'} <a className="text-link" href="/">Return to Mzansi</a></p> : !token ? <p role="alert">This link is missing its token.</p> :
      <form onSubmit={async event => {
        event.preventDefault(); setBusy(true); setError('')
        const body = { token, ...Object.fromEntries(new FormData(event.target)) }
        try {
          await request(verify ? '/auth/verify-email/' : '/auth/password/reset/confirm/', { method: 'POST', body })
          window.history.replaceState(null, '', window.location.pathname)
          setComplete(true)
        } catch (err) { setError(err.message) } finally { setBusy(false) }
      }}>
        {!verify && <label>New password <input type="password" name="new_password" autoComplete="new-password" required/></label>}
        <button className="button coral" disabled={busy}>{verify ? 'Verify email' : 'Reset password'}</button>
        {error && <p role="alert">{error}</p>}
      </form>}
  </section>
}

function AuthDialog({ mode, setMode, close, onLogin }) {
  const dialog = useRef(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => { dialog.current.showModal() }, [])
  const [business, setBusiness] = useState(mode === 'business-register')
  const register = mode === 'register' || mode === 'business-register'
  const reset = mode === 'reset'
  return <dialog ref={dialog} onCancel={close}>
    <div className="dialog-top"><span className="brand small">mzansi<span className="brand-dot">.</span></span><button className="icon-button" aria-label="Close" onClick={close}><X size={20}/></button></div>
    <h2>{register ? 'Create your account' : reset ? 'Reset your password' : 'Welcome back'}</h2>
    <p>{register ? 'Save favorites and start conversations.' : reset ? 'Enter your account email to request a reset link.' : 'Sign in to Mzansi.'}</p>
    <form onSubmit={async event => {
      event.preventDefault()
      const body = Object.fromEntries(new FormData(event.target))
      delete body.account_type
      setBusy(true); setError(''); setNotice('')
      try {
        if (reset) {
          const result = await request('/auth/password/reset/', { method: 'POST', body })
          setNotice(result.message || 'If the account exists, you will receive a reset email.')
          return
        }
        const result = await request('/auth/' + (register ? 'register' : 'login') + '/', { method: 'POST', body })
        if (register) { setMode('login'); setNotice(business ? 'Account created. Sign in to set up your business listing.' : 'Account created. Sign in with your email and password.'); event.target.reset() }
        else onLogin(result, business)
      } catch (err) { setError(err.message) } finally { setBusy(false) }
    }}>
      {register && <fieldset className="account-type"><legend>Account type</legend>
        <label><input type="radio" name="account_type" checked={!business} onChange={() => setBusiness(false)}/> Personal</label>
        <label><input type="radio" name="account_type" checked={business} onChange={() => setBusiness(true)}/> Business</label>
      </fieldset>}
      <label>Email<input name="email" type="email" required autoComplete="email"/></label>
      {!reset && <label>Password<input name="password" type="password" required autoComplete={register ? 'new-password' : 'current-password'}/></label>}
      {error && <p className="notice" role="alert">{error}</p>}
      {notice && <p className="notice" role="status">{notice}</p>}
      <button className="button coral" disabled={busy}>{register ? 'Create account' : reset ? 'Send reset link' : 'Sign in'}</button>
    </form>
    <button className="text-link" disabled={busy} onClick={() => { setError(''); setNotice(''); setMode(mode === 'login' ? 'register' : 'login') }}>
      {mode === 'login' ? 'New to Mzansi? Create an account' : 'Back to sign in'}
    </button>
    {mode === 'login' && <button className="text-link reset-link" disabled={busy} onClick={() => { setError(''); setNotice(''); setMode('reset') }}>Forgot password?</button>}
  </dialog>
}

createRoot(document.getElementById('root')).render(<App/>)

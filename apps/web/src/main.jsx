import React, { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { ClerkProvider } from '@clerk/react'
import { ClerkDialog, ClerkLinkDialog, ClerkTasks, useClerkSession } from './clerk'
import { LegalPage } from './legal'
import { AdminDashboard, SummaryCards } from './dashboard'
import { ActivityPanel } from './activity'
import { HoursEditor, PublicHours } from './hours'
import { BusinessReport } from './reports'
import { Method } from './eft'
import { BusinessBilling, openCheckout } from './billing'
import { RegistrationTerms } from './registration-terms'
import { BusinessLocation } from './business-location'
import { AccountForm } from './account'
import { SupportThread } from './support'
import { ChatAttachmentInput, ChatAttachments, chatMessageBody } from './chat-attachments'
import { PromotionCarousel, PromotionEditor, promotionLink } from './promotions'
import { ImageCrop } from './image-crop'
import { closestCity, directoryCities } from './places'
import { ArrowDown, ArrowLeft, ArrowRight, Bookmark, Grid2X2, ImagePlus, CircleUserRound, Compass, Heart, LogOut, Mail, MapPin, Menu, MessageCircle, Phone, Search, Send, Settings, ShieldCheck, Store, X } from 'lucide-react'
import { request } from './api'
import { useSession } from './session'
import { usePage } from './use-page'
import './style.css'
import './workspace.css'
import './profile.css'
import { Star, PencilLine, BadgeCheck } from 'lucide-react'
import { DashboardTitle, ToolIcon } from './workspace'

const categoryPhotos = [
  'food-dining', 'home-services', 'beauty-wellness', 'automotive', 'technology',
  'health', 'fashion-retail', 'education', 'professional-services',
  'construction-trades', 'property', 'events-entertainment', 'travel-hospitality',
  'transport-logistics', 'arts-creative', 'agriculture-food-supply', 'pets-animals',
  'sport-fitness', 'community-nonprofits', 'manufacturing-wholesale',
]

function categoryPhoto(slug) {
  const group = categoryPhotos.find(root => slug === root || slug?.startsWith(root + '-'))
  return '/categories/' + (group || 'local-business') + '.webp'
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

const businessLink = store => typeof store === 'string' ? '/#business/' + encodeURIComponent(store) :
  store.directory_path || '/#business/' + encodeURIComponent(store.slug)

function browseLink({ category, search, province, city } = {}) {
  const params = new URLSearchParams()
  for (const [name, value] of Object.entries({ search, province, city })) {
    if (value) params.set(name, value)
  }
  return '/directory/' + (category ? encodeURIComponent(category) + '/' : '') + (params.size ? '?' + params : '')
}

const legalPages = new Set(['privacy', 'terms', 'guidelines', 'contact', 'subscription-terms'])
function currentRoute() {
  if (window.location.hash) return window.location.hash.slice(1)
  const parts = window.location.pathname.split('/').filter(Boolean)
  if (parts[0] === 'directory' && parts.length <= 2) return 'browse/' + (parts[1] || '') + window.location.search
  if (parts.join('/') === 'businesses') return 'businesses' + window.location.search
  if (parts.join('/') === 'featured') return 'featured'
  if (parts.join('/') === 'dashboard/business') return 'my-business'
  if (parts.length === 1 && legalPages.has(parts[0])) return parts[0]
  return parts.length >= 4 ? 'business/' + parts.at(-1) : 'discover'
}

function LegacyApp() {
  return <App auth={useSession()} AuthForm={AuthDialog}/>
}

function ClerkApp() {
  const auth = useClerkSession()
  return <App auth={auth} AuthForm={ClerkDialog}/>
}

function App({ auth, AuthForm }) {
  const [route, setRoute] = useState(currentRoute)
  const [authMode, setAuthMode] = useState('')
  const [notice, setNotice] = useState('')
  const [returnTo, setReturnTo] = useState('')
  const categories = usePage('/categories/', request, true)
  const { session, save, authenticated, problem, checking } = auth
  const user = session?.user
  const favorites = usePage(user ? '/directory/favorites/' : null, authenticated, true)
  const wishlist = usePage(user ? '/directory/wishlist/' : null, authenticated, true)
  const businessSummary = usePage(user ? '/directory/dashboard/business/' : null, authenticated)
  useEffect(() => {
    function navigate() {
      setRoute(currentRoute())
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
    if (auth.logout) { await auth.logout(); return }
    try {
      await authenticated('/auth/logout/', { method: 'POST', body: { refresh: session.refresh } })
    } catch {
      setNotice('You signed out of this tab.')
    } finally {
      save(null)
    }
  }

  async function favorite(store) {
    if (!user) { showAuth('login', window.location.pathname + window.location.search + window.location.hash); return }
    const existing = favorites.data?.results.some(item => item.slug === store.slug)
    await authenticated('/directory/favorites/' + encodeURIComponent(store.slug) + '/', { method: existing ? 'DELETE' : 'PUT' })
    favorites.retry()
  }

  async function toggleWishlist(item, selected) {
    if (!user) { showAuth('login', window.location.pathname + window.location.search + window.location.hash); return }
    await authenticated('/directory/wishlist/' + item.id + '/', { method: selected ? 'DELETE' : 'PUT' })
    wishlist.retry()
  }

  async function startChat(store) {
    if (!user) { showAuth('login', businessLink(store.slug)); return }
    const chat = await authenticated('/directory/conversations/', { method: 'POST', body: { store_slug: store.slug } })
    window.location.assign('/#messages/' + chat.id)
  }

  const emailAction = ['/verify-email', '/reset-password'].includes(window.location.pathname)
  const queryStart = route.indexOf('?')
  const routePath = queryStart < 0 ? route : route.slice(0, queryStart)
  const [active, routeSlug] = routePath.split('/')
  const [menuOpen, setMenuOpen] = useState(false)
  const menuToggle = useRef(null)
  const featured = usePage(active === 'featured' ? '/stores/?featured=1' : null, request)
  const account = usePage(active === 'account' && user ? '/auth/me/' : null, authenticated)
  return <>
    <header className="header">
      <div className="container header-inner">
        <a className="brand" href="/" aria-label="Mzansi home"><span className="brand-icon"><MapPin size={21} strokeWidth={2.5}/></span>mzansi<span className="brand-dot">.</span></a>
        <button type="button" ref={menuToggle} className="button outline mobile-menu-toggle" aria-expanded={menuOpen}
          aria-controls="site-navigation" onClick={() => setMenuOpen(value => !value)}>
          {menuOpen ? <X size={18}/> : <Menu size={18}/>} Menu
        </button>
        <div className={'header-navigation' + (menuOpen ? ' menu-open' : '')} id="site-navigation"
          onKeyDown={event => { if (event.key === 'Escape' && menuOpen) { setMenuOpen(false); menuToggle.current?.focus() } }}
          onClick={event => { if (event.target.closest('a')) setMenuOpen(false) }}>
        <nav aria-label="Main navigation">
          <a href="/" aria-current={['discover', 'business', 'browse'].includes(active) ? 'page' : undefined}><Compass size={18}/> Explore</a>
          <a href="/businesses/" aria-current={active === 'businesses' ? 'page' : undefined}>Businesses A–Z</a>
          <a href="/featured/" aria-current={active === 'featured' ? 'page' : undefined}>Featured</a>
          <a href="/#categories" aria-current={active === 'categories' ? 'page' : undefined}><Grid2X2 size={18}/> Categories</a>
          <a href="/#favorites" aria-current={active === 'favorites' ? 'page' : undefined}><Heart size={18}/> Favorites</a>
          <a href="/#wishlist" aria-current={active === 'wishlist' ? 'page' : undefined}><Bookmark size={18}/> Wishlist</a>
          <a href="/#messages" aria-current={active === 'messages' ? 'page' : undefined}><MessageCircle size={18}/> Messages</a>
        </nav>
        {checking ? <span role="status">Connecting account…</span> : user ? <div className="account-links">
          {businessSummary.data?.stores > 0 && <a className="button outline" href="/dashboard/business/"><Store size={17}/> Business dashboard</a>}
          {user.is_staff && <a className="button outline nav-admin" href="/dashboard/admin/" aria-label="Admin dashboard" title="Admin dashboard">
            <span>Admin dashboard</span><ShieldCheck size={19} aria-hidden="true"/>
          </a>}
          <a className="icon-button" href="/#account" aria-label="Account settings" title="Account settings"
            aria-current={active === 'account' ? 'page' : undefined}><Settings size={19} aria-hidden="true"/></a>
          <button type="button" className="icon-button" aria-label="Sign out" title="Sign out" onClick={() => {
            setMenuOpen(false)
            logout()
          }}><LogOut size={19} aria-hidden="true"/></button>
        </div> : <button className="button dark account" onClick={() => { setMenuOpen(false); showAuth() }}>
          <CircleUserRound size={17}/> Sign in
        </button>}
        </div>
      </div>
    </header>
    <main className="container main">
      {notice && <p role="status" className="notice">{notice}</p>}
      {emailAction ? <EmailAction/> : legalPages.has(active) ? <LegalPage page={active}/> :
        active === 'businesses' ? <AlphabeticalBusinesses categories={categories}
          filters={new URLSearchParams(window.location.search)}/> :
        active === 'featured' ? <section className="inner-page"><h1>Featured businesses</h1><p>Premium businesses ranked by verified customer ratings.</p>
          <StoreResults page={featured} saved={favorites.data?.results || []} onFavorite={favorite} empty="There are no rated premium businesses to feature yet."/>
        </section> :
        active === 'categories' ? <Categories page={categories}/> :
        active === 'my-business' ? <section className="inner-page business-dashboard workspace-page"><DashboardTitle/>{user ?
          <BusinessWorkspace client={authenticated} categories={categories} summary={businessSummary}/> :
          <SignInCard action="Get started" label="Sign in or create an account to add your business." onSignIn={() => showAuth('business-register', '#my-business')}/>}</section> : active === 'business' ? <Business key={route} slug={route.slice(9)} onFavorite={favorite} onChat={startChat} reportClient={user ? authenticated : null} reportSignIn={() => showAuth('login', businessLink(route.slice(9)))} saved={favorites.data?.results || []} wishlist={wishlist} toggleWishlist={toggleWishlist}/> :
        active === 'account' ? <section className="inner-page business-dashboard"><h1>Account settings</h1>{user ?
          <AccountForm key={user.id} page={account} client={authenticated}/> :
          <SignInCard label="Sign in to manage your account details." onSignIn={() => showAuth('login', '/#account')}/>}</section> :
        active === 'wishlist' ? <section className="inner-page"><h1>Your wishlist</h1>{user ?
          <ListingResults page={wishlist} wishlist={wishlist} toggleWishlist={toggleWishlist} showStore/> :
          <SignInCard label="Sign in to save products and services from local businesses." onSignIn={() => showAuth('login', '/#wishlist')}/>}</section> :
        active === 'favorites' ? <section className="inner-page"><h1>Your favorites</h1>{user ?
          <StoreResults page={favorites} saved={favorites.data?.results || []} onFavorite={favorite} empty="Save businesses you like and find them here."/> :
          <SignInCard label="Sign in to see your saved businesses." onSignIn={() => showAuth('login', '#favorites')}/>}</section> :
        active === 'messages' ? <section className="inner-page"><h1>Messages</h1>{user ?
          <Inbox id={route.split('/')[1]} client={authenticated}/> :
          <SignInCard label="Sign in to talk to businesses and see your conversations." onSignIn={() => showAuth('login', '#messages')}/>}</section> :
        <Discover key={route} onFavorite={favorite} saved={favorites.data?.results || []} browse={active === 'browse'} category={active === 'browse' ? routeSlug : undefined} filters={new URLSearchParams(queryStart < 0 ? '' : route.slice(queryStart + 1))} categories={categories}/>}
    </main>
    <footer className="site-footer"><div className="container footer-inner">
      <div><a className="brand small" href="/" aria-label="Mzansi home">mzansi<span className="brand-dot">.</span></a>
        <p>Discover and connect with businesses across South Africa.</p></div>
      <div className="footer-links"><strong>Explore</strong><a href="/directory/">Business directory</a><a href="/businesses/">Businesses A–Z</a><a href="/featured/">Featured businesses</a><a href="/#categories">Categories</a><a href="/#favorites">Favorites</a><a href="/#wishlist">Wishlist</a></div>
      <div className="footer-links"><strong>For businesses</strong><a href="/dashboard/business/">Business dashboard</a><a href="/guidelines/">Listing rules</a><a href="/subscription-terms/">Subscription terms</a></div>
      <div className="footer-links"><strong>Support</strong><a href="/contact/">Contact Mzansi</a><a href="/privacy/">Privacy policy</a><a href="/terms/">Terms and conditions</a></div>
    </div></footer>
    {authMode && <AuthForm mode={authMode} setMode={setAuthMode} close={() => setAuthMode('')}
      onLogin={(value, business, decorateUrl) => {
        if (save) save(value)
        setAuthMode('')
        const destination = business ? '/dashboard/business/' : returnTo
        if (decorateUrl) {
          const target = new URL(destination || window.location.href, window.location.href)
          window.location.assign(decorateUrl(target.href))
        } else if (destination.startsWith('/')) window.location.assign(destination)
        else if (destination) window.location.hash = destination
      }}/>}
    {problem && <ClerkLinkDialog error={problem} connect={auth.connect} logout={auth.logout}/>}
  </>
}

const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('')
const azFilterFields = ['search', 'category', 'province', 'city', 'letter']

function AlphabeticalBusinesses({ categories, filters }) {
  const params = new URLSearchParams()
  for (const key of azFilterFields) {
    const value = filters.get(key)?.trim()
    if (value) params.set(key, value)
  }
  const page = usePage('/stores/?ordering=name&' + params, request)
  const categoryRows = categories.data?.results || []
  const categoryLabels = new Map(categoryRows.map(category => [category.slug, category.name]))

  function letterLink(letter) {
    const query = new URLSearchParams(params)
    if (letter) query.set('letter', letter)
    else query.delete('letter')
    return '/businesses/' + (query.size ? '?' + query : '')
  }

  return <section className="inner-page az-businesses">
    <h1>Businesses A–Z</h1>
    <form className="az-filters" action="/businesses/" onSubmit={event => {
      event.preventDefault()
      const fields = new URLSearchParams()
      for (const [field, value] of new FormData(event.currentTarget)) {
        if (value.trim()) fields.set(field, value.trim())
      }
      window.location.assign('/businesses/' + (fields.size ? '?' + fields : ''))
    }}>
      {params.has('letter') && <input type="hidden" name="letter" value={params.get('letter')}/>}
      <label>Business name<input type="search" name="search" maxLength={160} defaultValue={params.get('search') || ''}/></label>
      <label>Category<select name="category" key={categories.data ? 'loaded' : 'loading'} defaultValue={params.get('category') || ''}>
        <option value="">All categories</option>
        {categoryRows.filter(category => category.parent === null).map(category => <optgroup key={category.id} label={category.name}>
          <option value={category.slug}>{category.name}</option>
          {categoryRows.filter(child => child.parent === category.id).map(child =>
            <option key={child.id} value={child.slug}>{child.name}</option>)}
        </optgroup>)}
        {params.has('category') && !categoryLabels.has(params.get('category')) &&
          <option value={params.get('category')}>{params.get('category')}</option>}
      </select></label>
      <label>Province<select name="province" defaultValue={params.get('province') || ''}>
        <option value="">All provinces</option>
        {provinces.map(name => <option key={name}>{name}</option>)}
      </select></label>
      <label>Town or city<input name="city" maxLength={150} defaultValue={params.get('city') || ''}/></label>
      <div className="workspace-actions"><button className="button dark">Apply filters</button>
        {params.size > 0 && <a className="text-link" href="/businesses/">Clear all filters</a>}</div>
    </form>
    <nav className="alphabet-filter" aria-label="Filter by first letter">
      {['', ...alphabet].map(letter => <a key={letter} href={letterLink(letter)}
        aria-current={(params.get('letter') || '') === letter ? 'true' : undefined}>{letter || 'All'}</a>)}
    </nav>
    {page.error && <p className="notice" role="alert">{page.error} <button className="text-link" onClick={page.retry}>Try again</button></p>}
    {!page.data && !page.error && <p role="status" className="loading-line">Loading businesses…</p>}
    {page.data && <p className="az-count">{page.data.count === 0 ? 'No businesses match these filters.' : (
      page.data.count + (page.data.count === 1 ? ' business' : ' businesses')
    )}</p>}
    <ul className="az-results">{page.data?.results.map(store => {
      const details = [categoryLabels.get(store.category), [store.city, store.province].filter(Boolean).join(', ')].filter(Boolean)
      return <li key={store.id}><a href={businessLink(store)}>
        <span><strong>{store.name}</strong>{store.has_promotions && <span className="promo-badge">Promo</span>}{details.length > 0 && <small>{details.join(' · ')}</small>}</span>
        <ArrowRight size={18} aria-hidden="true"/>
      </a></li>
    })}</ul>
    {page.data?.next && <button className="button outline load-more" onClick={page.loadMore} disabled={page.more}>
      {page.more ? 'Loading…' : 'Load more businesses'}
    </button>}
  </section>
}

function Discover({ onFavorite, saved, browse, category, filters, categories }) {
  const query = browse ? filters.get('search') || '' : ''
  const province = browse ? filters.get('province') || '' : ''
  const city = browse ? filters.get('city') || '' : ''
  const [input, setInput] = useState(query)
  const params = new URLSearchParams()
  if (query) params.set('search', query)
  if (category) params.set('category', category)
  if (province) params.set('province', province)
  if (city) params.set('city', city)
  const page = usePage('/stores/' + (params.size ? '?' + params : ''), request)
  const promotions = usePage(!browse ? '/directory/promotions/' : null, request)
  const showPromotions = Boolean(promotions.data?.results.length) && !promotions.error
  const premium = usePage(!browse ? '/stores/?premium=1' : null, request)
  const selectedCategory = categories.data?.results.find(item => item.slug === category)
  const Heading = browse ? 'h1' : 'h2'
  function search(event) {
    event.preventDefault()
    window.location.assign(browseLink({ category, search: input.trim(), province, city }))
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
        <div className="workspace-actions hero-links"><NearbyBusinesses search={input.trim()}/>
          <a className="list-business-link" href="/dashboard/business/">List your business <ArrowRight size={16}/></a>
          {showPromotions && <a className="list-business-link" href="#home-promotions" onClick={event => { event.preventDefault(); document.getElementById('home-promotions')?.focus() }}>Promotions <ArrowDown size={16}/></a>}</div>
      </section>
      {showPromotions && <section id="home-promotions" className="directory homepage-promotions" tabIndex={-1} aria-labelledby="home-promotions-heading">
        <h2 id="home-promotions-heading">Business promotions</h2>
        <PromotionCarousel page={promotions} home/>
      </section>}
      <Categories page={categories} compact/>
      <section className="city-links" aria-label="Browse businesses by city">
        <h2>Browse by city</h2>
        <div className="workspace-actions">{directoryCities.slice(0, 10).map(([cityName, provinceName]) =>
          <a className="button outline" key={cityName} href={browseLink({ city: cityName, province: provinceName })}>{cityName}</a>,
        )}</div>
      </section>
      <PremiumBusinesses page={premium} saved={saved} onFavorite={onFavorite}/>
    </>}
    <section className="directory">
      <div className="section-heading">
        <div><span className="eyebrow"><span className="dot"/> THE DIRECTORY</span><Heading>{selectedCategory?.name || (query ? 'Search results' : browse ? 'Businesses' : 'Explore businesses')}{city || province ? ' in ' + (city || province) : ''}</Heading></div>
        {!browse && <a className="text-link" href="/directory/">Browse directory <ArrowRight size={17}/></a>}
      </div>
      {category && <a className="text-link category-back" href="/#categories"><ArrowLeft size={16}/> All categories</a>}
      {browse && <form className="search browse-search" onSubmit={search}><Search size={19}/><input aria-label="Search businesses" placeholder="Search by name or service" value={input} onChange={event => setInput(event.target.value)}/><button className="button coral">Search</button></form>}
      {browse && <form className="location-filters" onSubmit={event => {
        event.preventDefault()
        const fields = new FormData(event.currentTarget)
        window.location.assign(browseLink({ category, search: query,
          province: fields.get('province'), city: fields.get('city').trim(),
        }))
      }}>
        <label>Province<select name="province" aria-label="Filter by province" defaultValue={province}>
          <option value="">All provinces</option>{provinces.map(name => <option key={name}>{name}</option>)}
        </select></label>
        <label>Town or city<input name="city" defaultValue={city} placeholder="All towns and cities"/></label>
        <button className="button outline">Apply location</button>
      </form>}
      {query && <p className="query-label">Showing results for “{query}” <a className="text-link" href={browseLink({ category, province, city })}>Clear search</a></p>}
      {(province || city) && <p className="query-label">Location: {[city, province].filter(Boolean).join(', ')} <a className="text-link" href={browseLink({ category, search: query })}>Clear location</a></p>}
      <StoreResults page={page} saved={saved} onFavorite={onFavorite} empty={query || city || province ? 'No businesses match your search.' : category ? 'No published businesses in this category yet.' : 'There are no published businesses to browse yet.'}/>
    </section>
  </>
}

function NearbyBusinesses({ search }) {
  const [status, setStatus] = useState('')
  const [busy, setBusy] = useState(false)
  function locate() {
    setStatus('')
    if (!navigator.geolocation) { setStatus('Location is unavailable. Choose a city below.'); return }
    setBusy(true)
    navigator.geolocation.getCurrentPosition(({ coords }) => {
      setBusy(false)
      const location = closestCity(coords)
      if (location) window.location.assign(browseLink({ ...location, search }))
      else setStatus('We could not match your location to a supported city. Choose one below or search the directory.')
    }, () => {
      setBusy(false)
      setStatus('Location was unavailable. Choose a city below or search the directory.')
    }, { maximumAge: 300000, timeout: 8000 })
  }
  return <div>
    <button className="button outline" type="button" disabled={busy} onClick={locate}><MapPin size={16}/>{busy ? 'Finding your city…' : 'Use my location'}</button>
    {status && <p role="status">{status}</p>}
  </div>
}

function Categories({ page, compact = false }) {
  const rows = page.data?.results || []
  const roots = rows.filter(item => item.parent === null)
  return <section className={compact ? 'directory category-directory' : 'inner-page category-directory'}>
    <div className="section-heading">
      {compact ? <h2>Browse categories</h2> : <h1>Business categories</h1>}
      {compact && <a className="text-link" href="/#categories">All categories <ArrowRight size={17}/></a>}
    </div>
    {page.error && <p className="notice" role="alert">{page.error} <button className="text-link" onClick={page.retry}>Try again</button></p>}
    {!page.data && !page.error && <p role="status" className="loading-line">Loading categories…</p>}
    {page.data && !roots.length && <p>No categories are available yet.</p>}
    <div className="category-grid">
      {(compact ? roots.slice(0, 8) : roots).map(category => <article className="category-card" key={category.id}>
        <a className="category-cover" href={browseLink({ category: category.slug })}>
          <DirectoryImage src={category.image} fallback={categoryPhoto(category.slug)}/>
          <span>{category.name} <ArrowRight size={16}/></span>
        </a>
        {!compact && <div className="category-details">
          {category.description && <p>{category.description}</p>}
          <div className="category-children">{rows.filter(item => item.parent === category.id).map(item =>
            <a key={item.id} href={browseLink({ category: item.slug })}>{item.name}</a>
          )}</div>
        </div>}
      </article>)}
    </div>
  </section>
}

function BusinessWorkspace({ client, categories, summary }) {
  const businesses = usePage('/directory/my-businesses/', client)
  const [editing, setEditing] = useState(null)
  const [showForm, setShowForm] = useState(false)
  const [editorVersion, setEditorVersion] = useState(0)
  const [message, setMessage] = useState('')
  const [selectedStoreId, setSelectedStoreId] = useState('')
  const [tool, setTool] = useState(null)
  const listingStore = tool?.panel === 'catalogue' ? tool.store : null
  const hoursStore = tool?.panel === 'hours' ? tool.store : null
  const billingStore = tool?.panel === 'billing' ? tool.store : null
  const supportStore = tool?.panel === 'support' ? tool.store : null
  const promotionStore = tool?.panel === 'promotions' ? tool.store : null
  const teamStore = tool?.panel === 'team' ? tool.store : null

  const billingReturn = new URLSearchParams(window.location.search).get('billing')
  function open(business) {
    setTool({ panel: 'businesses' })
    setEditing(business); setEditorVersion(value => value + 1); setShowForm(true); setMessage('')
  }
  function openTool(panel, store) {
    setShowForm(false)
    setTool(current => current?.panel === panel && current.store?.id === store?.id ? null : { panel, store })
  }
  const rows = businesses.data?.results || []
  const pending = rows.filter(store => store.directory_review_state === 'SUBMITTED')
  if (rows.length && pending.length === rows.length && !businesses.data?.next) {
    return <section className="empty pending-application">
      <Store size={30}/><h2>Pending approval</h2>
      <p>{pending.map(store => store.name).join(', ')}</p>
      <p>Your application is with Mzansi. Check this dashboard for the review outcome.</p>
      {message && <p className="notice" role="status">{message}</p>}
      {['return', 'cancelled'].includes(billingReturn) && <p>Check billing to see whether the provider confirmed your payment.</p>}
      <div className="workspace-actions">{pending.map(store => <button type="button" className="button outline" key={store.id}
        onClick={() => openTool('billing', store)}>{pending.length === 1 ? 'Manage billing' : 'Billing for ' + store.name}</button>)}</div>
      {billingStore && <OwnerBilling key={billingStore.id} store={billingStore} client={client} close={() => setTool(null)}/>}
      <button className="button outline" onClick={businesses.retry}>Refresh application status</button>
      <a className="text-link" href="/directory/">Browse businesses</a>
    </section>
  }
  const published = rows.filter(store => store.status === 'ACTIVE')
  const selected = published.find(store => store.id === selectedStoreId) || published[0]
  const view = tool?.panel || 'overview'
  const tabs = [
    ['overview', 'Overview'], ['businesses', 'Business profiles'], ['catalogue', 'Catalogue'],
    ['promotions', 'Promotions'], ['team', 'Employees'], ['hours', 'Hours'],
    ['billing', 'Billing'], ['support', 'Support'],
  ]
  return <div className={'workspace-layout' + (selected ? ' with-sidebar' : '')} data-view={view}>
    {selected && <aside className="business-sidebar" aria-label="Business tools">
      {published.length > 1 ? <label>Business<select value={selected.id} onChange={event => {
        setTool(null); setShowForm(false); setSelectedStoreId(event.target.value)
      }}>{published.map(store => <option key={store.id} value={store.id}>{store.name}</option>)}</select></label> :
        <strong>{selected.name}</strong>}
      <label className="section-picker">Business section
        <select value={view} onChange={e => {
          const panel = e.target.value
          if (panel === 'messages') { window.location.href = '/#messages'; return }
          setShowForm(false)
          setTool(panel === 'overview' ? null : {panel, store: selected})
        }}>
          {tabs.map(([id,label]) => <option key={id} value={id}>{label}</option>)}
          <option value="messages">Messages</option>
        </select>
      </label>
      <nav className="owner-tool-nav" aria-label="Business dashboard sections">
        {tabs.map(([panel, label]) => <button type="button" className="button outline" key={panel}
          aria-current={view === panel ? 'page' : undefined} onClick={() => {
            setShowForm(false)
            setTool(panel === 'overview' ? null : { panel, store: selected })
          }}><ToolIcon name={panel}/>{label}</button>)}
        <a className="button outline" href="/#messages"><MessageCircle size={18}/>Messages</a>
      </nav>
    </aside>}
    <div className="business-workspace">
    <div className="workspace-actions business-workspace-actions">
      <h2>{tabs.find(([id]) => id === view)?.[1]}</h2>
      <button className="button dark" type="button" onClick={() => open(null)}>Add business</button>
      <a className="button outline" href="/#messages"><MessageCircle size={17}/> Open inbox</a>
    </div>
    {(!tool || tool.panel === 'businesses') && <section className="workspace-overview"><SummaryCards cards={[
      ['Live stores', summary.data?.live], ['Drafts', summary.data?.drafts],
      ['In review', summary.data?.submitted], ['Catalog listings', summary.data?.listings],
    ]}/>
    <ActivityPanel client={client}/></section>}
    {['return', 'cancelled'].includes(billingReturn) && <p className="notice" role="status">You returned from checkout. Open Billing for your business to check payment confirmation.</p>}
    {summary.error && <p role="alert">{summary.error} <button className="text-link" onClick={summary.retry}>Retry summary</button></p>}
    <section className="workspace-businesses" hidden={!!tool && view !== "businesses"}>
    <p>Manage your directory profiles and business photos.</p>
    {message && <p className="notice" role="status">{message}</p>}
    {businesses.error && <p className="notice" role="alert">{businesses.error} <button className="text-link" onClick={businesses.retry}>Try again</button></p>}
    {!businesses.data && !businesses.error && <p role="status" className="loading-line">Loading your businesses…</p>}
    {businesses.data?.results.length === 0 && !showForm && <div className="empty"><Store size={24}/><p>Add a business to create your first listing.</p></div>}
    {businesses.data?.results.map(store => <div className="owner-row" key={store.id}>
      <div><strong>{store.name}</strong><p>{store.status === 'DRAFT'
        ? store.directory_review_state === 'CHANGES' ? 'Changes requested'
          : store.directory_review_state === 'REJECTED' ? 'Application rejected'
          : store.directory_submitted_at ? 'Submitted for review' : 'Draft · Unpublished'
        : store.status.toLowerCase()}</p>{store.directory_review_note && <p>{store.directory_review_note}</p>}
        {store.status === 'DRAFT' && ['DRAFT', 'CHANGES'].includes(store.directory_review_state) && store.missing_for_review?.length > 0 &&
          <p>Still needed: {store.missing_for_review.join(', ')}.</p>}</div>
      {store.directory_review_state === 'SUBMITTED' ? <button className="button outline" type="button"
        aria-expanded={billingStore?.id === store.id} onClick={() => openTool('billing', store)}>Manage billing</button> : <div className="workspace-actions">
        <button className="button outline" disabled={store.directory_review_state === 'SUBMITTED'} onClick={() => open(store)}>Edit profile</button>
        <button className="button outline" disabled={store.directory_review_state === 'SUBMITTED'} aria-expanded={hoursStore?.id === store.id} onClick={() => openTool('hours', store)}>Opening hours</button>
        <button className="button outline" onClick={() => openTool('catalogue', store)}>Manage listings</button>
        <button className="button outline" aria-expanded={billingStore?.id === store.id} onClick={() => openTool('billing', store)}>Billing</button>
        {store.status === 'DRAFT' && (!store.directory_submitted_at || store.directory_review_state === 'CHANGES') && <button className="button dark" onClick={() => open(store)}>{store.directory_review_state === 'CHANGES' ? 'Review and resubmit' : 'Review and submit'}</button>}
      </div>}
    </div>)}
    {businesses.data?.next && <button className="button outline" disabled={businesses.more} onClick={businesses.loadMore}>Load more</button>}
    {showForm && <BusinessForm key={editorVersion} store={editing} categories={categories.data?.results || []} client={client}
      onSave={(store, created) => { setEditing(store); businesses.retry(); summary.retry(); setMessage(created ? 'Business draft created.' : 'Business updated.') }}
      onSubmitted={(billingMessage, eftStore) => { if (eftStore) setTool({panel:'billing', store:eftStore}); setShowForm(false); businesses.retry(); summary.retry(); setMessage(billingMessage || 'Application submitted for approval.') }}
      onClose={() => setShowForm(false)}/>}
    </section>
    {teamStore && <OwnerTeam key={teamStore.id} store={teamStore} client={client}/>}
    {promotionStore && <OwnerPromotions key={promotionStore.id} store={promotionStore} client={client}/>}
    {supportStore && <section className="business-editor">
      <div className="section-heading"><h2>Chat with Mzansi</h2><button className="button outline" onClick={() => setTool(null)}>Close chat</button></div>
      <SupportThread key={supportStore.id} path={'/directory/my-businesses/' + supportStore.id + '/support/'} client={client}/>
    </section>}
    {billingStore && <OwnerBilling key={billingStore.id} store={billingStore} client={client} close={() => setTool(null)}/>}
    {hoursStore && <OwnerHours key={hoursStore.id} store={hoursStore} client={client} close={() => setTool(null)}/>}
    {listingStore && <ManageListings key={listingStore.id} store={listingStore} client={client} close={() => { setTool(null); summary.retry() }}/>}
    </div>
  </div>
}

function OwnerTeam({ store, client }) {
  const page = usePage('/directory/my-businesses/' + store.id + '/team/', client)
  return <section className="business-editor">
    <h2>Employees at {store.name}</h2>
    {page.error && <p role="alert">{page.error} <button className="text-link" onClick={page.retry}>Retry</button></p>}
    {!page.data && !page.error && <p role="status" className="loading-line">Loading team…</p>}
    {page.data?.count === 0 && <p>No team members yet.</p>}
    {page.data?.results.map(person => <div className="owner-row" key={person.id}>
      <div><strong>{person.name || person.email}</strong>{person.name && <p>{person.email}</p>}</div>
      <p>{person.role.toLowerCase().replaceAll('_', ' ')} · {person.status.toLowerCase()}</p>
    </div>)}
    {page.data?.next && <button className="button outline" disabled={page.more} onClick={page.loadMore}>More team members</button>}
  </section>
}

function OwnerPromotions({ store, client }) {
  const path = '/directory/my-businesses/' + store.id + '/promotions/'
  const page = usePage(path, client)
  return <PromotionEditor path={path} client={client} page={page}/>
}

function OwnerBilling({ store, client, close }) {
  const page = usePage('/directory/my-businesses/' + store.id + '/billing/', client)
  return <BusinessBilling store={store} page={page} client={client} close={close}/>
}

function OwnerHours({ store, client, close }) {
  const page = usePage('/directory/my-businesses/' + store.id + '/hours/', client)
  return <HoursEditor store={store} page={page} client={client} close={close}/>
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
  const [cropping, setCropping] = useState(false)
  useEffect(() => {
    setCropping(false)
    if (!selected) { setPreview(''); return }
    const url = URL.createObjectURL(selected)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [selected])
  const label = field === 'logo' ? 'Business logo' : field === 'listing' ? 'Listing photo' : 'Cover photo'
  return <div className="photo-picker">
    <label className="photo-picker-label">
      <span className={'owner-media-image ' + field}><DirectoryImage src={preview || existing} lazy={false}/></span>
      <span><ImagePlus size={17}/> {label}</span>
      <input aria-label={label} type="file" disabled={disabled} accept="image/jpeg,image/png,image/webp,image/gif"
        onChange={event => { const file = event.target.files[0]; if (file) onSelect(field, file); event.target.value = '' }}/>
    </label>
    {selected && <div className="photo-selection"><span>{selected.name}</span><button type="button" className="text-link" disabled={disabled || !preview} onClick={() => setCropping(value => !value)}>Crop photo</button><button type="button" className="text-link" disabled={disabled} onClick={() => onSelect(field, null)}>Clear selection</button></div>}
    {cropping && preview && <ImageCrop key={preview} field={field} source={preview} onApply={file => onSelect(field, file)} onClose={() => setCropping(false)}/>}
  </div>
}

const applicationSteps = ['Public listing', 'Photos', 'Location and contact', 'Legal business details', 'Verification documents', 'Choose a plan']
const verificationFields = [
  ['OWNER_ID', 'Owner or representative ID'],
  ['COMPANY_REGISTRATION', 'Company registration'],
  ['PROOF_OF_ADDRESS', 'Proof of address'],
]

function BusinessForm({ store, categories, client, onSave, onSubmitted, onClose }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [files, setFiles] = useState({})
  const [step, setStep] = useState(0)
  const [documents, setDocuments] = useState({})
  const [card, setCard] = useState(false)
  const [planCode, setPlanCode] = useState('')
  const [agreed, setAgreed] = useState(false)
  const [authorized, setAuthorized] = useState(false)
  const wizard = !store || store.status === 'DRAFT'
  const lastStep = step === applicationSteps.length - 1
  const plans = usePage(wizard ? '/directory/business-plans/' : null, request)
  const offers = plans.data?.offers || []
  const eft = plans.data?.eft_enabled && (!card || !plans.data.card_enabled)
  const plan = offers.find(offer => offer.code === planCode)
  const verificationPath = store?.verification_application
    ? '/seller/onboarding/' + store.verification_application + '/documents/' : null
  const previousDocuments = usePage(wizard ? verificationPath : null, client)


  function validateStep(form, index) {
    const group = form.querySelectorAll('.business-form-section')[index]
    return [...group.elements].every(field => !field.willValidate || field.reportValidity())
  }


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
    const form = event.currentTarget
    if (wizard && !validateStep(form, step)) return
    if (wizard && !lastStep) { setStep(step + 1); return }
    const data = Object.fromEntries(new FormData(form))
    const submitForReview = wizard && event.nativeEvent.submitter?.value === 'submit'
    if (submitForReview && !authorized) {
      setError('Confirm that you own this business or have permission to register it.')
      return
    }
    if (submitForReview && planCode && (!plan || !agreed)) {
      setError('Confirm the monthly plan and price before continuing to checkout.')
      return
    }
    if (submitForReview && (!data.description.trim() || !data.city.trim() || !data.province ||
        !(data.support_email.trim() || data.support_phone.trim()))) {
      setError('Add a description, town or city, province, and public email or phone before submitting.')
      return
    }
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
      for (const [type, file] of Object.entries(documents)) {
        if (!file) continue
        const upload = new FormData()
        upload.set('document_type', type)
        upload.set('file', file)
        try {
          if (!saved.verification_application) throw new Error('This business has no verification record. Contact Mzansi support.')
          await client('/seller/onboarding/' + saved.verification_application + '/documents/', { method: 'POST', body: upload })
          setDocuments(current => ({ ...current, [type]: null }))
        } catch (failure) {
          failed.push(verificationFields.find(([key]) => key === type)[1] + ' upload failed. ' + failure.message)
        }
      }
      onSave(saved, !store)
      if (failed.length) {
        setError(failed.join(' ') + ' Your profile was saved as a draft. Retry before submitting.')
        return
      }
      if (submitForReview) {
        await client('/directory/my-businesses/' + saved.id + '/submit/', { method: 'POST', body: { authorized_representative: authorized } })
        if (plan) {
          try {
            const billing = await client('/directory/my-businesses/' + saved.id + '/billing/', {
              method: 'POST', body: { action: eft ? 'EFT' : 'ENROL', plan_code: plan.code, amount: plan.monthly_price },
            })
            if (billing.billing?.eft) {
              onSubmitted('Application submitted. Open Manage billing for your EFT reference and bank details.', saved)
              return
            }
            openCheckout(billing.checkout_form)
          } catch (failure) {
            onSubmitted('Application submitted. Hosted checkout could not start. Open Manage billing for this business. ' + failure.message)
            return
          }
        }
        onSubmitted()
      }
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  return <section className="business-editor">
    <div className="section-heading"><h2>{store ? 'Edit business' : 'Register your business'}</h2>
      <button className="icon-button" aria-label="Close business form" disabled={busy} onClick={onClose}><X size={19}/></button>
    </div>
    {wizard && <p className="application-progress" role="status">Step {step + 1} of {applicationSteps.length} · {applicationSteps[step]}</p>}
    <form noValidate={wizard} onSubmit={save}>
      <fieldset className="business-form-section" hidden={wizard && step !== 0}>
        <legend>Public listing</legend>
        <div className="contact-fields">
          <label>Business display name<input name="name" required maxLength={255} defaultValue={store?.name}/></label>
          <label>Category<select name="category" aria-label="Category" required defaultValue={store?.category || ''}>
            <option value="" disabled>Choose a category</option>
            {categories.filter(category => category.parent === null).map(category => <optgroup label={category.name} key={category.id}>
              <option value={category.slug}>{category.name} (general)</option>
              {categories.filter(child => child.parent === category.id).map(child => <option value={child.slug} key={child.id}>{child.name}</option>)}
            </optgroup>)}
          </select></label>
        </div>
        <label>Store type<select name="directory_type" aria-label="Store type" required defaultValue={store?.directory_type || ''}>
          <option value="" disabled>Choose a store type</option><option value="SHOP">Shop</option>
          <option value="SERVICES">Service business</option><option value="RESTAURANT">Food and hospitality</option>
          <option value="MIXED">Products and services</option>
        </select></label>
        <label>Short summary<input name="short_description" maxLength={300} defaultValue={store?.short_description} placeholder="A brief introduction for your directory card"/></label>
        <label>About your business<textarea name="description" rows={4} maxLength={2000} defaultValue={store?.description}/></label>
      </fieldset>
      <fieldset className="business-form-section" hidden={wizard && step !== 1}>
        <legend>Photos</legend>
        <p>Choose a logo and cover photo. JPG, PNG, WebP or GIF, up to 10 MB each.</p>
        <div className="owner-media">{['logo', 'banner'].map(field => <ImagePicker key={field} field={field}
          existing={store?.[field]} selected={files[field]} disabled={busy} onSelect={selectImage}/>)}</div>
      </fieldset>
      <fieldset className="business-form-section" hidden={wizard && step !== 2}>
        <legend>Location and contact</legend>
        <label>Public street address<input name="street_address" maxLength={255} defaultValue={store?.street_address} placeholder="Street number, street name and suburb"/>
          <small>Leave blank for a service-area or online business. Add an address only if you want it shown publicly.</small></label>
        <div className="contact-fields">
          <label>Town or city<input name="city" maxLength={150} defaultValue={store?.city}/></label>
          <label>Province<select name="province" aria-label="Province" defaultValue={store?.province || ''}>
            <option value="">Choose a province</option>
            {provinces.map(name => <option key={name}>{name}</option>)}
          </select></label>
          <label>Public email<input name="support_email" type="email" defaultValue={store?.support_email}/></label>
          <label>Public phone<input name="support_phone" type="tel" maxLength={32} defaultValue={store?.support_phone}/></label>
        </div>
        <label>Public WhatsApp number<input name="whatsapp_number" type="tel" maxLength={32} placeholder="+27 82 123 4567" defaultValue={store?.whatsapp_number}/><small>Leave blank to hide the WhatsApp button.</small></label>
        <label>Website<input name="website_url" type="url" maxLength={200} placeholder="https://example.co.za" defaultValue={store?.website_url}/></label>
      </fieldset>
      <fieldset className="business-form-section" hidden={wizard && step !== 3}>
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
      {wizard && <>
        <fieldset className="business-form-section" hidden={step !== 4} disabled={busy}>
          <legend>Verification documents</legend>
          <p>Optional for directory review. Files are stored privately and scanned before reviewers can open them. Upload PDFs or images up to 20 MB each.</p>
          {verificationFields.map(([type, label]) => <label key={type}>{label}
            <input type="file" accept="application/pdf,image/jpeg,image/png,image/webp,image/gif"
              onChange={event => {
                const file = event.target.files[0]
                event.target.value = ''
                if (!file) return
                if (file.size > 20 * 1024 * 1024) { setError('Choose a verification file under 20 MB.'); return }
                setError('')
                setDocuments(current => ({ ...current, [type]: file }))
              }}/>
            {documents[type] && <small>{documents[type].name} <button type="button" className="text-link"
              onClick={() => setDocuments(current => ({ ...current, [type]: null }))}>Remove</button></small>}
          </label>)}
          {previousDocuments.error && <p role="alert">{previousDocuments.error}</p>}
          {previousDocuments.data?.length > 0 && <ul>{previousDocuments.data.map(document =>
            <li key={document.id}>{document.document_type_display} · {document.status.toLowerCase().replaceAll('_', ' ')}</li>)}</ul>}
        </fieldset>
        <fieldset className="business-form-section" hidden={step !== 5} disabled={busy}>
          <legend>Choose a plan</legend>
          <label className="inline-check"><input type="checkbox" checked={authorized} onChange={event => setAuthorized(event.target.checked)}/>
            <span>I own this business or have permission to register it on Mzansi.</span></label>
          <label>Business plan<select value={planCode} onChange={event => { setPlanCode(event.target.value); setAgreed(false); setError('') }}>
            <option value="">Free directory listing</option>
            {offers.map(offer => <option value={offer.code} key={offer.code}>
              {offer.name} · {priceFormatter.format(Number(offer.monthly_price))} per month
            </option>)}
          </select></label>
          {plans.error && <p role="alert">Plans could not load. <button type="button" className="text-link" onClick={plans.retry}>Retry</button></p>}
          {!plans.error && !plans.data && <p role="status" className="loading-line">Loading paid plans…</p>}
          {plans.data && !offers.length && <p>Paid plans are temporarily unavailable. You can submit a free listing and upgrade from Billing when checkout is enabled.</p>}
          {plan && <>
            <Method options={plans.data} card={card} choose={v => { setCard(v); setAgreed(false) }}/>
            {eft ? <p>Pay by EFT for one month from confirmation. No automatic renewal. Your listing still needs approval.</p> : <p>{plans.data?.sandbox ? 'Test mode uses test cards and charges no real money.' : 'Billing starts immediately and then monthly until you cancel.'} Your listing still needs approval before it appears in the directory. Enter card details on the secure checkout page.</p>}
            <label className="inline-check"><input type="checkbox" checked={agreed} onChange={event => setAgreed(event.target.checked)}/>
              <span>I agree to {eft ? "one month by EFT" : "monthly billing"} and <a href="/subscription-terms/" target="_blank" rel="noreferrer">subscription terms</a>.</span></label>
          </>}
        </fieldset>
      </>}
      {error && <p className="notice" role="alert">{error}</p>}
      <div className="workspace-actions">
        {wizard && step > 0 && <button type="button" className="button outline" disabled={busy} onClick={() => { setError(''); setStep(step - 1) }}>Back</button>}
        {!wizard && <button className="button dark" disabled={busy}>{busy ? 'Saving…' : 'Save changes'}</button>}
        {wizard && !lastStep && <button className="button dark" disabled={busy}>Continue</button>}
        {wizard && lastStep && <>
          <button className="button dark" value="submit" disabled={busy}>{busy ? 'Saving…' : plan ? eft ? 'Submit and get EFT details' : 'Submit and continue to checkout' : 'Submit application'}</button>
          <button className="button outline" value="draft" disabled={busy}>Save draft</button>
        </>}
      </div>
    </form>
  </section>
}

const priceFormatter = new Intl.NumberFormat('en-ZA', { style: 'currency', currency: 'ZAR' })

function ListingPrice({ item }) {
  if (item.price_type === 'QUOTE') return <strong>Ask for a quote</strong>
  return <strong>{item.price_type === 'FROM' ? 'From ' : ''}{priceFormatter.format(Number(item.price))}</strong>
}

function PublicListings({ slug, wishlist, toggleWishlist }) {
  const page = usePage('/directory/stores/' + encodeURIComponent(slug) + '/listings/', request)
  if (page.data && !page.data.results.length) return null
  return <section className="directory business-catalog">
    <h2>Products and services</h2>
    <ListingResults page={page} wishlist={wishlist} toggleWishlist={toggleWishlist}/>
  </section>
}

function ListingResults({ page, wishlist, toggleWishlist, showStore = false }) {
  if (page.error) return <p className="notice" role="alert">{page.error} <button className="text-link" onClick={page.retry}>Retry</button></p>
  if (!page.data) return <p role="status" className="loading-line">Loading products and services…</p>
  if (!page.data.results.length) return <div className="empty"><Bookmark size={24}/><p>Save products and services from business catalogues to find them here.</p><a href="/directory/" className="text-link">Browse businesses</a></div>
  return <>
    <div className="cards">{page.data.results.map(item => <article className="card" key={item.id}>
      <div className="card-image"><DirectoryImage src={item.image}/></div>
      <WishlistButton item={item} selected={wishlist.data?.results.some(result => result.id === item.id) || false} toggle={toggleWishlist}/>
      <div className="listing-copy"><h3>{item.name}</h3>
        {showStore && <a className="text-link" href={businessLink(item.store)}>{item.store.name}</a>}
        <p>{item.description}</p><ListingPrice item={item}/></div>
    </article>)}</div>
    {page.data.next && <button className="button outline load-more" disabled={page.more} onClick={page.loadMore}>More listings</button>}
  </>
}

function WishlistButton({ item, selected, toggle }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function save() {
    setBusy(true)
    setError('')
    try { await toggle(item, selected) } catch (failure) { setError(failure.message) } finally { setBusy(false) }
  }
  return <div className="favorite-action">
    <button className={'icon-button' + (selected ? ' selected' : '')} disabled={busy} aria-pressed={selected}
      aria-label={(selected ? 'Remove from wishlist: ' : 'Save to wishlist: ') + item.name} onClick={save}>
      <Bookmark size={20} fill={selected ? 'currentColor' : 'none'}/>
    </button>
    {error && <span className="favorite-error" role="alert">{error}</span>}
  </div>
}

function ManageListings({ store, client, close }) {
  const path = '/directory/my-businesses/' + store.id + '/listings/'
  const page = usePage(path, client)
  const [editing, setEditing] = useState(null)
  const [selectedImage, setSelectedImage] = useState(null)
  const [priceType, setPriceType] = useState('FIXED')
  const [listingType, setListingType] = useState('PRODUCT')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [confirmDelete, setConfirmDelete] = useState(null)
  function open(item) {
    setListingType(item.listing_type || 'PRODUCT'); setEditing(item); setPriceType(item.price_type || 'FIXED'); setSelectedImage(null); setError('')
  }
  async function save(event) {
    event.preventDefault(); setBusy(true); setError('')
    const body = new FormData(event.currentTarget)
    if (selectedImage) body.set('image', selectedImage)
    else body.delete('image')
    body.set('is_visible', String(event.currentTarget.elements.is_visible.checked))
    try {
      await client(path + (editing.id ? editing.id + '/' : ''), { method: editing.id ? 'PATCH' : 'POST', body })
      setEditing(null); page.retry()
    } catch (failure) { setError(failure.message) } finally { setBusy(false) }
  }
  return <section className="business-editor">
    <div className="section-heading"><h2>{store.name} listings</h2><button className="icon-button" aria-label="Close listings" onClick={close}><X size={19}/></button></div>
    <button className="button dark" onClick={() => open({})}>Add listing</button>
    {page.error && <p role="alert">{page.error} <button className="text-link" onClick={page.retry}>Retry</button></p>}
    {page.data?.results.length === 0 && <p className="notice">Add a product or service to show visitors what you offer.</p>}
    {page.data?.results.map(item => <div className="owner-row" key={item.id}>
      <div><strong>{item.name}</strong><p><ListingPrice item={item}/> · {item.is_visible ? 'Visible on a published store' : 'Hidden'}</p>{store.inventory_enabled && item.stock_quantity !== null && item.stock_quantity !== undefined && <p>{item.stock_quantity} in stock</p>}</div>
      <div className="workspace-actions">
        <button className="button outline" disabled={busy} onClick={() => open(item)}>Edit</button>
        {confirmDelete === item.id ? <>
          <button className="button outline" disabled={busy} onClick={async () => {
            setBusy(true); setError('')
            try {
              await client(path + item.id + '/', {method:'DELETE'})
              if (editing?.id === item.id) setEditing(null)
              setConfirmDelete(null); page.retry()
            } catch (failure) { setError(failure.message) } finally { setBusy(false) }
          }}>Confirm deletion</button>
          <button className="text-link" onClick={() => setConfirmDelete(null)}>Cancel</button>
        </> : <button className="text-link" disabled={busy} onClick={() => setConfirmDelete(item.id)}>Delete</button>}
      </div>
    </div>)}
    {page.data?.next && <button className="button outline" disabled={page.more} onClick={page.loadMore}>Load more</button>}
    {editing && <form className="listing-editor" key={editing.id || 'new'} onSubmit={save}>
      <label>Listing name<input name="name" required maxLength={160} defaultValue={editing.name}/></label>
      <label>Description<textarea name="description" rows={4} maxLength={2000} defaultValue={editing.description}/></label>
      <div className="contact-fields">
        <label>Listing type<select name="listing_type" value={listingType} onChange={event => setListingType(event.target.value)}>
          <option value="PRODUCT">Product</option><option value="SERVICE">Service</option>
        </select></label>
        <label>Price display<select name="price_type" value={priceType} onChange={event => setPriceType(event.target.value)}>
          <option value="FIXED">Fixed price</option><option value="FROM">Starting from</option><option value="QUOTE">Ask for a quote</option>
        </select></label>
        {store.inventory_enabled && listingType === 'PRODUCT' && <label>Stock quantity<input name="stock_quantity" type="number" min="0" max="2147483647" step="1" defaultValue={editing.stock_quantity ?? ''}/></label>}
        {priceType !== 'QUOTE' && <label>Price (ZAR)<input name="price" type="number" required min="0" step="0.01" max="99999999.99" defaultValue={editing.price}/></label>}
      </div>
      <ImagePicker field="listing" existing={editing.image} selected={selectedImage} disabled={busy} onSelect={(_, file) => setSelectedImage(file)}/>
      <label className="inline-check"><input type="checkbox" name="is_visible" defaultChecked={editing.is_visible ?? true}/> Show on the public business profile</label>
      <div className="workspace-actions"><button className="button dark" disabled={busy}>Save listing</button>
        <button type="button" className="text-link" onClick={() => setEditing(null)}>Cancel</button></div>
    </form>}
    {error && <p className="notice" role="alert">{error}</p>}
  </section>
}

function PremiumBusinesses({ page, saved, onFavorite }) {
  const track = useRef(null)
  const items = page.data?.results || []
  function move(direction) {
    const container = track.current
    const step = container.firstElementChild?.getBoundingClientRect().width || container.clientWidth
    container.scrollBy({ left: direction * (step + 16),
      behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' })
  }

  return <section className="directory premium-directory" aria-labelledby="premium-directory-title">
    <div className="section-heading">
      <h2 id="premium-directory-title">Explore premium businesses</h2>
      {items.length > 1 && <div className="workspace-actions">
        <button className="icon-button" type="button" aria-label="Previous premium business" onClick={() => move(-1)}><ArrowLeft size={18}/></button>
        <button className="icon-button" type="button" aria-label="Next premium business" onClick={() => move(1)}><ArrowRight size={18}/></button>
      </div>}
    </div>
    {page.error && <p className="notice" role="alert">Premium businesses could not load. <button className="text-link" onClick={page.retry}>Try again</button></p>}
    {!page.data && !page.error && <p role="status" className="loading-line">Loading premium businesses…</p>}
    {page.data && !items.length && <p>No premium businesses are listed yet.</p>}
    {items.length > 0 && <div className="premium-track" ref={track} tabIndex={0} aria-label="Premium business carousel">
      {items.map(store => <StoreCard key={store.id} store={store} saved={saved} onFavorite={onFavorite}/>)}
    </div>}
  </section>
}

function StoreCard({ store, saved, onFavorite }) {
  return <article className="card">
    <a className="card-image" href={businessLink(store)}><DirectoryImage src={store.banner} alternative={store.logo} fallback={categoryPhoto(store.category)}/></a>
    <FavoriteButton store={store} saved={saved} onFavorite={onFavorite}/>
    {store.has_promotions && <a className="card-promotions" href={promotionLink(store)} aria-label={'See promotions from ' + store.name}><span className="promo-badge">Promo</span><span>View offers</span><ArrowRight size={15} aria-hidden="true"/></a>}
    <a className="card-copy" href={businessLink(store)}><div><h3>{store.name}</h3><p>{store.short_description || store.vendor_name}</p></div><ArrowRight size={20}/></a>
  </article>
}

function StoreResults({ page, saved, onFavorite, empty }) {
  const items = page.data?.results || []
  return <>
    {page.error && <div className="notice" role="alert">{page.error} <button className="text-link" onClick={page.retry}>Try again</button></div>}
    {!page.data && !page.error && <div className="loading-grid" role="status" aria-label="Loading businesses"><i/><i/><i/></div>}
    {page.data && !items.length && <div className="empty"><Store size={25}/><p>{empty}</p></div>}
    <div className="cards">{items.map(store => <StoreCard key={store.id} store={store} saved={saved} onFavorite={onFavorite}/>)}</div>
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

function trackBusinessContact(slug, channel) {
  request('/directory/stores/' + encodeURIComponent(slug) + '/contact-event/', {
    method: 'POST', body: { channel }, keepalive: true,
  }).catch(() => {})
}

function Business({ slug, onFavorite, onChat, reportClient, reportSignIn, saved, wishlist, toggleWishlist }) {
  const page = usePage('/stores/' + slug + '/', request)
  const hours = usePage(page.data?.slug === slug ? '/directory/stores/' + slug + '/hours/' : null, request)
  const promotions = usePage(page.data?.slug === slug ? '/directory/stores/' + slug + '/promotions/' : null, request)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const store = page.data
  const promotionSection = useRef(null)
  const requestedPromotions = new URLSearchParams(window.location.search).get('section') === 'promotions'
  const hasPromotions = Boolean(promotions.data?.results.length)
  const canFocusPromotions = Boolean(store && (promotions.data || promotions.error))
  useEffect(() => {
    if (requestedPromotions && canFocusPromotions) promotionSection.current?.focus()
  }, [requestedPromotions, canFocusPromotions])

  return <section className="inner-page business-profile">
    <a className="text-link" href="/businesses/"><ArrowLeft size={18}/> All businesses</a>
    {page.errorStatus === 404 ? <p className="notice" role="alert">This business listing is unavailable.</p> : page.error &&
      <p className="notice" role="alert">{page.error} <button className="text-link" onClick={page.retry}>Try again</button></p>}
    {!store && !page.error && <p role="status" className="loading-line">Loading business…</p>}
    {store && <article className="profile">
      <div className="profile-banner"><DirectoryImage src={store.banner} fallback={categoryPhoto(store.category)} lazy={false}/></div>
      <div className="profile-content">
        <div className="profile-heading"><span className="profile-icon"><DirectoryImage src={store.logo}/></span>
          <div><h1>{store.name}</h1>
          {(store.has_promotions || hasPromotions) && <button className="promo-badge profile-promo" type="button"
            aria-label="Promo: View current promotions" onClick={() => promotionSection.current?.focus()}>
            Promo <ArrowDown size={14} aria-hidden="true"/>
          </button>}
          {store.short_description && <p>{store.short_description}</p>}
          {(store.city || store.province) && <a className="profile-location text-link" href={browseLink({ city: store.city, province: store.province })}><MapPin size={15}/> {[store.city, store.province].filter(Boolean).join(', ')}</a>}</div>
          <FavoriteButton store={store} saved={saved} onFavorite={onFavorite}/>
        </div>
        {store.description && <p className="description">{store.description}</p>}
        <div className="actions">
          <button className="button coral" disabled={busy} onClick={async () => { setBusy(true); setError(''); try { await onChat(store) } catch (err) { setError(err.message) } finally { setBusy(false) } }}><MessageCircle size={18}/> Message business</button>
          {/^\+[1-9][0-9]{7,14}$/.test(store.whatsapp_number) && <a className="button outline" onClick={() => trackBusinessContact(store.slug, 'whatsapp')} href={'https://wa.me/' + store.whatsapp_number.slice(1)} rel="noopener noreferrer" target="_blank">WhatsApp</a>}
          {store.support_phone && <a className="button outline" onClick={() => trackBusinessContact(store.slug, 'phone')} href={'tel:' + store.support_phone.replace(/[^+\d]/g, '')}><Phone size={17}/> Call</a>}
          {store.website_url && /^https?:\/\//i.test(store.website_url) && <a className="button outline" onClick={() => trackBusinessContact(store.slug, 'website')} href={store.website_url} rel="noopener noreferrer" target="_blank">Visit website <ArrowRight size={16}/></a>}
          {store.support_email && <a className="button outline" onClick={() => trackBusinessContact(store.slug, 'email')} href={'mailto:' + store.support_email}><Mail size={17}/> Email</a>}
        </div>
        {error && <p className="notice" role="alert">{error}</p>}
      </div>
    </article>}
    {store && (store.has_promotions || hasPromotions || requestedPromotions || promotions.error) &&
      <section className="business-promotions" ref={promotionSection} tabIndex={-1} aria-labelledby="business-promotions-heading">
        <h2 id="business-promotions-heading">Promotions</h2>
        <PromotionCarousel page={promotions}/>
        {!promotions.data && !promotions.error && <p role="status" className="loading-line">Loading promotions…</p>}
        {promotions.data && !hasPromotions && <p>This business has no active promotions.</p>}
        {promotions.data?.next && <button className="button outline" onClick={promotions.loadMore} disabled={promotions.more}>Load more promotions</button>}
      </section>}
    {store && <div className="business-visit">
      <BusinessLocation store={store}/>
      <PublicHours page={hours}/>
    </div>}
    {store && <PublicListings slug={store.slug} wishlist={wishlist} toggleWishlist={toggleWishlist}/>}
    {store && <BusinessReviews slug={store.slug} client={reportClient} signIn={reportSignIn}/>}
    {store && <BusinessReport slug={store.slug} client={reportClient} signIn={reportSignIn}/>}
  </section>
}

function BusinessReviews({ slug, client, signIn }) {
  const path = '/directory/stores/' + encodeURIComponent(slug) + '/reviews/'
  const page = usePage(path, request)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [submitted, setSubmitted] = useState(false)
  const [editing, setEditing] = useState(false)
  const [rating, setRating] = useState(0)
  const [length, setLength] = useState(0)
  async function submit(event) {
    event.preventDefault()
    if (busy || submitted) return
    const values = Object.fromEntries(new FormData(event.currentTarget))
    setBusy(true)
    setError('')
    try {
      await client(path, { method: 'POST', body: { ...values, rating: Number(values.rating) } })
      setSubmitted(true)
      page.retry()
    } catch (failure) { setError(failure.message) } finally { setBusy(false) }
  }
  return <section className="business-reviews" aria-labelledby="reviews-heading">
    <div className="reviews-heading">
      <h2 id="reviews-heading">Customer reviews {page.data && <small>({page.data.count})</small>}</h2>
      {!submitted && (client ?
        <button type="button" className="button dark" aria-expanded={editing} aria-controls="review-editor"
          disabled={busy} onClick={() => setEditing(!editing)}><PencilLine size={16}/>{editing ? 'Close form' : 'Write a review'}</button> :
        <button type="button" className="button outline" onClick={signIn}>Sign in to write a review</button>)}
    </div>
    {submitted ? <p className="notice" role="status">Your review was published.</p> : client &&
      <form id="review-editor" hidden={!editing} onSubmit={submit}>
        <fieldset>
          <legend>Your rating</legend>
          <div className="rating-picker">
            {[1, 2, 3, 4, 5].map(value => <label key={value}>
              <input type="radio" name="rating" value={value} required checked={rating === value}
                aria-label={value + ' out of 5'} onChange={() => setRating(value)}/>
              <Star size={27} fill={rating >= value ? 'currentColor' : 'none'} aria-hidden="true"/>
            </label>)}
            {rating > 0 && <span>{rating} out of 5</span>}
          </div>
        </fieldset>
        <label>Title (optional)<input name="title" placeholder="Sum up your visit" maxLength={120}/></label>
        <label className="review-body">Your review<textarea name="body" required rows={4} maxLength={2000}
          placeholder="What would you like other customers to know?" onChange={e => setLength(e.target.value.length)}/></label>
        <div className="review-submit">
          <small>{length} / 2,000 characters</small>
          <button className="button dark" disabled={busy}>{busy ? 'Submitting…' : 'Post review'}</button>
        </div>
        {error && <p role="alert">{error}</p>}
      </form>}
    {page.error && <p role="alert">Reviews are unavailable. <button className="text-link" onClick={page.retry}>Try again</button></p>}
    {!page.data && !page.error && <p role="status" className="loading-line">Loading reviews…</p>}
    {page.data?.count === 0 && <p>This business has no reviews yet.</p>}
    {page.data?.results.map(review => <article className="public-review" key={review.id}>
      <div className="review-meta">
        <span role="img" aria-label={review.rating + ' out of 5'}>{[1,2,3,4,5].map(n =>
          <Star key={n} size={16} fill={n <= review.rating ? 'currentColor' : 'none'}/>)}</span>
        {review.is_verified_transaction && <small><BadgeCheck size={15}/> Verified purchase</small>}
        <time dateTime={review.created_at}>{new Date(review.created_at).toLocaleDateString('en-ZA', {dateStyle:'medium'})}</time>
      </div>
      {(review.title || review.item) && <h3>{review.title || review.item}</h3>}
      {review.title && review.item && <small>{review.item}</small>}
      {review.body && <p>{review.body}</p>}
    </article>)}
    {page.data?.next && <button className="button outline load-more" disabled={page.more} onClick={page.loadMore}>More reviews</button>}
  </section>
}

function SignInCard({ label, onSignIn, action = 'Sign in' }) {
  return <div className="empty"><Bookmark size={25}/><p>{label}</p><button className="button dark" onClick={onSignIn}>{action}</button></div>
}

function Inbox({ id, client }) {
  const chats = usePage('/directory/conversations/', client, false, 20000)
  return <div className={id ? 'inbox inbox-open' : 'inbox'}>
    <aside aria-label="Conversations">
      <h2>Conversations</h2>
      {chats.error && <p role="alert">{chats.error} <button className="text-link" onClick={chats.retry}>Retry</button></p>}
      {!chats.data && !chats.error && <p role="status" className="loading-line">Loading conversations…</p>}
      {chats.data?.results.length === 0 && <p>Start a conversation from a business profile.</p>}
      {chats.data?.results.map(chat => <a className={id === chat.id ? 'current' : ''} href={'#messages/' + chat.id} key={chat.id} aria-current={id === chat.id ? 'page' : undefined}><MessageCircle size={17}/> <span>{chat.participant_name || chat.business}{chat.participant_name && <small>{chat.business}</small>}</span></a>)}
      {chats.data?.next && <button className="button outline" disabled={chats.more} onClick={chats.loadMore}>More conversations</button>}
    </aside>
    {id ? <Thread key={id} id={id} client={client} chat={chats.data?.results.find(item => item.id === id)}/> :
      <div className="empty thread-empty"><MessageCircle size={29}/><p>Select a conversation to read your messages.</p></div>}
  </div>
}

function Thread({ id, client, chat }) {
  const path = '/directory/conversations/' + encodeURIComponent(id) + '/messages/'
  const messages = usePage(path, client, false, 10000)
  const [text, setText] = useState('')
  const [file, setFile] = useState(null)
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)
  const history = useRef(null)
  const scrollToLatest = useRef(true)
  const latestMessage = messages.data?.results[0]?.id
  useEffect(() => {
    if (latestMessage && history.current && scrollToLatest.current) {
      history.current.scrollTop = history.current.scrollHeight
    }
  }, [latestMessage])
  return <section className="thread">
    <a className="text-link inbox-back" href="#messages"><ArrowLeft size={16}/> Conversations</a>
    <div className="thread-heading"><h2>{chat?.participant_name || chat?.business || 'Conversation'}</h2><button className="text-link" onClick={messages.retry}>Refresh</button></div>
    <div className="thread-history" aria-label="Messages" ref={history} onScroll={event => {
      const panel = event.currentTarget
      scrollToLatest.current = panel.scrollHeight - panel.scrollTop - panel.clientHeight < 72
    }}>
      {messages.error && <p role="alert">{messages.error}</p>}
      {!messages.data && !messages.error && <p role="status" className="loading-line">Loading messages…</p>}
      {messages.data?.next && <button className="text-link" disabled={messages.more} onClick={messages.loadMore}>Earlier messages</button>}
      {messages.data?.results.length === 0 && <p>Send the first message.</p>}
      {[...(messages.data?.results || [])].reverse().map(message => <div className={'bubble' + (message.is_mine ? ' mine' : '')} key={message.id}>
        {message.body && <p>{message.body}</p>}<ChatAttachments files={message.attachments} client={client} path={path}/><time dateTime={message.created_at}>{new Date(message.created_at).toLocaleString('en-ZA', { dateStyle: 'short', timeStyle: 'short' })}</time>
      </div>)}
    </div>
    {messages.data && (chat?.status === 'CLOSED' ? <p className="notice">This conversation is closed.</p> : <form className="composer" onSubmit={async event => {
      event.preventDefault()
      if ((!text.trim() && !file) || sending) return
      const form = event.currentTarget
      setSending(true); setError('')
      try {
        await client(path, { method: 'POST', body: chatMessageBody(text, file) })
        form.reset()
        setText('')
        setFile(null)
        scrollToLatest.current = true
        messages.retry()
      }
      catch (err) { setError(err.message) } finally { setSending(false) }
    }}>
      <textarea aria-label="Write a message" placeholder="Write a message…" value={text} maxLength={2000} onChange={event => setText(event.target.value)} rows={2}/>
      <ChatAttachmentInput onChange={setFile} disabled={sending}/>
      <button className="button coral" disabled={sending || (!text.trim() && !file)}><Send size={17}/> Send</button>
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
      if (register) {
        body.terms_accepted = body.terms_accepted === 'on'
        body.business_signup = business
      }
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
      {register && <RegistrationTerms/>}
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

const clerkKey = import.meta.env.VITE_CLERK_PUBLISHABLE_KEY
const appPath = window.location.pathname.replace(/\/$/, '')
const entry = appPath === '/dashboard/admin' ? <AdminDashboard/>
  : clerkKey ? <ClerkProvider publishableKey={clerkKey}>{appPath === '/account/tasks' ? <ClerkTasks/> : <ClerkApp/>}</ClerkProvider>
  : <LegacyApp/>
createRoot(document.getElementById('root')).render(entry)

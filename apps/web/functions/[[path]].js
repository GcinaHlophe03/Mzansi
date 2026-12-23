import { directoryCities } from '../src/places.js'

const defaultApi = 'https://mzansi-vvfu.onrender.com/api/v1'
const slug = /^[a-z0-9][a-z0-9-]*$/
const businessPath = /^\/(?:[a-z0-9][a-z0-9-]*\/){4,5}$/
function escapeHtml(value = '') {
  return String(value).replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  })[char])
}

function list(entries) {
  return '<ul>' + entries.map(([name, url]) =>
    '<li><a href="' + escapeHtml(url) + '">' + escapeHtml(name) + '</a></li>',
  ).join('') + '</ul>'
}

export function locationPath(city, province, category) {
  const query = new URLSearchParams()
  if (city) query.set('city', city)
  if (province) query.set('province', province)
  return '/directory/' + (category && slug.test(category) ? category + '/' : '') + (query.size ? '?' + query : '')
}

function httpsUrl(value) {
  try {
    const url = new URL(value)
    return url.protocol === 'https:' ? url.href : undefined
  } catch {
    return undefined
  }
}

function storeSchema(store, url, description, image) {
  const address = {
    '@type': 'PostalAddress',
    streetAddress: store.street_address || undefined,
    addressLocality: store.city || undefined,
    addressRegion: store.province || undefined,
    addressCountry: 'ZA',
  }
  return {
    '@context': 'https://schema.org',
    '@type': store.category === 'food-dining-cafes' ? 'CafeOrCoffeeShop' : 'LocalBusiness',
    '@id': url + '#business',
    url, name: store.name, description, image, address,
    telephone: store.support_phone || undefined,
    sameAs: httpsUrl(store.website_url),
  }
}

function listingCards(stores, parentCategory) {
  if (!stores.length) return '<p>No published businesses match these filters.</p>'
  return '<ul>' + stores.map(store => {
    const details = [store.city, store.province].filter(Boolean).join(', ')
    const nearby = details && locationPath(store.city, store.province, parentCategory)
    return '<li><h2><a href="' + escapeHtml(store.directory_path) + '">' + escapeHtml(store.name) + '</a></h2>' +
      (nearby ? '<p><a href="' + escapeHtml(nearby) + '">' + escapeHtml(details) + '</a></p>' : '') +
      (store.short_description ? '<p>' + escapeHtml(store.short_description) + '</p>' : '') + '</li>'
  }).join('') + '</ul>'
}

async function lookup(api, path) {
  const response = await fetch(api + path, {
    headers: { Accept: 'application/json' },
    signal: AbortSignal.timeout(15000),
  })
  if (response.status === 404) return null
  if (!response.ok) throw new Error('Directory temporarily unavailable.')
  return await response.json()
}

function validOrigin(value, otherwise) {
  try {
    const origin = new URL(value)
    return origin.protocol === 'https:' ? origin.origin : otherwise
  } catch {
    return otherwise
  }
}

function renderShell(shell, page, url, origin) {
  const canonical = escapeHtml(origin + url.pathname + url.search)
  const title = escapeHtml(page.title)
  const description = escapeHtml(page.description)
  const metadata = '<link rel="canonical" href="' + canonical + '">' +
    '<meta property="og:title" content="' + title + '">' +
    '<meta property="og:description" content="' + description + '">' +
    '<meta property="og:url" content="' + canonical + '">' +
    (page.image ? '<meta property="og:image" content="' + escapeHtml(page.image) + '">' : '') +
    (page.schema ? '<script type="application/ld+json">' + JSON.stringify(page.schema).replaceAll('<', '\\u003c') + '</script>' : '') +
    (page.noindex ? '<meta name="robots" content="noindex,follow">' : '')
  return shell
    .replace(/<title>.*?<\/title>/, () => '<title>' + title + '</title>')
    .replace(/<meta name="description"[^>]*>/, () => '<meta name="description" content="' + description + '">')
    .replace('</head>', () => metadata + '</head>')
    .replace('<div id="root"></div>', () => '<div id="root"><main>' +
      '<p><a href="/">Mzansi</a> · <a href="/directory/">Browse businesses</a></p>' +
      '<h1>' + escapeHtml(page.heading) + '</h1><p>' + description + '</p>' + (page.content || '') + '</main></div>')
}

export async function onRequest(context) {
  const { request, env } = context
  if (request.method !== 'GET' && request.method !== 'HEAD') return context.next()
  const url = new URL(request.url)
  const origin = validOrigin(env.PUBLIC_WEB_ORIGIN, url.origin)
  const api = (env.MZANSI_PUBLIC_API_URL || defaultApi).replace(/\/$/, '')
  if (url.pathname === '/robots.txt') {
    return new Response('User-agent: *\nDisallow: /dashboard/\nSitemap: ' + origin + '/sitemap.xml\n', {
      headers: { 'Content-Type': 'text/plain; charset=utf-8' },
    })
  }
  if (/^\/sitemap(?:-(?:locations-)?[1-9][0-9]{0,7})?\.xml$/.test(url.pathname)) {
    try {
      const file = await fetch(api + '/directory' + url.pathname, { signal: AbortSignal.timeout(15000) })
      return new Response(request.method === 'HEAD' ? null : file.body, {
        status: file.status,
        headers: { 'Content-Type': 'application/xml', 'Cache-Control': file.ok ? 'public, max-age=900' : 'no-store' },
      })
    } catch {
      return new Response(null, { status: 503 })
    }
  }
  const parts = url.pathname.split('/').filter(Boolean)
  const isHome = parts.length === 0
  const isAlphabetical = parts.length === 1 && parts[0] === 'businesses'
  const isFeatured = parts.length === 1 && parts[0] === 'featured'
  const isBrowse = parts[0] === 'directory' && parts.length <= 2 && (!parts[1] || slug.test(parts[1]))
  const normalPath = '/' + parts.join('/') + '/'
  const isBusiness = businessPath.test(normalPath)
  if (!isHome && !isBrowse && !isBusiness && !isFeatured && !isAlphabetical) return context.next()
  if (!isHome && url.pathname !== normalPath) return Response.redirect(new URL(normalPath + url.search, url).href, 301)

  const locations = '<h2>Browse by city</h2>' + list(directoryCities.map(([city, province]) => [city, locationPath(city, province)]))
  let status = 200
  let page
  try {
    if (isBusiness) {
      const store = await lookup(api, '/stores/' + parts.at(-1) + '/')
      if (!store || !businessPath.test(store.directory_path)) {
        status = 404
      } else if (store.directory_path !== url.pathname) {
        return Response.redirect(new URL(store.directory_path, origin).href, 301)
      } else {
        const location = [store.city, store.province].filter(Boolean).join(', ')
        const description = (store.short_description || store.description || store.name + ' on Mzansi').slice(0, 180)
        const image = httpsUrl(store.banner) || httpsUrl(store.logo)
        const nearby = location ? list([
          [location, locationPath(store.city, store.province)],
          ['Browse this category in ' + (store.city || store.province), locationPath(store.city, store.province, store.category)],
        ]) : ''
        page = {
          title: store.name + (location ? ' in ' + location : '') + ' | Mzansi',
          heading: store.name, description, image,
          schema: storeSchema(store, origin + store.directory_path, description, image),
          content: nearby + (store.description ? '<p>' + escapeHtml(store.description) + '</p>' : '') +
            (store.street_address ? '<address>' + escapeHtml([store.street_address, location].filter(Boolean).join(', ')) + '</address>' : '') +
            (store.support_phone ? '<p>Phone ' + escapeHtml(store.support_phone) + '</p>' : ''),
        }
        url.search = ''
      }
    } else {
      const query = new URLSearchParams()
      if (isFeatured) query.set('featured', '1')
      for (const field of ['city', 'province', 'search']) {
        const value = url.searchParams.get(field)?.trim().slice(0, 150)
        if ((isBrowse || isAlphabetical) && value) query.set(field, value)
      }
      if (isBrowse && parts[1]) query.set('category', parts[1])
      if (isAlphabetical) {
        const category = url.searchParams.get('category')
        const letter = url.searchParams.get('letter')
        if (category && slug.test(category)) query.set('category', category)
        if (letter && /^[a-z]$/i.test(letter)) query.set('letter', letter.toUpperCase())
      }
      const apiQuery = new URLSearchParams(query)
      if (isAlphabetical) apiQuery.set('ordering', 'name')
      const [stores, category, categories] = await Promise.all([
        lookup(api, '/stores/?' + apiQuery),
        isBrowse && parts[1] ? lookup(api, '/categories/' + parts[1] + '/') : null,
        isHome ? lookup(api, '/categories/') : null,
      ])
      if (isBrowse && parts[1] && !category) status = 404
      const place = query.get('city') || query.get('province')
      const heading = isHome ? 'Discover local businesses' : isFeatured ? 'Featured businesses' : isAlphabetical ? 'Businesses A–Z' :
        (category?.name || 'Businesses') + (place ? ' in ' + place : ' in South Africa')
      if (!isAlphabetical) query.delete('category')
      query.delete('featured')
      url.search = query.toString()
      const published = (stores?.results || []).filter(store => businessPath.test(store.directory_path))
      const categoryLocations = isBrowse && category && !place
        ? [...new Map(published.filter(store => store.city && store.province)
          .map(store => [locationPath(store.city, store.province, category.slug), category.name + ' in ' + store.city]))]
          .map(([path, label]) => [label, path]) : []
      const locationLinks = categoryLocations.length ? '<h2>Browse ' + escapeHtml(category.name) + ' by city</h2>' + list(categoryLocations) : locations
      page = {
        title: heading + ' | Mzansi', heading,
        schema: published.length ? {
          '@context': 'https://schema.org', '@type': 'ItemList',
          itemListElement: published.map((store, index) => ({
            '@type': 'ListItem', position: index + 1, name: store.name, url: origin + store.directory_path,
          })),
        } : undefined,
        description: isHome ? 'Discover and connect with independent businesses across South Africa.' :
          'Browse ' + heading + ' on Mzansi. Explore products and services and contact local businesses.',
        content: listingCards(published, category?.slug) +
          (categories ? '<h2>Categories</h2>' + list(categories.results.filter(item => item.parent === null && slug.test(item.slug))
            .map(item => [item.name, '/directory/' + item.slug + '/'])) : '') + locationLinks,
        noindex: (isAlphabetical && query.size > 0) || query.has('search') || ((isBrowse || isFeatured) && !stores?.results?.length),
      }
    }
  } catch {
    status = 503
  }
  if (status !== 200 || !page) {
    const heading = status === 404 ? 'Listing or category unavailable' : 'Directory temporarily unavailable'
    page = { heading, title: heading + ' | Mzansi', description: 'Browse the Mzansi business directory.', noindex: true }
  }
  const asset = await env.ASSETS.fetch(new URL('/', url))
  if (!asset.ok) return context.next()
  const html = renderShell(await asset.text(), page, url, origin)
  return new Response(request.method === 'HEAD' ? null : html, {
    status,
    headers: {
      'Content-Type': 'text/html; charset=utf-8',
      'X-Content-Type-Options': 'nosniff',
      'X-Frame-Options': 'DENY',
      'Referrer-Policy': 'strict-origin-when-cross-origin',
      'Cache-Control': status === 200 ? 'public, max-age=300' : 'no-store',
      ...(status === 503 ? { 'Retry-After': '60' } : {}),
    },
  })
}

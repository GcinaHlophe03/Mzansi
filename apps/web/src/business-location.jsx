import React, { useState } from 'react'
import { MapPin } from 'lucide-react'

export function BusinessLocation({ store }) {
  const [preview, setPreview] = useState(false)
  if (!store.street_address) return null
  const location = [store.street_address, store.city, store.province, 'South Africa'].filter(Boolean).join(', ')
  const directions = 'https://www.google.com/maps/dir/?' +
    new URLSearchParams({ api: '1', destination: location, dir_action: 'navigate' })
  const map = 'https://maps.google.com/maps?' + new URLSearchParams({ q: location, output: 'embed' })
  return <section className="business-map" aria-label="Business address and directions">
    <h2>Visit this business</h2>
    <address>{location}</address>
    <div className="workspace-actions">
      <a className="button outline" href={directions} target="_blank" rel="noopener noreferrer"><MapPin size={17}/> Get directions in Google Maps</a>
      <button className="text-link" type="button" aria-expanded={preview} onClick={() => setPreview(value => !value)}>
        {preview ? 'Hide map' : 'Show map preview'}
      </button>
    </div>
    {preview && <iframe className="map-preview" src={map} title={'Map for ' + store.name} loading="lazy" referrerPolicy="no-referrer"/>}
  </section>
}

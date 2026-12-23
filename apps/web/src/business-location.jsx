import React, { useState } from 'react'
import { MapPin, Navigation, Map, X } from 'lucide-react'

export function BusinessLocation({ store }) {
  const [preview, setPreview] = useState(false)
  if (!store.street_address) return null
  const location = [store.street_address, store.city, store.province, 'South Africa'].filter(Boolean).join(', ')
  const directions = 'https://www.google.com/maps/dir/?' +
    new URLSearchParams({ api: '1', destination: location, dir_action: 'navigate' })
  const map = 'https://maps.google.com/maps?' + new URLSearchParams({ q: location, output: 'embed' })
  return <section className="business-map" aria-label="Business address and directions">
    <h2><MapPin size={21}/> Location</h2>
    <address>{location}</address>
    {preview ? <iframe className="map-preview" src={map} title={'Map for ' + store.name} referrerPolicy="no-referrer"/> :
      <button type="button" className="map-cover" aria-expanded={false} onClick={() => setPreview(true)}>
        <svg viewBox="0 0 480 160" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
          <path fill="#bcd7ba" d="M0 0H148L64 97 0 76ZM385 106L480 60V160H402Z"/>
          <path stroke="#acd6d9" strokeWidth="18" fill="none" d="M340 -20Q290 50 400 73T470 180"/>
          <path stroke="#fffdf4" strokeWidth="5" fill="none" d="M-20 57L270 160M45 0L72 160M112 160L245 0M187 160L301 0M310 160L442 0M399 160L316 0M-20 30L478 124M160 0L490 65M0 120L200 0"/>
          <path stroke="#fffdf4" strokeWidth="12" fill="none" d="M-10 152L490 18M60 -10L285 172"/>
          <path stroke="#e7bc81" strokeWidth="5" fill="none" d="M-10 152L490 18"/>
        </svg>
        <span><Map size={17}/> Show map</span>
      </button>}
    <div className="map-actions">
      <a className="text-link" href={directions} target="_blank" rel="noopener noreferrer"><Navigation size={16}/> Directions in Google Maps</a>
      {preview && <button type="button" className="text-link" aria-expanded={true} onClick={() => setPreview(false)}><X size={15}/> Hide map</button>}
    </div>
  </section>
}

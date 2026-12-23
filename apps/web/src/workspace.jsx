import React, { useEffect, useState } from 'react'
import { LayoutDashboard, Store, Package, Megaphone, Users, Clock, Wallet, Headphones } from 'lucide-react'
import { pendingRequests } from './api'

const icons = {overview: LayoutDashboard, businesses: Store, catalogue: Package, promotions: Megaphone,
  team: Users, hours: Clock, billing: Wallet, support: Headphones}
export function ToolIcon({ name }) {
  const Icon = icons[name]
  return <Icon size={18} aria-hidden="true"/>
}

export function DashboardTitle({ admin = false }) {
  const [loading, setLoading] = useState(false)
  useEffect(() => {
    let timer
    function update() {
      clearTimeout(timer)
      if (pendingRequests()) timer = setTimeout(() => setLoading(true), 180)
      else setLoading(false)
    }
    update()
    window.addEventListener('mzansi-request', update)
    return () => { clearTimeout(timer); window.removeEventListener('mzansi-request', update) }
  }, [])
  return <header className="workspace-title">
    {loading && <div className="load-track" role="progressbar" aria-label="Loading dashboard"/>}
    <div><small>Mzansi &nbsp; / &nbsp; {admin ? 'Staff' : 'Business owner'}</small>
      <h1>{admin ? 'Admin' : 'Business'} <em>dashboard</em></h1></div>
    <svg viewBox="0 0 420 142" aria-hidden="true" fill="none">
      <circle cx="290" cy="80" r="68" fill="#ffbc94"/>
      <path d="M0 142L92 80 136 95 203 57 303 111 420 38V142Z" fill="#62846c"/>
      <path d="M0 142L66 109 146 127 262 76 362 113 420 74V142Z" fill="#a7bfa4"/>
      <g stroke="#213d32" strokeWidth="3" strokeLinejoin="round">
        <path fill="#f9d494" d="M102 144V93l53-33 53 33v51"/>
        <path d="M121 143v-36h21v36m13-35h33v18h-33z" fill="#315946"/>
        <path fill="#ed9279" d="M321 144V88l38-27 40 27v56"/>
        <path d="M343 144v-42h32v42" fill="#315946"/>
        <path d="M194 144V60h134v84" fill="#fff3db"/>
        <path d="M207 144v-37h29v37m12-37h67v24h-67z" fill="#315946"/>
        <path d="M282 107v24M185 85h152"/>
        {[0,1,2,3,4,5].map(i=><path key={i} d={'M'+(194+i*22.33)+' 60h22.33L'+(210+i*25.4)+' 86q-12 24-25.4 0Z'} fill={i%2?'#fff3db':'#e88468'}/>)}
        <path d="M69 145v-35m-17 3c-7-25 13-56 17-56s25 31 17 56q-17 17-34 0Z" fill="#89ad82"/>
      </g>
    </svg>
  </header>
}

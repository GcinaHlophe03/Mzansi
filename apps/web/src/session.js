import { useCallback, useRef, useState } from 'react'
import { request } from './api'

const key = 'mzansi-session'

export function useSession() {
  const [session, setSession] = useState(() => {
    try { return JSON.parse(sessionStorage.getItem(key)) } catch { return null }
  })
  const current = useRef(session)
  const pending = useRef(null)

  const save = useCallback(value => {
    current.current = value
    setSession(value)
    if (value) sessionStorage.setItem(key, JSON.stringify(value))
    else sessionStorage.removeItem(key)
  }, [])

  const authenticated = useCallback(async (path, options = {}) => {
    const active = current.current
    if (!active) throw new Error('Sign in to continue.')
    try {
      return await request(path, { ...options, token: active.access })
    } catch (error) {
      if (error.status !== 401 || !current.current || current.current.user.id !== active.user.id) throw error
      if (current.current.access === active.access) {
        pending.current ??= request('/auth/refresh/', { method: 'POST', body: { refresh: active.refresh } })
          .then(tokens => {
            if (current.current === active) save({ ...active, ...tokens })
          })
          .catch(failure => {
            if (current.current === active && [400, 401, 403].includes(failure.status)) save(null)
            throw failure
          })
          .finally(() => { pending.current = null })
        await pending.current
      }
      if (!current.current || current.current.user.id !== active.user.id) throw error
      return request(path, { ...options, token: current.current.access })
    }
  }, [save])

  return { session, save, authenticated }
}

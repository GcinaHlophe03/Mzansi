import { useEffect, useRef, useState } from 'react'
import { nextPage } from './api'

export function usePage(path, client, all = false, pollEvery = 0) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [errorStatus, setErrorStatus] = useState(null)
  const [revision, setRevision] = useState(0)
  const paging = useRef(false)
  const [more, setMore] = useState(false)
  useEffect(() => {
    paging.current = false
    setData(null)
    setError('')
    setErrorStatus(null)
    if (!path) return
    const controller = new AbortController()
    let timer
    async function load(background = false) {
      if (background && (document.hidden || paging.current)) return
      let page = await client(path, { signal: controller.signal })
      if (page == null) throw new Error("The server returned an empty response. Try again.")
      while (all && page.next) {
        const next = await client(nextPage(page.next), { signal: controller.signal })
        page = { ...next, results: [...page.results, ...next.results] }
      }
      if (!controller.signal.aborted && (!background || !paging.current)) {
        setError('')
        setErrorStatus(null)
        setData(page)
      }
    }
    async function refresh(background = false) {
      let delay = pollEvery
      try {
        await load(background)
      } catch (err) {
        delay = Math.max(delay, (err.retryAfter || 0) * 1000)
        if (!controller.signal.aborted && (!background || [401, 403, 404].includes(err.status))) {
          setData(null)
          setError(err.message)
          setErrorStatus(err.status ?? null)
          if ([401, 403, 404].includes(err.status)) return
        }
      }
      if (pollEvery && !controller.signal.aborted) timer = setTimeout(() => refresh(true), delay)
    }
    refresh()
    return () => { controller.abort(); clearTimeout(timer) }
  }, [path, client, revision, all, pollEvery])

  async function loadMore() {
    if (!data?.next || more) return
    paging.current = true
    setMore(true)
    try {
      const page = await client(nextPage(data.next))
      setData(old => old === data ? { ...page, results: [...old.results, ...page.results] } : old)
    } catch (err) { setError(err.message) } finally { setMore(false) }
  }
  return { data, error, errorStatus, loadMore, more, retry: () => setRevision(value => value + 1) }
}

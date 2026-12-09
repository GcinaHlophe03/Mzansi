import { useEffect, useState } from 'react'
import { nextPage } from './api'

export function usePage(path, client, all = false) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [errorStatus, setErrorStatus] = useState(null)
  const [revision, setRevision] = useState(0)
  const [more, setMore] = useState(false)
  useEffect(() => {
    setData(null)
    setError('')
    setErrorStatus(null)
    if (!path) return
    const controller = new AbortController()
    async function load() {
      let page = await client(path, { signal: controller.signal })
      if (page == null) throw new Error("The server returned an empty response. Try again.")
      while (all && page.next) {
        const next = await client(nextPage(page.next), { signal: controller.signal })
        page = { ...next, results: [...page.results, ...next.results] }
      }
      if (!controller.signal.aborted) setData(page)
    }
    load().catch(err => {
      if (!controller.signal.aborted) {
        setError(err.message)
        setErrorStatus(err.status ?? null)
      }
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
  return { data, error, errorStatus, loadMore, more, retry: () => setRevision(value => value + 1) }
}

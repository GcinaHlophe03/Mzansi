import React, { useState } from 'react'
import { Download, Paperclip } from 'lucide-react'

export function chatMessageBody(text, file) {
  if (!file) return { body: text.trim() }
  if (file.size > 10 * 1024 * 1024) throw new Error('Choose an image smaller than 10 MB.')
  const body = new FormData()
  body.set('body', text.trim())
  body.set('attachment', file)
  return body
}

export function ChatAttachmentInput({ onChange, disabled }) {
  return <label className="chat-attachment-input">
    <span><Paperclip size={16} aria-hidden="true"/> Attach an image</span>
    <input type="file" name="attachment" accept=".jpg,.jpeg,.png,.webp,.gif" disabled={disabled}
      onChange={event => onChange(event.target.files[0] || null)}/>
  </label>
}

export function ChatAttachments({ files, client, path }) {
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  if (!files?.length) return null
  async function download(file) {
    setError('')
    setPending(true)
    try {
      const blob = await client(path + '?attachment=' + encodeURIComponent(file.id), { download: true })
      const link = document.createElement('a')
      link.href = URL.createObjectURL(blob)
      link.download = file.original_filename
      document.body.append(link)
      link.click()
      link.remove()
      setTimeout(() => URL.revokeObjectURL(link.href), 30000)
    } catch (failure) { setError(failure.message) } finally { setPending(false) }
  }
  return <div className="chat-attachments">
    {files.map(file => <button type="button" className="text-link" key={file.id} disabled={pending} onClick={() => download(file)}>
      <Download size={15} aria-hidden="true"/> Download image
    </button>)}
    {error && <p role="alert">{error}</p>}
  </div>
}

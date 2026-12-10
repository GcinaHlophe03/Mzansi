import React, { useEffect, useRef, useState } from 'react'

export function ImageCrop({ source, field, onApply, onClose }) {
  const [image, setImage] = useState(null)
  const [error, setError] = useState('')
  const [zoom, setZoom] = useState(1)
  const [horizontal, setHorizontal] = useState(50)
  const [vertical, setVertical] = useState(50)
  const canvas = useRef(null)
  const width = field === 'logo' ? 720 : 1200
  const height = field === 'logo' ? 720 : field === 'banner' ? 460 : 545

  useEffect(() => {
    const input = new Image()
    input.onload = () => setImage(input)
    input.onerror = () => setError('Choose an image your browser can open.')
    input.src = source
    return () => { input.onload = null; input.onerror = null }
  }, [source])

  useEffect(() => {
    if (!image) return
    const context = canvas.current.getContext('2d')
    const scale = Math.max(width / image.naturalWidth, height / image.naturalHeight) * zoom
    const visibleWidth = width / scale
    const visibleHeight = height / scale
    const x = (image.naturalWidth - visibleWidth) * horizontal / 100
    const y = (image.naturalHeight - visibleHeight) * vertical / 100
    context.clearRect(0, 0, width, height)
    context.drawImage(image, x, y, visibleWidth, visibleHeight, 0, 0, width, height)
  }, [image, width, height, zoom, horizontal, vertical])

  function crop() {
    canvas.current.toBlob(blob => {
      if (!blob) { setError('The crop could not be saved. Try a different image.'); return }
      const extension = blob.type === 'image/webp' ? 'webp' : 'png'
      onApply(new File([blob], field + '-cropped.' + extension, { type: blob.type }))
    }, 'image/webp', 0.9)
  }

  return <div className="image-crop">
    <canvas ref={canvas} width={width} height={height} role="img" aria-label="Crop preview"/>
    <label>Zoom<input type="range" min="1" max="3" step=".05" value={zoom} onChange={event => setZoom(Number(event.target.value))}/></label>
    <label>Horizontal position<input type="range" min="0" max="100" value={horizontal} onChange={event => setHorizontal(Number(event.target.value))}/></label>
    <label>Vertical position<input type="range" min="0" max="100" value={vertical} onChange={event => setVertical(Number(event.target.value))}/></label>
    {error && <p role="alert">{error}</p>}
    <div className="workspace-actions">
      <button type="button" className="button dark" onClick={crop} disabled={!image}>Apply crop</button>
      <button type="button" className="button outline" onClick={onClose}>Cancel crop</button>
    </div>
  </div>
}

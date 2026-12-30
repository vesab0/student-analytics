import { QRCodeSVG } from 'qrcode.react'
import { useRef } from 'react'

export default function QrCode({ url, title }: { url: string; title: string }) {
  const box = useRef<HTMLDivElement>(null)
  const toggle = () => void (document.fullscreenElement ? document.exitFullscreen() : box.current?.requestFullscreen())
  return (
    <details>
      <summary>Show a QR code for phones</summary>
      <div ref={box} className="qr-box">
        <QRCodeSVG className="qr" value={url} size={240} marginSize={4} title={title} />
        <span className="qr-url">{url}</span>
        <button className="icon" onClick={toggle} aria-label="Toggle full screen" title="Full screen">
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path className="enter" d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5" />
            <path className="exit" d="M9 4v5H4M20 9h-5V4M15 20v-5h5M4 15h5v5" />
          </svg>
        </button>
      </div>
    </details>
  )
}

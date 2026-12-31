import { useState, type ReactNode } from 'react'
import QrCode from './QrCode'

export default function ShareLink({ url, label, children }: { url: string; label: string; children?: ReactNode }) {
  const [copied, setCopied] = useState(false)
  return (
    <>
      <div className="row">
        <input className="link-box" aria-label={label} readOnly value={url} onFocus={(e) => e.target.select()} />
        <button onClick={() => void navigator.clipboard?.writeText(url).then(() => setCopied(true), () => setCopied(false))}>{copied ? 'Copied' : 'Copy link'}</button>
        <a className="button" href={url} target="_blank" rel="noreferrer">Answer as a student</a>
        {children}
      </div>
      <QrCode url={url} title={`QR code of the ${label.toLowerCase()}`} />
    </>
  )
}

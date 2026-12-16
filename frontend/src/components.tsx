import { ArrowLeft, ArrowRight, Box, PackageOpen } from 'lucide-react'
import { useEffect, useRef, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { label, message } from './format'

export function Brand({ ops = false }: { ops?: boolean }) {
  return <Link className="brand" to={ops ? '/admin' : '/'} aria-label={ops ? 'ShipScale operations' : 'ShipScale home'}>
    <span className="brand-icon"><Box size={22} strokeWidth={2.2} /></span>
    <span>Ship<span className="brand-scale">Scale</span>{ops && <small>OPERATIONS</small>}</span>
  </Link>
}
export function Loading() { return <p className="feedback loading" role="status">Loading…</p> }
export function ErrorText({ error }: { error: unknown }) {
  return error ? <p className="feedback error" role="alert">{message(error)}</p> : null
}
export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return <div className="empty"><PackageOpen size={30} strokeWidth={1.5} /><h2>{title}</h2>{children}</div>
}
export function ImageBox({ image, name, className = '' }: { image: string; name: string; className?: string }) {
  return <div className={'image-box ' + className}>{image ? <img src={image} alt={name} loading="lazy" onError={event => {
    event.currentTarget.hidden = true
  }} /> : <Box aria-label={name} size={36} strokeWidth={1} />}</div>
}
export function StatusBadge({ value }: { value: string }) {
  return <span className={'status status-' + value}><i />{label(value)}</span>
}
export function Pager({ page, more, move }: { page: number; more: boolean; move: (page: number) => void }) {
  if (page === 1 && !more) return null
  return <div className="pager"><button className="button outline" disabled={page === 1} onClick={() => move(page - 1)}>
    <ArrowLeft size={15} /> Previous</button><span>Page {page}</span>
    <button className="button outline" disabled={!more} onClick={() => move(page + 1)}>Next <ArrowRight size={15} /></button></div>
}
export function Modal({ title, children, close }: { title: string; children: ReactNode; close: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => { ref.current?.showModal() }, [])
  return <dialog ref={ref} className="modal" aria-label={title} onCancel={event => { event.preventDefault(); close() }}>
    <div className="modal-head"><h2>{title}</h2><button className="button outline" onClick={close}>Close</button></div>{children}
  </dialog>
}

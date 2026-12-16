import { AlertCircle, CheckCircle2, LoaderCircle } from 'lucide-react'

export function PageHeading({ eyebrow, title, subtitle, action }) { return <div className="page-heading"><div>{eyebrow && <div className="eyebrow">{eyebrow}</div>}<h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{action}</div> }
export function Loading({ label = 'Loading records…' }) { return <div className="state-card"><LoaderCircle className="spin" size={22} /><span>{label}</span></div> }
export function ErrorBox({ error }) { return error ? <div className="alert alert-error"><AlertCircle size={18} />{error}</div> : null }
export function SuccessBox({ children }) { return children ? <div className="alert alert-success"><CheckCircle2 size={18} />{children}</div> : null }
export function PriorityPill({ value }) { const level = value === 'urgent' ? 'urgent' : value === 'review' ? 'review' : value === 'routine' ? 'routine' : 'neutral'; const text = value === 'unassessed' ? 'Unassessed' : value || 'Unknown'; return <span className={`priority-pill ${level}`}><i />{text}</span> }
export function StatusPill({ value }) { return <span className={`status-pill status-${value}`}>{(value || '').replaceAll('_', ' ')}</span> }
export function EmptyState({ title, detail }) { return <div className="empty-state"><div className="empty-icon"><AlertCircle size={21} /></div><b>{title}</b><span>{detail}</span></div> }

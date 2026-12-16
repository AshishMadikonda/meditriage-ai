import { Activity, ArrowUpRight, ClipboardCheck, Clock3, HeartPulse, Users } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ErrorBox, Loading, PageHeading, PriorityPill, StatusPill } from '../components/Primitives'
import { api, messageFromError } from '../services/api'
import { useAuth } from '../context/AuthContext'

const icons = [Users, Activity, Clock3, ClipboardCheck]
export default function Dashboard() {
  const { user } = useAuth()
  const [data, setData] = useState(null); const [error, setError] = useState('')
  useEffect(() => {
    async function load() { try { const { data: dashboard } = await api.get('/dashboard'); setData(dashboard); setError('') } catch (e) { setError(messageFromError(e)) } }
    load()
    const timer = setInterval(load, 30000)
    return () => clearInterval(timer)
  }, [])
  if (error) return <><PageHeading eyebrow="HOSPITAL OVERVIEW" title="Today's operations" subtitle="A live view of emergency care activity." /><ErrorBox error={error} /></>
  if (!data) return <Loading />
  const cards = [{ label: 'Registered patients', value: data.registered_patients, hint: 'Patient records', icon: icons[0], tone: 'blue' }, { label: 'Emergency visits today', value: data.visits_today, hint: 'Arrivals since midnight', icon: icons[1], tone: 'teal' }, { label: 'Awaiting assessment', value: data.awaiting_assessment, hint: 'Registered or awaiting triage', icon: icons[2], tone: 'amber' }, { label: 'Under doctor review', value: data.under_doctor_review, hint: `${data.completed_consultations} completed consultations`, icon: icons[3], tone: 'violet' }]
  const chart = [
    { name: 'Urgent', count: data.priority_distribution.urgent, color: 'red' }, { name: 'Prompt review', count: data.priority_distribution.review, color: 'amber' }, { name: 'Routine', count: data.priority_distribution.routine, color: 'teal' }, { name: 'Unassessed', count: data.priority_distribution.unassessed, color: 'gray' },
  ]
  const canRegister = ['administrator', 'receptionist', 'triage_nurse'].includes(user.role)
  return <><PageHeading eyebrow="HOSPITAL OVERVIEW" title="Today's operations" subtitle="A live view of emergency care activity." action={canRegister && <Link to="/emergency/new" className="btn btn-primary"><span className="btn-plus">+</span> Register emergency</Link>} />
    <div className="metric-grid">{cards.map(({ label, value, hint, icon: Icon, tone }) => <div className="metric-card" key={label}><div className={`metric-icon ${tone}`}><Icon size={19} /></div><div className="metric-label">{label}</div><div className="metric-value">{value}</div><div className="metric-hint">{hint}</div><ArrowUpRight className="metric-arrow" size={16} /></div>)}</div>
    <div className="dashboard-grid"><section className="panel chart-panel"><div className="panel-heading"><div><h3>Priority distribution</h3><p>Current emergency queue, by latest assessment</p></div><Link to="/queue" className="text-link">View queue <ArrowUpRight size={14} /></Link></div><div className="priority-bars">{chart.map(item => <div className="priority-row" key={item.name}><span>{item.name}</span><div className="bar-track"><i className={`bar-fill ${item.color}`} style={{ width: `${Math.max(3, data.priority_distribution[item.color === 'red' ? 'urgent' : item.color === 'amber' ? 'review' : item.color === 'teal' ? 'routine' : 'unassessed'] / Math.max(1, Object.values(data.priority_distribution).reduce((a, b) => a + b, 0)) * 100)}%` }} /></div><b>{item.count}</b></div>)}</div><div className="chart-footer"><div><span className="chart-big">{data.active_doctors}</span><span> active doctors</span></div><span className="chart-tag"><i className="live-dot" /> Database connected</span></div></section>
      <section className="panel recent-panel"><div className="panel-heading"><div><h3>Recent registrations</h3><p>Latest arrivals to emergency care</p></div><Link to="/queue" className="text-link">Full queue <ArrowUpRight size={14} /></Link></div><div className="table-wrap"><table><thead><tr><th>Patient</th><th>Priority</th><th>Status</th><th></th></tr></thead><tbody>{data.recent_visits.map(v => <tr key={v.id}><td>{user.role==='receptionist'?<div className="patient-cell"><span className="table-avatar">{v.patient_name?.split(' ').slice(0,2).map(x=>x[0]).join('')}</span><span><b>{v.patient_name}</b><small>{v.visit_code}</small></span></div>:<Link className="patient-cell" to={`/patients/${v.patient_id}`}><span className="table-avatar">{v.patient_name?.split(' ').slice(0,2).map(x=>x[0]).join('')}</span><span><b>{v.patient_name}</b><small>{v.visit_code}</small></span></Link>}</td><td><PriorityPill value={v.priority} /></td><td><StatusPill value={v.status} /></td><td>{user.role==='receptionist'?<span className="muted">In queue</span>:<Link className="row-link" to={`/patients/${v.patient_id}`}>→</Link>}</td></tr>)}</tbody></table></div></section>
    </div><div className="clinical-banner"><div className="clinical-icon"><HeartPulse size={18} /></div><div><b>Clinical decision support is illustrative</b><span>Rules highlight observations for staff review; they do not diagnose or replace professional judgment.</span></div></div>
  </>
}

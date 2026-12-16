import { Activity, ClipboardPlus, Search, Stethoscope, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ErrorBox, Loading, PageHeading, PriorityPill, StatusPill, SuccessBox } from '../components/Primitives'
import { useAuth } from '../context/AuthContext'
import { api, messageFromError } from '../services/api'

const blankVitals = { heart_rate: '', systolic_bp: '', diastolic_bp: '', temperature_c: '', respiratory_rate: '', spo2: '', observations: '' }
const vitalsFields = [
  ['heart_rate', 'Heart rate (bpm)'], ['systolic_bp', 'Systolic BP (mmHg)'],
  ['diastolic_bp', 'Diastolic BP (mmHg)'], ['temperature_c', 'Temperature (°C)'],
  ['respiratory_rate', 'Respiratory rate (/min)'], ['spo2', 'Oxygen saturation (%)'],
]

export default function Queue() {
  const { user } = useAuth()
  const [rows, setRows] = useState(null)
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [selected, setSelected] = useState(null)
  const [doctors, setDoctors] = useState([])
  const [nurses, setNurses] = useState([])
  const [vitals, setVitals] = useState(blankVitals)
  const [assignDoctor, setAssignDoctor] = useState('')
  const [assignNurse, setAssignNurse] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)

  async function load() {
    try {
      const { data } = await api.get('/emergency/queue', { params: { search, status: status || undefined } })
      setRows(data)
      setError('')
    } catch (e) { setError(messageFromError(e)) }
  }
  useEffect(() => {
    const debounce = setTimeout(load, 250)
    const refresh = setInterval(load, 30000)
    return () => { clearTimeout(debounce); clearInterval(refresh) }
  }, [search, status])
  useEffect(() => {
    if (['administrator', 'triage_nurse'].includes(user.role)) {
      Promise.all([api.get('/users/doctors'), api.get('/users/nurses')]).then(([d, n]) => { setDoctors(d.data); setNurses(n.data) }).catch(() => {})
    }
  }, [])
  async function openVisit(row) {
    try {
      const { data } = await api.get(`/emergency/${row.id}`)
      setSelected(data)
      setAssignDoctor(String(data.assigned_doctor_id || ''))
      setAssignNurse(String(data.assigned_nurse_id || ''))
      setError('')
    } catch (e) { setError(messageFromError(e)) }
  }
  async function mutate(action, successMessage, visitId = selected?.id) {
    setBusy(true)
    setError('')
    try {
      await action()
      setNotice(successMessage)
      await load()
      if (visitId) await openVisit({ id: visitId })
      setTimeout(() => setNotice(''), 3500)
    } catch (e) { setError(messageFromError(e)) } finally { setBusy(false) }
  }
  function vitalsPayload() {
    return Object.fromEntries(Object.entries(vitals).map(([key, value]) => [
      key,
      key === 'observations' ? value || null : value === '' ? null : key === 'temperature_c' ? Number(value) : Number.parseInt(value, 10),
    ]))
  }

  const canVitals = ['administrator', 'doctor', 'triage_nurse'].includes(user.role)
  const canAssign = ['administrator', 'triage_nurse'].includes(user.role)
  const canUseDoctorDesk = ['administrator', 'doctor'].includes(user.role)

  return <>
    <PageHeading eyebrow="LIVE OPERATIONS" title="Emergency queue" subtitle="Review arrivals, record observations, and route cases to authorized staff." action={<Link to="/emergency/new" className="btn btn-primary"><ClipboardPlus size={16}/> Register visit</Link>} />
    <ErrorBox error={error}/><SuccessBox>{notice}</SuccessBox>
    <section className="panel queue-panel">
      <div className="directory-toolbar">
        <div className="search-box"><Search size={17}/><input placeholder="Search patient, visit ID, or complaint" value={search} onChange={e => setSearch(e.target.value)}/></div>
        <select className="compact-select" value={status} onChange={e => setStatus(e.target.value)}><option value="">All statuses</option><option value="registered">Registered</option><option value="awaiting_triage">Awaiting triage</option><option value="awaiting_doctor">Awaiting doctor</option><option value="under_review">Under review</option><option value="completed">Completed</option></select>
        <span className="result-count">{rows?.length ?? '—'} visits</span>
      </div>
      {!rows ? <Loading/> : rows.length ? <div className="table-wrap"><table className="queue-table">
        <thead><tr><th>Patient / visit</th><th>Chief complaint</th><th>Arrival</th><th>Priority</th><th>Status</th><th>Assigned doctor</th><th></th></tr></thead>
        <tbody>{rows.map(row => <tr key={row.id} onClick={user.role === 'receptionist' ? undefined : () => openVisit(row)} className={user.role === 'receptionist' ? '' : 'click-row'}>
          <td><div className="patient-cell"><span className="table-avatar">{row.patient_name.split(' ').slice(0, 2).map(x => x[0]).join('').toUpperCase()}</span><span><b>{row.patient_name}</b><small>{row.visit_code} · {row.patient_code}</small></span></div></td>
          <td className="complaint-cell">{row.chief_complaint}</td><td>{new Date(row.arrival_at).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' })}</td><td><PriorityPill value={row.priority}/></td><td><StatusPill value={row.status}/></td><td>{row.doctor_name || <span className="muted">Unassigned</span>}</td>
          <td>{user.role === 'receptionist' ? <span className="muted">In queue</span> : <button className="row-link" onClick={e => { e.stopPropagation(); openVisit(row) }}>Review →</button>}</td>
        </tr>)}</tbody>
      </table></div> : <div className="empty-state"><div className="empty-icon"><Activity size={20}/></div><b>No emergency visits match</b><span>Newly registered visits will appear here.</span></div>}
    </section>

    {selected && <div className="modal-backdrop" onClick={e => e.target === e.currentTarget && setSelected(null)}><div className="modal-card queue-modal">
      <div className="modal-heading"><div><div className="eyebrow">{selected.visit_code} · {selected.patient_code}</div><h3>{selected.patient_name}</h3><p>{selected.chief_complaint}</p></div><button className="icon-btn" onClick={() => setSelected(null)}><X size={19}/></button></div>
      <div className="visit-summary"><span><PriorityPill value={selected.priority}/></span><StatusPill value={selected.status}/><Link to={`/patients/${selected.patient_id}`} className="text-link" onClick={() => setSelected(null)}>Patient record →</Link></div>
      <div className="visit-context"><b>Reported symptoms</b><p>{selected.symptoms}</p>{selected.allergies && <p><strong>Allergies:</strong> {selected.allergies}</p>}{selected.current_medications && <p><strong>Current medications:</strong> {selected.current_medications}</p>}</div>
      {selected.assessment && <div className={`triage-result ${selected.priority === 'urgent' ? 'urgent-result' : ''}`}><div className="triage-title"><Activity size={16}/><b>{selected.assessment.recommendation}</b><span>Illustrative rule set</span></div>{selected.assessment.flags?.map((flag, index) => <div className="flag-line" key={index}><i className={`flag-dot ${flag.level}`}/><span>{flag.message}</span></div>)}<p className="triage-disclaimer">For authorized staff review. This is not a diagnosis or instruction to wait. Escalate to a clinician as appropriate.</p></div>}
      {selected.latest_vitals && <div className="vitals-strip">{[['Heart rate', selected.latest_vitals.heart_rate, 'bpm'], ['Blood pressure', selected.latest_vitals.systolic_bp ? `${selected.latest_vitals.systolic_bp}/${selected.latest_vitals.diastolic_bp ?? '—'}` : '—', 'mmHg'], ['Temperature', selected.latest_vitals.temperature_c, '°C'], ['Respiratory rate', selected.latest_vitals.respiratory_rate, '/min'], ['SpO₂', selected.latest_vitals.spo2, '%']].map(([label, value, unit]) => <div key={label}><small>{label}</small><b>{value ?? '—'} <em>{unit}</em></b></div>)}</div>}
      {canVitals && <details className="details-form"><summary><Activity size={15}/> Record vital signs</summary><div className="form-grid vitals-form">
        {vitalsFields.map(([key, label]) => <label key={key}>{label}<input type="number" step={key === 'temperature_c' ? '0.1' : '1'} value={vitals[key]} onChange={e => setVitals({ ...vitals, [key]: e.target.value })}/></label>)}
        <label className="span-2">Observations<textarea rows="2" value={vitals.observations} onChange={e => setVitals({ ...vitals, observations: e.target.value })}/></label>
        <button type="button" className="btn btn-secondary span-2" disabled={busy} onClick={() => mutate(async () => { await api.post(`/emergency/${selected.id}/vitals`, vitalsPayload()); setVitals(blankVitals) }, 'Vital signs recorded')}>Save observations</button>
      </div></details>}
      <div className="modal-footer-actions">
        {canAssign && <div className="assignment-row">
          <div className="assign-inline"><select value={assignDoctor} onChange={e => setAssignDoctor(e.target.value)}><option value="">Assign doctor…</option>{doctors.map(doctor => <option key={doctor.id} value={doctor.id}>{doctor.full_name}</option>)}</select><button className="btn btn-secondary" disabled={!assignDoctor || busy} onClick={() => mutate(() => api.post(`/emergency/${selected.id}/assign`, { doctor_id: Number(assignDoctor) }), 'Doctor assigned')}>Assign</button></div>
          <div className="assign-inline"><select value={assignNurse} onChange={e => setAssignNurse(e.target.value)}><option value="">Assign nurse…</option>{nurses.map(nurse => <option key={nurse.id} value={nurse.id}>{nurse.full_name}</option>)}</select><button className="btn btn-secondary" disabled={!assignNurse || busy} onClick={() => mutate(() => api.post(`/emergency/${selected.id}/assign`, { nurse_id: Number(assignNurse) }), 'Nurse assigned')}>Assign</button></div>
        </div>}
        {canVitals && <button className="btn btn-soft" disabled={busy} onClick={() => mutate(() => api.post(`/emergency/${selected.id}/assess`), 'Triage assessment saved')}>{selected.assessment ? 'Re-run illustrative checks' : 'Run illustrative checks'}</button>}
        {canUseDoctorDesk && <Link className="btn btn-primary" to="/doctor" onClick={() => setSelected(null)}><Stethoscope size={15}/> Doctor desk</Link>}
      </div>
    </div></div>}
  </>
}

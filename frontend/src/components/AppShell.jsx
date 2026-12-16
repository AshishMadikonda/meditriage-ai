import { Activity, BarChart3, ClipboardPlus, HeartPulse, LayoutDashboard, LogOut, Menu, Settings, ShieldCheck, Stethoscope, Users, UserRound, X } from 'lucide-react'
import { useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

const links = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, roles: ['administrator', 'doctor', 'receptionist', 'triage_nurse'] },
  { to: '/queue', label: 'Emergency queue', icon: Activity, roles: ['administrator', 'doctor', 'receptionist', 'triage_nurse'] },
  { to: '/patients', label: 'Patients', icon: Users, roles: ['administrator', 'doctor', 'receptionist', 'triage_nurse'] },
  { to: '/emergency/new', label: 'Register emergency', icon: ClipboardPlus, roles: ['administrator', 'receptionist', 'triage_nurse'] },
  { to: '/doctor', label: 'Doctor desk', icon: Stethoscope, roles: ['administrator', 'doctor'] },
  { to: '/reports', label: 'Reports', icon: BarChart3, roles: ['administrator', 'doctor', 'triage_nurse'] },
  { to: '/staff', label: 'Staff & access', icon: ShieldCheck, roles: ['administrator'] },
  { to: '/settings', label: 'System settings', icon: Settings, roles: ['administrator'] },
]
const titles = { '/': 'Overview', '/queue': 'Emergency queue', '/patients': 'Patient directory', '/emergency/new': 'Register emergency', '/doctor': 'Doctor desk', '/reports': 'Reports & analytics', '/staff': 'Staff & access', '/settings': 'System settings' }

export default function AppShell() {
  const { user, logout } = useAuth()
  const location = useLocation()
  const [open, setOpen] = useState(false)
  const base = location.pathname.startsWith('/patients/') ? 'Patient record' : titles[location.pathname] || 'Care operations'
  const initials = user.full_name.split(' ').map((x) => x[0]).slice(0, 2).join('').toUpperCase()
  return <div className="shell">
    {open && <button className="mobile-scrim" aria-label="Close navigation" onClick={() => setOpen(false)} />}
    <aside className={`sidebar ${open ? 'sidebar-open' : ''}`}>
      <div className="brand"><span className="brand-mark"><HeartPulse size={21} /></span><div><strong>MediTriage<span> AI</span></strong><small>CARE OPERATIONS</small></div><button className="icon-btn close-nav" onClick={() => setOpen(false)}><X size={19} /></button></div>
      <div className="side-label">WORKSPACE</div>
      <nav className="nav-links">{links.filter((item) => item.roles.includes(user.role)).map(({ to, label, icon: Icon }) => <NavLink key={to} to={to} end={to === '/'} onClick={() => setOpen(false)} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}><Icon size={18} strokeWidth={1.8} /><span>{label}</span>{label === 'Emergency queue' && <i className="nav-pulse" />}</NavLink>)}</nav>
      <div className="side-bottom"><div className="privacy-note"><ShieldCheck size={16} /><span>Authorized staff access<br /><b>Audit logging enabled</b></span></div><button className="profile-btn" onClick={logout}><span className="avatar">{initials}</span><span className="profile-meta"><b>{user.full_name}</b><small>{user.role.replace('_', ' ')}</small></span><LogOut size={16} className="logout-icon" /></button></div>
    </aside>
    <main className="main-area"><header className="topbar"><button className="icon-btn mobile-menu" onClick={() => setOpen(true)}><Menu size={21} /></button><div><div className="crumb">MEDICAL OPERATIONS <span>/</span> {base.toUpperCase()}</div><h1>{base}</h1></div><div className="top-actions"><span className="live-dot" /> <span className="live-label">System online</span><span className="top-avatar">{initials}</span></div></header><div className="page-content"><Outlet /></div><footer className="app-footer"><span><ShieldCheck size={14} /> Internal clinical workflow tool</span><span>Decision support only · A clinician makes the final assessment</span></footer></main>
  </div>
}

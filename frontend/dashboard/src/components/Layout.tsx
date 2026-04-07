import { Outlet, NavLink, useNavigate } from 'react-router-dom'
import { Brain, Users, Activity, Layers, BarChart2, Settings, LogOut, Cpu, Beaker } from 'lucide-react'
import { useAuthStore } from '../store/authStore'
import { api } from '../api/client'
import toast from 'react-hot-toast'

const NAV_ITEMS = [
  { to: '/',           label: 'Dashboard',  Icon: BarChart2 },
  { to: '/patients',   label: 'Patients',   Icon: Users     },
  { to: '/predict',    label: 'Risk AI',    Icon: Brain     },
  { to: '/federated',  label: 'Federated',  Icon: Layers    },
  { to: '/simulation', label: 'Simulation', Icon: Beaker    },
  { to: '/analytics',  label: 'Analytics',  Icon: Activity  },
  { to: '/models',     label: 'Models',     Icon: Cpu       },
  { to: '/settings',   label: 'Settings',   Icon: Settings  },
]

export default function Layout() {
  const { user, clearAuth } = useAuthStore()
  const navigate = useNavigate()

  const handleLogout = async () => {
    try { await api.auth.logout() } catch {}
    clearAuth()
    navigate('/login')
    toast.success('Logged out')
  }

  return (
    <div className="flex h-screen bg-slate-950 overflow-hidden">
      {/* Sidebar */}
      <aside className="w-56 bg-slate-900 border-r border-slate-800 flex flex-col flex-shrink-0">
        {/* Logo */}
        <div className="p-4 border-b border-slate-800">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-cyan-500 to-blue-600 flex items-center justify-center">
              <Activity size={16} className="text-white" />
            </div>
            <div>
              <div className="text-sm font-bold text-white">APEX</div>
              <div className="text-xs text-slate-500">Health AI</div>
            </div>
          </div>
        </div>

        {/* Nav */}
        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map(({ to, label, Icon }) => (
            <NavLink key={to} to={to} end={to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm transition-colors ${
                  isActive
                    ? 'bg-cyan-500/10 text-cyan-400 border border-cyan-500/20'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800'
                }`
              }
            >
              <Icon size={15} />
              {label}
            </NavLink>
          ))}
        </nav>

        {/* User */}
        <div className="p-3 border-t border-slate-800">
          <div className="flex items-center gap-2 mb-2 px-2">
            <div className="w-7 h-7 rounded-full bg-gradient-to-br from-purple-500 to-blue-500 flex items-center justify-center text-xs font-bold text-white">
              {user?.email?.[0]?.toUpperCase() ?? 'U'}
            </div>
            <div className="min-w-0">
              <div className="text-xs text-slate-300 truncate">{user?.email ?? 'User'}</div>
              <div className="text-xs text-slate-500 capitalize">{user?.role ?? 'researcher'}</div>
            </div>
          </div>
          <button onClick={handleLogout}
            className="w-full flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs text-slate-400 hover:text-red-400 hover:bg-red-500/10 transition-colors">
            <LogOut size={13} />
            Logout
          </button>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-y-auto">
        <Outlet />
      </main>
    </div>
  )
}

import { useState } from 'react'
import { NavLink, useLocation, Link } from 'react-router-dom'
import {
  LayoutDashboard, Sparkles, PackageX, LineChart, Truck,
  Menu, ChevronLeft, ChevronRight, Warehouse,
} from 'lucide-react'
import { AppRoutes } from './router'

const NAV = [
  { to: '/',                        label: 'Dashboard',              Icon: LayoutDashboard },
  { to: '/hidden-demand-recovery',  label: 'Hidden Demand Recovery', Icon: Sparkles        },
  { to: '/stockout-analysis',       label: 'Stockout Analysis',      Icon: PackageX        },
  { to: '/demand-forecasting',      label: 'Demand Forecasting',     Icon: LineChart       },
  { to: '/restocking',              label: 'Intelligent Restocking', Icon: Truck           },
]

export const PATH_LABELS = Object.fromEntries(NAV.map(n => [n.to, n.label]))

export default function App() {
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Mobile overlay */}
      {mobileOpen && (
        <div className="fixed inset-0 z-30 bg-black/40 lg:hidden"
          onClick={() => setMobileOpen(false)} />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex flex-col bg-navy-900 text-slate-300
          transition-all duration-200 lg:static
          ${mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}
          ${collapsed ? 'w-16' : 'w-64'}`}
      >
        {/* Logo */}
        <div className="flex h-14 items-center gap-3 px-4 text-white border-b border-navy-800">
          <Link to="/">
            <div className="rounded-lg bg-emerald-500 p-1.5 shrink-0">
              <Warehouse size={18} />
            </div>
          </Link>
          {!collapsed && (
            <Link to="/" className="font-bold tracking-tight text-white hover:text-emerald-300 truncate">
              SmartStock
            </Link>
          )}
        </div>

        {/* Nav */}
        <nav className="flex-1 px-2 py-4 space-y-1">
          {NAV.map(({ to, label, Icon }) => (
            <NavLink key={to} to={to} end={to === '/'}
              onClick={() => setMobileOpen(false)}
              title={collapsed ? label : undefined}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition
                 ${isActive
                   ? 'bg-emerald-500/20 text-emerald-300'
                   : 'hover:bg-white/5 hover:text-white'}`
              }
            >
              <Icon size={18} className="shrink-0" />
              {!collapsed && <span>{label}</span>}
            </NavLink>
          ))}
        </nav>

        {/* Collapse toggle (desktop) */}
        <button onClick={() => setCollapsed(c => !c)}
          className="m-2 hidden lg:flex items-center justify-center gap-2 rounded-lg py-2 text-xs hover:bg-white/5">
          {collapsed
            ? <ChevronRight size={15} />
            : <><ChevronLeft size={15} /><span>Collapse</span></>
          }
        </button>
      </aside>

      {/* Main */}
      <div className="min-w-0 flex-1 flex flex-col">
        {/* Slim top bar */}
        <header className="sticky top-0 z-20 flex h-12 items-center gap-3
          border-b border-slate-200 bg-white/95 px-4 backdrop-blur">
          <button className="lg:hidden" onClick={() => setMobileOpen(o => !o)}>
            <Menu size={20} />
          </button>
          <span className="text-sm font-semibold text-slate-700 ml-1">
            SmartStock
          </span>
          <span className="ml-auto text-xs text-slate-400">
            FreshRetailNet-50K · LGB Hurdle · 865 products
          </span>
        </header>

        <main className="flex-1 p-4 sm:p-6">
          <AppRoutes />
        </main>
      </div>
    </div>
  )
}

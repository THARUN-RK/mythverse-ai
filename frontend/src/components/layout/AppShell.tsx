import { useEffect, useState, type ReactNode } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  BarChart3,
  BookOpen,
  Clapperboard,
  Compass,
  DollarSign,
  FileText,
  Film,
  FolderKanban,
  Languages,
  LayoutDashboard,
  LogOut,
  Menu,
  Mic,
  Plus,
  Scissors,
  Send,
  Settings,
  Users,
  X,
} from 'lucide-react';
import { fetchSystemHealth } from '../../api/health';
import { useAuth } from '../../context/auth-context';
import type { HealthResponse } from '../../types';

interface NavGroup {
  label: string;
  items: {
    to: string;
    label: string;
    icon: typeof LayoutDashboard;
    phaseBadge?: string;
  }[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    label: 'Workspace',
    items: [
      { to: '/dashboard', label: 'Main Dashboard', icon: LayoutDashboard },
      { to: '/projects', label: 'Project Library', icon: FolderKanban },
    ],
  },
  {
    label: 'Production Pipeline',
    items: [
      { to: '/studio/research', label: 'Research Studio', icon: Compass },
      { to: '/studio/scripts', label: 'Script Editor', icon: FileText },
      { to: '/studio/scenes', label: 'Scene Manager', icon: Clapperboard },
      { to: '/studio/characters', label: 'Character Library', icon: Users },
      { to: '/studio/video', label: 'Video Studio', icon: Film },
      { to: '/studio/voice', label: 'Voice Studio', icon: Mic },
      { to: '/studio/languages', label: 'Language Manager', icon: Languages },
      { to: '/studio/editor', label: 'Video Editor', icon: Scissors },
      { to: '/studio/publishing', label: 'Publishing Studio', icon: Send },
    ],
  },
  {
    label: 'Operations',
    items: [
      { to: '/ops/analytics', label: 'Analytics', icon: BarChart3 },
      { to: '/ops/cost', label: 'Cost Monitoring', icon: DollarSign },
      { to: '/ops/settings', label: 'API Settings', icon: Settings },
    ],
  },
];

interface AppShellProps {
  children: ReactNode;
  onNewProject?: () => void;
}

export function AppShell({ children, onNewProject }: AppShellProps) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthFailed, setHealthFailed] = useState(false);

  useEffect(() => {
    let active = true;
    fetchSystemHealth()
      .then((res) => {
        if (active) {
          setHealth(res);
          setHealthFailed(res.status !== 'healthy');
        }
      })
      .catch(() => {
        if (active) {
          setHealth(null);
          setHealthFailed(true);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const handleSignOut = () => {
    logout();
    navigate('/auth');
  };

  return (
    <div className="min-h-screen bg-[#060911] text-[#f5f2eb] flex">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/70 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-68 bg-[#080d19] border-r border-slate-800/70 flex flex-col transition-transform duration-200 lg:static lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between px-5 h-16 border-b border-slate-800/70">
          <Link to="/" className="flex items-center gap-2.5">
            <span className="h-8 w-8 rounded-lg bg-[#d4af37]/15 border border-[#d4af37]/40 flex items-center justify-center text-[#e7c868]">
              <BookOpen className="h-4 w-4" />
            </span>
            <div className="leading-tight">
              <span className="font-display text-sm font-semibold tracking-wider text-[#f5f2eb] block">
                MYTHVERSE AI
              </span>
              <span className="text-[11px] text-slate-400">Production Studio</span>
            </div>
          </Link>
          <button
            type="button"
            className="lg:hidden text-slate-400 hover:text-white p-1"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-6">
          {NAV_GROUPS.map((group) => (
            <div key={group.label}>
              <p className="px-3 mb-2 text-[11px] font-semibold uppercase tracking-widest text-slate-500">
                {group.label}
              </p>
              <ul className="space-y-1">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <li key={item.to}>
                      <NavLink
                        to={item.to}
                        onClick={() => setSidebarOpen(false)}
                        className={({ isActive }) =>
                          `flex items-center justify-between px-3 py-2 rounded-lg text-sm transition-colors ${
                            isActive
                              ? 'bg-[#d4af37]/15 text-[#e7c868] border border-[#d4af37]/30'
                              : 'text-slate-300 hover:text-white hover:bg-slate-800/50 border border-transparent'
                          }`
                        }
                      >
                        <span className="flex items-center gap-2.5 truncate">
                          <Icon className="h-4 w-4 shrink-0" />
                          <span className="truncate">{item.label}</span>
                        </span>
                        {item.phaseBadge && (
                          <span className="text-[10px] font-mono-code px-1.5 py-0.5 rounded bg-slate-800/90 text-slate-400">
                            {item.phaseBadge}
                          </span>
                        )}
                      </NavLink>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </nav>

        <div className="p-4 border-t border-slate-800/70 space-y-3">
          {user && (
            <div className="flex items-center justify-between gap-2">
              <div className="min-w-0">
                <p className="text-sm font-medium text-[#f5f2eb] truncate">{user.full_name}</p>
                <p className="text-xs text-slate-400 truncate">{user.email}</p>
              </div>
              <span className="text-[10px] uppercase tracking-wider px-2 py-0.5 rounded bg-[#d4af37]/15 text-[#e7c868] border border-[#d4af37]/30">
                {user.role}
              </span>
            </div>
          )}
          <button
            type="button"
            onClick={handleSignOut}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-xs font-medium text-slate-300 hover:text-white bg-slate-900 hover:bg-slate-800 border border-slate-800 transition-colors cursor-pointer"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 border-b border-slate-800/70 bg-[#080d19]/80 backdrop-blur-md px-4 sm:px-6 flex items-center justify-between gap-4 sticky top-0 z-20">
          <div className="flex items-center gap-3">
            <button
              type="button"
              className="lg:hidden text-slate-300 hover:text-white p-1.5 rounded-lg border border-slate-800"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>

            <div className="flex items-center gap-2 text-xs">
              <span
                className={`h-2 w-2 rounded-full ${
                  health?.status === 'healthy'
                    ? 'bg-emerald-400'
                    : healthFailed
                      ? 'bg-rose-400'
                      : 'bg-amber-400'
                }`}
              />
              <span className="text-slate-300 font-medium">
                {health?.status === 'healthy'
                  ? `API & Database Connected (Phase ${health.phase})`
                  : health
                    ? 'Backend Degraded (DB Offline)'
                    : healthFailed
                      ? 'Backend Unreachable'
                      : 'Checking API Status...'}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {onNewProject && (
              <button
                type="button"
                id="header-create-project-btn"
                onClick={onNewProject}
                className="gold-action-btn inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs sm:text-sm cursor-pointer"
              >
                <Plus className="h-4 w-4" />
                New Story Project
              </button>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}

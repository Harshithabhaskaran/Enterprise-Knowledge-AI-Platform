
import { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  Bot,
  FileText,
  FolderOpen,
  LayoutDashboard,
  LogOut,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  Users,
  UploadCloud,
  Zap,
  RefreshCw,
} from 'lucide-react'

import { useAuth } from '../context/useAuth'
import api from '../services/api'
import Documents from './Documents'
import Assistant from './Assistant'

interface DashboardStats {
  total_documents: number
  total_chunks: number
  total_team_members: number
  ai_queries: number
  ai_queries_tracking_enabled: boolean
}

const navigation = [
  { label: 'Overview', icon: LayoutDashboard },
  { label: 'Documents', icon: FileText },
  { label: 'AI Assistant', icon: Bot },
  { label: 'Team Members', icon: Users },
  { label: 'Settings', icon: Settings },
]

export default function Dashboard() {
  const { user, logout } = useAuth()

  const [activePage, setActivePage] = useState('Overview')
  const [stats, setStats] = useState<DashboardStats | null>(null)
  const [isStatsLoading, setIsStatsLoading] = useState(false)
  const [statsError, setStatsError] = useState<string | null>(null)

  const loadStats = useCallback(async () => {
    const tenantId = localStorage.getItem('tenant_id')

    if (!tenantId) {
      setStatsError('Workspace information is unavailable. Please sign in again.')
      setStats(null)
      return
    }

    setIsStatsLoading(true)
    setStatsError(null)

    try {
      const response = await api.get<DashboardStats>(
        `/tenants/${tenantId}/stats/`,
      )

      setStats(response.data)
    } catch (error) {
      console.error('Failed to load dashboard statistics:', error)
      setStatsError(
        'Unable to load dashboard statistics. Please try again.',
      )
    } finally {
      setIsStatsLoading(false)
    }
  }, [])

  useEffect(() => {
    if (activePage === 'Overview') {
      void loadStats()
    }
  }, [activePage, loadStats])

  const formatValue = (value: number | undefined): string => {
    if (value === undefined) {
      return '—'
    }

    return value.toLocaleString()
  }

  const statCards = [
    {
      label: 'Total Documents',
      value: formatValue(stats?.total_documents),
      icon: FileText,
      description: 'Documents in your knowledge base',
    },
    {
      label: 'Knowledge Chunks',
      value: formatValue(stats?.total_chunks),
      icon: FolderOpen,
      description: 'Indexed knowledge segments',
    },
    {
      label: 'Team Members',
      value: formatValue(stats?.total_team_members),
      icon: Users,
      description: 'Members in your workspace',
    },
    {
      label: 'AI Queries',
      value: stats?.ai_queries_tracking_enabled
        ? formatValue(stats.ai_queries)
        : '—',
      icon: Activity,
      description: stats?.ai_queries_tracking_enabled
        ? 'Successfully tracked AI queries'
        : 'Query tracking unavailable',
    },
  ]

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-800">
      <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-200 bg-white md:flex">
        <div className="flex h-20 items-center gap-3 border-b border-slate-100 px-6">
          <div className="rounded-xl bg-indigo-600 p-2 text-white">
            <Sparkles size={22} />
          </div>
          <div>
            <h1 className="text-lg font-bold tracking-tight">KnowledgeAI</h1>
            <p className="text-xs text-slate-400">ENTERPRISE WORKSPACE</p>
          </div>
        </div>

        <div className="px-4 py-7">
          <p className="mb-3 px-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
            Workspace
          </p>

          <nav className="space-y-1">
            {navigation.map(({ label, icon: Icon }) => (
              <button
                key={label}
                onClick={() => setActivePage(label)}
                className={`flex w-full items-center gap-3 rounded-xl px-3 py-3 text-sm font-medium transition ${
                  activePage === label
                    ? 'bg-indigo-50 text-indigo-700'
                    : 'text-slate-500 hover:bg-slate-50 hover:text-slate-900'
                }`}
              >
                <Icon size={19} />
                {label}
              </button>
            ))}
          </nav>
        </div>

        <div className="mt-auto border-t border-slate-100 p-4">
          <div className="flex items-center gap-3 rounded-xl bg-slate-50 p-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-full bg-indigo-100 font-bold text-indigo-700">
              {user?.full_name?.charAt(0).toUpperCase() || 'U'}
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold">
                {user?.full_name || 'Workspace User'}
              </p>
              <p className="truncate text-xs text-slate-400">
                {user?.email || ''}
              </p>
            </div>
          </div>
          <button
            onClick={logout}
            className="mt-3 flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm text-slate-500 hover:bg-red-50 hover:text-red-600"
          >
            <LogOut size={17} />
            Sign out
          </button>
        </div>
      </aside>

      <main className="min-w-0 flex-1">
        <header className="flex h-20 items-center justify-between border-b border-slate-200 bg-white px-5 md:px-9">
          <div>
            <p className="text-sm text-slate-400">Workspace / {activePage}</p>
            <h2 className="text-xl font-bold">{activePage}</h2>
          </div>

          <div className="flex items-center gap-3">
            <button
              className="rounded-xl border border-slate-200 p-2.5 text-slate-500 hover:bg-slate-50"
              aria-label="Search"
            >
              <Search size={19} />
            </button>

            <div className="hidden text-right sm:block">
              <p className="text-sm font-semibold">{user?.full_name}</p>
              <p className="text-xs text-slate-400">{user?.role || 'Member'}</p>
            </div>

            <button
              onClick={logout}
              className="flex items-center gap-2 rounded-xl bg-red-50 px-4 py-2.5 text-sm font-semibold text-red-600 transition hover:bg-red-100"
            >
              <LogOut size={17} />
              <span>Sign out</span>
            </button>
          </div>
        </header>

        <div className="mx-auto max-w-7xl p-5 md:p-9">
          {activePage === 'Overview' && (
            <div className="space-y-8">
              <section className="flex flex-col justify-between gap-5 sm:flex-row sm:items-center">
                <div>
                  <h1 className="text-2xl font-bold tracking-tight">
                    Welcome back, {user?.full_name?.split(' ')[0] || 'there'}!
                  </h1>
                  <p className="mt-1 text-sm text-slate-500">
                    Your organization's knowledge workspace is ready.
                  </p>
                </div>
                <button
                  onClick={() => setActivePage('Documents')}
                  className="flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow-lg shadow-indigo-200 hover:bg-indigo-700"
                >
                  <UploadCloud size={18} />
                  Upload documents
                </button>
              </section>

              <section>
                <div className="mb-4 flex items-center justify-between">
                  <div>
                    <h3 className="font-semibold text-slate-800">
                      Workspace statistics
                    </h3>
                    <p className="mt-1 text-xs text-slate-400">
                      Live data from your organization's database
                    </p>
                  </div>

                  <button
                    onClick={() => void loadStats()}
                    disabled={isStatsLoading}
                    className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-600 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    <RefreshCw
                      size={16}
                      className={isStatsLoading ? 'animate-spin' : ''}
                    />
                    Refresh
                  </button>
                </div>

                {statsError && (
                  <div
                    role="alert"
                    className="mb-4 flex flex-col justify-between gap-3 rounded-xl border border-red-200 bg-red-50 p-4 sm:flex-row sm:items-center"
                  >
                    <p className="text-sm text-red-700">{statsError}</p>
                    <button
                      onClick={() => void loadStats()}
                      disabled={isStatsLoading}
                      className="text-sm font-semibold text-red-700 hover:text-red-900 disabled:opacity-50"
                    >
                      Try again
                    </button>
                  </div>
                )}

                <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
                  {statCards.map(({ label, value, icon: Icon, description }) => (
                    <div
                      key={label}
                      className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
                    >
                      <div className="mb-5 flex items-center justify-between">
                        <p className="text-sm font-medium text-slate-500">
                          {label}
                        </p>
                        <div className="rounded-xl bg-indigo-50 p-2.5 text-indigo-600">
                          <Icon size={20} />
                        </div>
                      </div>

                      <p className="text-3xl font-bold tabular-nums">
                        {isStatsLoading && !stats ? '...' : value}
                      </p>

                      <p className="mt-2 text-xs text-slate-400">
                        {description}
                      </p>
                    </div>
                  ))}
                </div>
              </section>

              <section className="grid gap-6 lg:grid-cols-3">
                <div className="rounded-2xl border border-slate-200 bg-white p-6 lg:col-span-2">
                  <div className="flex items-center gap-3">
                    <div className="rounded-xl bg-indigo-50 p-3 text-indigo-600">
                      <Zap size={23} />
                    </div>
                    <div>
                      <h3 className="font-bold">Get started</h3>
                      <p className="text-sm text-slate-500">
                        Set up your enterprise knowledge base.
                      </p>
                    </div>
                  </div>

                  <div className="mt-7 grid gap-4 sm:grid-cols-2">
                    <button
                      onClick={() => setActivePage('Documents')}
                      className="rounded-xl border border-slate-200 p-5 text-left transition hover:border-indigo-300 hover:bg-indigo-50/40"
                    >
                      <UploadCloud className="mb-4 text-indigo-600" size={24} />
                      <p className="font-semibold">Upload documents</p>
                      <p className="mt-1 text-sm text-slate-500">
                        Add files to your knowledge base.
                      </p>
                    </button>

                    <button
                      onClick={() => setActivePage('AI Assistant')}
                      className="rounded-xl border border-slate-200 p-5 text-left transition hover:border-indigo-300 hover:bg-indigo-50/40"
                    >
                      <Bot className="mb-4 text-indigo-600" size={24} />
                      <p className="font-semibold">Ask your AI assistant</p>
                      <p className="mt-1 text-sm text-slate-500">
                        Explore answers from your documents.
                      </p>
                    </button>
                  </div>
                </div>

                <div className="rounded-2xl bg-slate-900 p-6 text-white">
                  <div className="mb-5 flex items-center gap-2 text-indigo-300">
                    <ShieldCheck size={21} />
                    <span className="text-sm font-semibold">
                      Workspace security
                    </span>
                  </div>
                  <h3 className="text-xl font-bold">
                    Your data stays protected.
                  </h3>
                  <p className="mt-3 text-sm leading-6 text-slate-300">
                    Secure authentication and tenant-level access controls
                    protect your organization's workspace.
                  </p>
                  <div className="mt-7 rounded-xl bg-white/10 p-4">
                    <p className="text-xs text-slate-300">
                      Authentication status
                    </p>
                    <p className="mt-1 font-semibold text-emerald-300">
                      Authenticated
                    </p>
                  </div>
                </div>
              </section>
            </div>
          )}

          {activePage === 'Documents' && <Documents />}

          {activePage === 'AI Assistant' && <Assistant />}

          {activePage !== 'Overview' &&
            activePage !== 'Documents' &&
            activePage !== 'AI Assistant' && (
              <section className="rounded-2xl border border-slate-200 bg-white p-10 text-center">
                <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
                  <Sparkles size={26} />
                </div>
                <h2 className="text-xl font-bold">{activePage}</h2>
                <p className="mx-auto mt-2 max-w-md text-sm text-slate-500">
                  This workspace section will be connected to the backend in
                  the next implementation steps.
                </p>
              </section>
            )}
        </div>
      </main>
    </div>
  )
}

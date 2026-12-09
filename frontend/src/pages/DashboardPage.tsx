import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import {
  Activity, AlertTriangle, Bell, Bot, CheckCircle2, Cpu, GitBranch,
  Globe, LogOut, Plus, RefreshCw, ShieldAlert, Terminal, XCircle
} from 'lucide-react';
import {
  Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis
} from 'recharts';
import { api } from '../services/api';
import { useAuth } from '../contexts/AuthContext';

export const DashboardPage: React.FC = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const [projects, setProjects] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(searchParams.get('project'));
  const [metrics, setMetrics] = useState<any>(null);
  const [incidents, setIncidents] = useState<any[]>([]);
  const [agentEvents, setAgentEvents] = useState<any[]>([]);
  const [notifications, setNotifications] = useState<any[]>([]);
  const [activeTab, setActiveTab] = useState<'overview' | 'incidents' | 'agents' | 'settings'>('overview');
  const [checking, setChecking] = useState(false);
  const [investigatingId, setInvestigatingId] = useState<string | null>(null);
  const [sdkToken, setSdkToken] = useState<string | null>(null);

  const selectedProject = projects.find((p) => p.id === selectedId) || projects[0] || null;

  const loadProjects = async () => {
    const list = await api.listProjects();
    setProjects(list);
    if (!selectedId && list.length > 0) setSelectedId(list[0].id);
  };

  const loadProjectData = async (pid: string) => {
    const [m, incs, evts, notifs] = await Promise.all([
      api.getProjectMetrics(pid),
      api.getProjectIncidents(pid),
      api.getProjectAgents(pid),
      api.listNotifications(),
    ]);
    setMetrics(m);
    setIncidents(incs);
    setAgentEvents(evts);
    setNotifications(notifs);
  };

  useEffect(() => {
    loadProjects();
  }, []);

  useEffect(() => {
    if (!selectedProject) return;
    loadProjectData(selectedProject.id);

    const token = localStorage.getItem('az_token');
    if (!token) return;
    const es = new EventSource(`/api/stream/projects/${selectedProject.id}?token=${encodeURIComponent(token)}`);
    es.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data);
        if (payload.new_events && payload.new_events.length > 0) {
          loadProjectData(selectedProject.id);
        }
      } catch {
        // ignore parse errors
      }
    };
    return () => es.close();
  }, [selectedProject?.id]);

  const handleHealthCheck = async () => {
    if (!selectedProject) return;
    setChecking(true);
    try {
      await api.triggerHealthCheck(selectedProject.id);
      await loadProjects();
      await loadProjectData(selectedProject.id);
    } finally {
      setChecking(false);
    }
  };

  const handleInvestigate = async (incidentId: string) => {
    setInvestigatingId(incidentId);
    try {
      await api.investigateIncident(incidentId);
      if (selectedProject) await loadProjectData(selectedProject.id);
    } finally {
      setInvestigatingId(null);
    }
  };

  const handleApprove = async (incidentId: string) => {
    await api.approveRepair(incidentId, user?.email || 'owner');
    if (selectedProject) await loadProjectData(selectedProject.id);
  };

  const handleReject = async (incidentId: string) => {
    await api.rejectRepair(incidentId, user?.email || 'owner');
    if (selectedProject) await loadProjectData(selectedProject.id);
  };

  const handleGenerateToken = async () => {
    if (!selectedProject) return;
    const res = await api.createProjectToken(selectedProject.id);
    setSdkToken(res.token);
  };

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 flex">
      {/* Sidebar */}
      <aside className="w-64 border-r border-zinc-800/80 bg-zinc-900/30 p-4 flex flex-col justify-between">
        <div>
          <div className="flex items-center gap-2 px-2 py-2 mb-6">
            <Bot className="h-6 w-6 text-emerald-400" />
            <span className="font-semibold text-white">AgentZero</span>
          </div>

          <div className="px-2 mb-2 flex items-center justify-between text-xs font-medium text-zinc-400 uppercase tracking-wider">
            <span>Projects</span>
            <Link to="/onboarding" className="text-emerald-400 hover:text-emerald-300">
              <Plus className="h-4 w-4" />
            </Link>
          </div>

          <div className="space-y-1">
            {projects.map((p) => (
              <button
                key={p.id}
                onClick={() => setSelectedId(p.id)}
                className={`w-full flex items-center justify-between rounded-lg px-3 py-2 text-sm transition-colors ${
                  selectedProject?.id === p.id ? 'bg-zinc-800 text-white' : 'text-zinc-400 hover:bg-zinc-800/50 hover:text-zinc-200'
                }`}
              >
                <span className="truncate">{p.name}</span>
                <span className={`h-2 w-2 rounded-full ${
                  p.health_status === 'healthy' ? 'bg-emerald-400' : p.health_status === 'down' ? 'bg-red-400' : 'bg-amber-400'
                }`} />
              </button>
            ))}
            {projects.length === 0 && (
              <Link to="/onboarding" className="block rounded-lg border border-dashed border-zinc-800 p-3 text-center text-xs text-zinc-400 hover:border-zinc-700">
                + Connect your first project
              </Link>
            )}
          </div>
        </div>

        <div className="border-t border-zinc-800 pt-4 space-y-2">
          <div className="px-2 text-xs text-zinc-400 truncate">
            <div className="text-zinc-200 font-medium">{user?.name}</div>
            <div>{user?.org_name} · {user?.role}</div>
          </div>
          <button
            onClick={() => { logout(); navigate('/'); }}
            className="w-full flex items-center gap-2 rounded-lg px-2 py-1.5 text-xs text-zinc-400 hover:bg-zinc-800 hover:text-white"
          >
            <LogOut className="h-4 w-4" /> Sign out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 p-6 md:p-8 overflow-y-auto">
        {!selectedProject ? (
          <div className="h-full flex flex-col items-center justify-center text-center">
            <Bot className="h-12 w-12 text-emerald-400 mb-4" />
            <h2 className="text-xl font-semibold text-white">No projects connected yet</h2>
            <p className="mt-1 text-sm text-zinc-400">Connect a website URL or GitHub repository to start autonomous monitoring.</p>
            <Link to="/onboarding" className="mt-6 rounded-lg bg-emerald-500 px-5 py-2.5 text-sm font-semibold text-zinc-950 hover:bg-emerald-400">
              Connect Project
            </Link>
          </div>
        ) : (
          <div className="max-w-6xl mx-auto space-y-6">
            {/* Header */}
            <div className="flex flex-wrap items-center justify-between gap-4 border-b border-zinc-800/80 pb-5">
              <div>
                <div className="flex items-center gap-3">
                  <h1 className="text-2xl font-bold text-white">{selectedProject.name}</h1>
                  <span className="rounded-full border border-zinc-700 bg-zinc-800 px-2.5 py-0.5 text-xs text-zinc-300">
                    {selectedProject.environment}
                  </span>
                  <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                    selectedProject.health_status === 'healthy'
                      ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                      : selectedProject.health_status === 'down'
                      ? 'bg-red-500/10 text-red-400 border border-red-500/20'
                      : 'bg-amber-500/10 text-amber-400 border border-amber-500/20'
                  }`}>
                    {selectedProject.health_status.toUpperCase()}
                  </span>
                </div>
                <div className="mt-1 flex flex-wrap items-center gap-4 text-xs text-zinc-400">
                  {selectedProject.target_url && (
                    <span className="flex items-center gap-1"><Globe className="h-3.5 w-3.5" /> {selectedProject.target_url}</span>
                  )}
                  {selectedProject.github_repo && (
                    <span className="flex items-center gap-1"><GitBranch className="h-3.5 w-3.5" /> {selectedProject.github_repo} ({selectedProject.github_branch})</span>
                  )}
                </div>
              </div>

              <div className="flex items-center gap-3">
                <div className="relative rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 text-xs text-zinc-300 flex items-center gap-2">
                  <Bell className="h-4 w-4 text-zinc-400" />
                  <span>{unreadCount} alerts</span>
                </div>
                {selectedProject.target_url && (
                  <button
                    onClick={handleHealthCheck}
                    disabled={checking}
                    className="inline-flex items-center gap-2 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-zinc-950 hover:bg-emerald-400 disabled:opacity-50"
                  >
                    <RefreshCw className={`h-3.5 w-3.5 ${checking ? 'animate-spin' : ''}`} />
                    {checking ? 'Checking...' : 'Run Health Check'}
                  </button>
                )}
              </div>
            </div>

            {/* Tabs */}
            <div className="flex gap-2 border-b border-zinc-800/80 pb-2 text-sm">
              {(['overview', 'incidents', 'agents', 'settings'] as const).map((tab) => (
                <button
                  key={tab}
                  onClick={() => setActiveTab(tab)}
                  className={`rounded-lg px-3 py-1.5 capitalize transition-colors ${
                    activeTab === tab ? 'bg-zinc-800 text-white font-medium' : 'text-zinc-400 hover:text-zinc-200'
                  }`}
                >
                  {tab === 'agents' ? 'AI Activity' : tab}
                </button>
              ))}
            </div>

            {activeTab === 'overview' && (
              <div className="space-y-6">
                <div className="grid gap-4 md:grid-cols-4">
                  {[
                    { label: 'Uptime', value: `${metrics?.summary?.uptime_percentage ?? 100}%`, icon: CheckCircle2 },
                    { label: 'Avg Response', value: `${metrics?.summary?.avg_response_time_ms ?? 0} ms`, icon: Activity },
                    { label: 'P95 Latency', value: `${metrics?.summary?.p95_response_time_ms ?? 0} ms`, icon: Cpu },
                    { label: 'Error Rate', value: `${metrics?.summary?.error_rate_percentage ?? 0}%`, icon: AlertTriangle },
                  ].map((stat) => (
                    <div key={stat.label} className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
                      <div className="flex items-center justify-between text-xs text-zinc-400">
                        <span>{stat.label}</span>
                        <stat.icon className="h-4 w-4 text-emerald-400" />
                      </div>
                      <div className="mt-2 text-2xl font-bold text-white">{stat.value}</div>
                    </div>
                  ))}
                </div>

                <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-5">
                  <h3 className="text-sm font-medium text-white mb-4">Response Latency (ms)</h3>
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={metrics?.series || []}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
                        <XAxis dataKey="timestamp" tick={false} stroke="#52525b" />
                        <YAxis stroke="#71717a" fontSize={12} />
                        <Tooltip contentStyle={{ backgroundColor: '#18181b', borderColor: '#27272a' }} />
                        <Area type="monotone" dataKey="response_time_ms" stroke="#10b981" fill="#10b981" fillOpacity={0.15} />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>
            )}

            {activeTab === 'incidents' && (
              <div className="space-y-4">
                {incidents.length === 0 ? (
                  <div className="rounded-xl border border-zinc-800 bg-zinc-900/30 p-8 text-center text-sm text-zinc-400">
                    No incidents recorded for this project.
                  </div>
                ) : (
                  incidents.map((inc) => (
                    <div key={inc.incident_id} className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-5 space-y-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2.5">
                          <ShieldAlert className="h-5 w-5 text-amber-400" />
                          <span className="font-semibold text-white">{inc.incident_id}</span>
                          <span className="text-sm text-zinc-300">{inc.title}</span>
                        </div>
                        <span className="rounded-full bg-zinc-800 px-2.5 py-0.5 text-xs font-medium text-zinc-200">{inc.status}</span>
                      </div>

                      {inc.root_cause_report && (
                        <div className="rounded-lg border border-zinc-800 bg-zinc-950/60 p-3 text-xs text-zinc-300">
                          <strong className="text-emerald-400">Root Cause:</strong> {inc.root_cause_report.selected} (confidence: {Math.round(inc.root_cause_report.confidence * 100)}%)
                        </div>
                      )}

                      {inc.repair_patch && (
                        <pre className="rounded-lg border border-zinc-800 bg-zinc-950 p-3 text-xs text-emerald-300 overflow-x-auto">
                          {inc.repair_patch.diff}
                        </pre>
                      )}

                      <div className="flex items-center gap-3 pt-1">
                        {inc.status === 'DETECTED' && (
                          <button
                            onClick={() => handleInvestigate(inc.incident_id)}
                            disabled={investigatingId === inc.incident_id}
                            className="rounded-lg bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-zinc-950 hover:bg-emerald-400"
                          >
                            {investigatingId === inc.incident_id ? 'Investigating...' : 'Run AI Investigation'}
                          </button>
                        )}
                        {inc.status === 'AWAITING_APPROVAL' && (
                          <>
                            <button
                              onClick={() => handleApprove(inc.incident_id)}
                              className="inline-flex items-center gap-1 rounded-lg bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-zinc-950 hover:bg-emerald-400"
                            >
                              <CheckCircle2 className="h-3.5 w-3.5" /> Approve Patch
                            </button>
                            <button
                              onClick={() => handleReject(inc.incident_id)}
                              className="inline-flex items-center gap-1 rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-1.5 text-xs font-medium text-red-400 hover:bg-red-500/20"
                            >
                              <XCircle className="h-3.5 w-3.5" /> Reject
                            </button>
                          </>
                        )}
                      </div>
                    </div>
                  ))
                )}
              </div>
            )}

            {activeTab === 'agents' && (
              <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-5 space-y-3">
                <h3 className="text-sm font-medium text-white">Live Agent Activity Feed</h3>
                {agentEvents.length === 0 ? (
                  <p className="text-xs text-zinc-400">No agent events recorded yet. Run a health check or investigation.</p>
                ) : (
                  agentEvents.map((evt) => (
                    <div key={evt.id} className="flex items-start gap-3 border-b border-zinc-800/60 pb-3 text-xs">
                      <Terminal className="h-4 w-4 text-emerald-400 mt-0.5 shrink-0" />
                      <div>
                        <span className="font-mono text-emerald-400">{evt.agent_name}</span>
                        <span className="mx-2 text-zinc-600">·</span>
                        <span className="text-zinc-200">{evt.message}</span>
                      </div>
                    </div>
                  ))
                )}
              </div>
            )}

            {activeTab === 'settings' && (
              <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-6 space-y-4">
                <h3 className="text-base font-medium text-white">SDK & OpenTelemetry Instrumentation</h3>
                <p className="text-xs text-zinc-400">
                  Generate a project-scoped ingestion token to send application logs, metrics, and traces to AgentZero.
                </p>
                <button
                  onClick={handleGenerateToken}
                  className="rounded-lg bg-zinc-800 px-4 py-2 text-xs font-medium text-white hover:bg-zinc-700"
                >
                  Generate Project Token
                </button>
                {sdkToken && (
                  <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 font-mono text-xs text-emerald-300">
                    X-Project-Token: {sdkToken}
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
};

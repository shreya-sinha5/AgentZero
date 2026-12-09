import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bot, CheckCircle2, GitBranch, Globe, Shield } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../contexts/AuthContext';

export const OnboardingPage: React.FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [method, setMethod] = useState<'url' | 'github'>('url');
  const [name, setName] = useState('');
  const [targetUrl, setTargetUrl] = useState('http://localhost:8001/health');
  const [githubRepo, setGithubRepo] = useState('');
  const [githubBranch, setGithubBranch] = useState('main');
  const [environment, setEnvironment] = useState('production');
  const [frequency, setFrequency] = useState(60);
  const [automationLevel, setAutomationLevel] = useState(3);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleFinish = async () => {
    setError('');
    setLoading(true);
    try {
      const project = await api.createProject({
        name: name || 'My Application',
        environment,
        connection_type: method,
        target_url: method === 'url' ? targetUrl : undefined,
        github_repo: method === 'github' ? githubRepo : undefined,
        github_branch: githubBranch,
        monitoring_frequency_sec: frequency,
        automation_level: automationLevel,
      });
      navigate(`/dashboard?project=${project.id}`);
    } catch (err: any) {
      setError(err.message || 'Failed to create project');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 flex flex-col items-center justify-center px-4 py-12">
      <div className="flex items-center gap-2 mb-8">
        <Bot className="h-6 w-6 text-emerald-400" />
        <span className="text-lg font-semibold">AgentZero Onboarding</span>
      </div>

      <div className="w-full max-w-2xl rounded-xl border border-zinc-800 bg-zinc-900/60 p-8">
        <div className="flex items-center justify-between text-xs text-zinc-400 mb-6">
          <span>Workspace: <strong className="text-zinc-200">{user?.org_name}</strong></span>
          <span>Step {step} of 3</span>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-400">
            {error}
          </div>
        )}

        {step === 1 && (
          <div>
            <h2 className="text-xl font-semibold text-white">Connect your first project</h2>
            <p className="mt-1 text-sm text-zinc-400">Choose how AgentZero should monitor your application.</p>

            <div className="mt-6 grid gap-4 md:grid-cols-2">
              <button
                type="button"
                onClick={() => setMethod('url')}
                className={`rounded-xl border p-5 text-left transition-colors ${
                  method === 'url' ? 'border-emerald-500 bg-emerald-500/10' : 'border-zinc-800 bg-zinc-950/60 hover:border-zinc-700'
                }`}
              >
                <Globe className="h-6 w-6 text-emerald-400 mb-3" />
                <div className="font-medium text-white">Connect using URL</div>
                <div className="mt-1 text-xs text-zinc-400">Monitor HTTP status, latency, uptime, and SSL expiry.</div>
              </button>

              <button
                type="button"
                onClick={() => setMethod('github')}
                className={`rounded-xl border p-5 text-left transition-colors ${
                  method === 'github' ? 'border-emerald-500 bg-emerald-500/10' : 'border-zinc-800 bg-zinc-950/60 hover:border-zinc-700'
                }`}
              >
                <GitBranch className="h-6 w-6 text-emerald-400 mb-3" />
                <div className="font-medium text-white">Connect GitHub Repo</div>
                <div className="mt-1 text-xs text-zinc-400">Analyze commits, code changes, and propose PR patches.</div>
              </button>
            </div>

            <div className="mt-6 space-y-4">
              <div>
                <label className="block text-xs font-medium text-zinc-400 mb-1">Project Name</label>
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Production E-Commerce API"
                  className="w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-sm text-white focus:border-emerald-500 focus:outline-none"
                />
              </div>

              {method === 'url' ? (
                <div>
                  <label className="block text-xs font-medium text-zinc-400 mb-1">Website / Health Endpoint URL</label>
                  <input
                    type="url"
                    value={targetUrl}
                    onChange={(e) => setTargetUrl(e.target.value)}
                    placeholder="https://example.com"
                    className="w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-sm text-white focus:border-emerald-500 focus:outline-none"
                  />
                </div>
              ) : (
                <div className="grid gap-4 md:grid-cols-2">
                  <div>
                    <label className="block text-xs font-medium text-zinc-400 mb-1">Repository (owner/repo)</label>
                    <input
                      type="text"
                      value={githubRepo}
                      onChange={(e) => setGithubRepo(e.target.value)}
                      placeholder="shreya-sinha5/AgentZero"
                      className="w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-sm text-white focus:border-emerald-500 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-zinc-400 mb-1">Branch</label>
                    <input
                      type="text"
                      value={githubBranch}
                      onChange={(e) => setGithubBranch(e.target.value)}
                      className="w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-sm text-white focus:border-emerald-500 focus:outline-none"
                    />
                  </div>
                </div>
              )}
            </div>

            <div className="mt-8 flex justify-end">
              <button
                type="button"
                onClick={() => setStep(2)}
                className="rounded-lg bg-emerald-500 px-5 py-2 text-sm font-semibold text-zinc-950 hover:bg-emerald-400"
              >
                Continue
              </button>
            </div>
          </div>
        )}

        {step === 2 && (
          <div>
            <h2 className="text-xl font-semibold text-white">Configure Monitoring</h2>
            <p className="mt-1 text-sm text-zinc-400">Set environment and check frequency.</p>

            <div className="mt-6 grid gap-4 md:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-zinc-400 mb-1">Environment</label>
                <select
                  value={environment}
                  onChange={(e) => setEnvironment(e.target.value)}
                  className="w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-sm text-white"
                >
                  <option value="production">Production</option>
                  <option value="staging">Staging</option>
                  <option value="development">Development</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-zinc-400 mb-1">Monitoring Frequency</label>
                <select
                  value={frequency}
                  onChange={(e) => setFrequency(Number(e.target.value))}
                  className="w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-sm text-white"
                >
                  <option value={30}>Every 30 seconds</option>
                  <option value={60}>Every 60 seconds</option>
                  <option value={300}>Every 5 minutes</option>
                </select>
              </div>
            </div>

            <div className="mt-8 flex justify-between">
              <button type="button" onClick={() => setStep(1)} className="text-sm text-zinc-400 hover:text-white">Back</button>
              <button
                type="button"
                onClick={() => setStep(3)}
                className="rounded-lg bg-emerald-500 px-5 py-2 text-sm font-semibold text-zinc-950 hover:bg-emerald-400"
              >
                Continue
              </button>
            </div>
          </div>
        )}

        {step === 3 && (
          <div>
            <h2 className="text-xl font-semibold text-white">Automation & Approval Policy</h2>
            <p className="mt-1 text-sm text-zinc-400">Control how much autonomy AgentZero has for this project.</p>

            <div className="mt-6 space-y-3">
              {[
                { level: 1, title: 'Level 1 — Monitor Only', desc: 'Monitors health and creates incidents.' },
                { level: 2, title: 'Level 2 — Assisted', desc: 'Investigates incidents and recommends root-cause fixes.' },
                { level: 3, title: 'Level 3 — Approval Required (Recommended)', desc: 'Generates patches, runs sandbox tests, and waits for human approval.' },
                { level: 4, title: 'Level 4 — Controlled Autonomy', desc: 'Executes explicitly authorized low-risk recovery within policy limits.' },
              ].map((item) => (
                <button
                  key={item.level}
                  type="button"
                  onClick={() => setAutomationLevel(item.level)}
                  className={`w-full rounded-xl border p-4 text-left flex items-start gap-3 ${
                    automationLevel === item.level ? 'border-emerald-500 bg-emerald-500/10' : 'border-zinc-800 bg-zinc-950/60'
                  }`}
                >
                  <Shield className="h-5 w-5 text-emerald-400 mt-0.5 shrink-0" />
                  <div>
                    <div className="text-sm font-medium text-white">{item.title}</div>
                    <div className="text-xs text-zinc-400">{item.desc}</div>
                  </div>
                </button>
              ))}
            </div>

            <div className="mt-8 flex justify-between">
              <button type="button" onClick={() => setStep(2)} className="text-sm text-zinc-400 hover:text-white">Back</button>
              <button
                type="button"
                disabled={loading}
                onClick={handleFinish}
                className="inline-flex items-center gap-2 rounded-lg bg-emerald-500 px-5 py-2 text-sm font-semibold text-zinc-950 hover:bg-emerald-400 disabled:opacity-50"
              >
                <CheckCircle2 className="h-4 w-4" />
                {loading ? 'Running Initial Health Check...' : 'Connect & Open Dashboard'}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

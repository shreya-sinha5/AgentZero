import React from 'react';
import { Link } from 'react-router-dom';
import {
  Activity, ArrowRight, Bot, CheckCircle2, Cpu, GitBranch,
  Globe, Lock, ShieldCheck, Terminal, Zap
} from 'lucide-react';

export const LandingPage: React.FC = () => {
  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100">
      {/* Navbar */}
      <header className="sticky top-0 z-50 border-b border-zinc-800/80 bg-zinc-950/80 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500/10 border border-emerald-500/30">
              <Bot className="h-5 w-5 text-emerald-400" />
            </div>
            <span className="text-lg font-semibold tracking-tight">AgentZero</span>
          </div>
          <nav className="hidden md:flex items-center gap-8 text-sm text-zinc-400">
            <a href="#how-it-works" className="hover:text-zinc-100 transition-colors">How it works</a>
            <a href="#architecture" className="hover:text-zinc-100 transition-colors">Multi-Agent Engine</a>
            <a href="#security" className="hover:text-zinc-100 transition-colors">Safety & Control</a>
            <a href="#pricing" className="hover:text-zinc-100 transition-colors">Pricing</a>
          </nav>
          <div className="flex items-center gap-3">
            <Link to="/auth" className="text-sm text-zinc-300 hover:text-white px-3 py-1.5">
              Sign in
            </Link>
            <Link
              to="/auth?mode=register"
              className="rounded-lg bg-emerald-500 px-4 py-2 text-sm font-medium text-zinc-950 hover:bg-emerald-400 transition-colors"
            >
              Get Started
            </Link>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="relative overflow-hidden border-b border-zinc-900">
        <div className="mx-auto max-w-7xl px-6 py-24 md:py-32">
          <div className="max-w-3xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-emerald-500/20 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-400 mb-6">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
              Autonomous Multi-Agent SRE Platform
            </div>
            <h1 className="text-4xl md:text-6xl font-bold tracking-tight text-white leading-[1.1]">
              Your Autonomous AI Operations Engineer.
            </h1>
            <p className="mt-6 text-lg md:text-xl text-zinc-400 leading-relaxed max-w-2xl">
              Connect your applications. Let AI monitor, investigate and resolve operational problems before they impact your users.
            </p>
            <div className="mt-10 flex flex-wrap items-center gap-4">
              <Link
                to="/auth?mode=register"
                className="inline-flex items-center gap-2 rounded-lg bg-emerald-500 px-6 py-3 text-sm font-semibold text-zinc-950 hover:bg-emerald-400 transition-colors"
              >
                Get Started <ArrowRight className="h-4 w-4" />
              </Link>
              <a
                href="#how-it-works"
                className="inline-flex items-center gap-2 rounded-lg border border-zinc-800 bg-zinc-900/60 px-6 py-3 text-sm font-medium text-zinc-200 hover:bg-zinc-800 transition-colors"
              >
                Explore Platform
              </a>
            </div>
          </div>
        </div>
      </section>

      {/* How it works */}
      <section id="how-it-works" className="mx-auto max-w-7xl px-6 py-20 border-b border-zinc-900">
        <h2 className="text-2xl md:text-3xl font-semibold tracking-tight">From connection to autonomous recovery</h2>
        <p className="mt-2 text-zinc-400">No CLI setup required. Connect via URL or GitHub in under 60 seconds.</p>
        <div className="mt-12 grid gap-6 md:grid-cols-3">
          {[
            { icon: Globe, title: '1. Connect URL or GitHub', desc: 'Monitor any live endpoint for uptime, latency, and SSL expiry, or link a repository for deep code-level root cause analysis.' },
            { icon: Cpu, title: '2. Multi-Agent Investigation', desc: 'Deterministic anomaly detection triggers Diagnostic, Root Cause, Repair, Testing, and Security agents in a controlled workflow.' },
            { icon: ShieldCheck, title: '3. Human-Approved Recovery', desc: 'Review evidence-backed root causes, patch diffs, and sandbox test results. Approve or reject with one click and automatic rollback.' },
          ].map((item) => (
            <div key={item.title} className="rounded-xl border border-zinc-800/80 bg-zinc-900/40 p-6">
              <item.icon className="h-6 w-6 text-emerald-400 mb-4" />
              <h3 className="text-lg font-medium text-white">{item.title}</h3>
              <p className="mt-2 text-sm text-zinc-400 leading-relaxed">{item.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Multi-Agent Architecture */}
      <section id="architecture" className="mx-auto max-w-7xl px-6 py-20 border-b border-zinc-900">
        <div className="grid gap-12 lg:grid-cols-2 items-center">
          <div>
            <h2 className="text-2xl md:text-3xl font-semibold tracking-tight">Evidence-driven multi-agent orchestration</h2>
            <p className="mt-4 text-zinc-400 leading-relaxed">
              Every agent operates through a least-privilege Tool Gateway with strict allowlists, secret redaction, and append-only audit logs.
            </p>
            <ul className="mt-6 space-y-3 text-sm text-zinc-300">
              {[
                'Monitoring Agent — Deterministic health checks, latency & error-rate anomaly detection',
                'Investigation & Root Cause Agents — Correlates telemetry, traces & disconfirming evidence',
                'Repair & Testing Agents — Generates isolated Git diffs & validates in sandbox',
                'Security Agent — Scans patches for vulnerabilities with deployment veto power',
              ].map((line) => (
                <li key={line} className="flex items-start gap-2.5">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400 mt-0.5 shrink-0" />
                  <span>{line}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-6 font-mono text-xs text-zinc-300 space-y-2.5">
            <div className="text-zinc-500">// Live AgentZero State Machine</div>
            <div className="flex items-center gap-2 text-emerald-400"><Activity className="h-4 w-4" /> DETECTED → INVESTIGATING</div>
            <div className="pl-6 text-zinc-400">├─ DiagnosticAgent: 3 findings correlated (conf: 0.92)</div>
            <div className="pl-6 text-zinc-400">└─ RootCauseAgent: Unindexed query scan identified</div>
            <div className="flex items-center gap-2 text-amber-400"><GitBranch className="h-4 w-4" /> REPAIR_PROPOSED → VALIDATING</div>
            <div className="pl-6 text-zinc-400">├─ RepairAgent: Patch on branch agentzero/inc-1001-1</div>
            <div className="pl-6 text-zinc-400">├─ TestingAgent: 15/15 tests PASS (-85% latency)</div>
            <div className="pl-6 text-zinc-400">└─ SecurityAgent: Bandit & Semgrep PASS (veto=false)</div>
            <div className="flex items-center gap-2 text-sky-400"><Lock className="h-4 w-4" /> AWAITING_APPROVAL → RESOLVED</div>
          </div>
        </div>
      </section>

      {/* Security & Integrations */}
      <section id="security" className="mx-auto max-w-7xl px-6 py-20 border-b border-zinc-900">
        <div className="grid gap-6 md:grid-cols-4">
          {[
            { icon: Lock, title: 'Tenant Isolation', desc: 'Strict organization-level isolation for projects, credentials, and incidents.' },
            { icon: ShieldCheck, title: 'SSRF Protection', desc: 'URL monitoring blocks internal metadata and unauthorized private endpoints.' },
            { icon: Terminal, title: 'OpenTelemetry & SDK', desc: 'Lightweight token-authenticated ingestion for logs, traces, and custom metrics.' },
            { icon: Zap, title: '4 Automation Levels', desc: 'From Monitor Only (L1) to Approval Required (L3) and Controlled Autonomy (L4).' },
          ].map((f) => (
            <div key={f.title} className="rounded-xl border border-zinc-800/70 bg-zinc-900/30 p-5">
              <f.icon className="h-5 w-5 text-emerald-400 mb-3" />
              <h3 className="font-medium text-white text-sm">{f.title}</h3>
              <p className="mt-1.5 text-xs text-zinc-400 leading-relaxed">{f.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Pricing */}
      <section id="pricing" className="mx-auto max-w-7xl px-6 py-20">
        <h2 className="text-2xl font-semibold tracking-tight text-center">Simple, transparent plans</h2>
        <div className="mt-10 grid gap-6 md:grid-cols-3">
          {[
            { name: 'Developer', price: '$0', desc: 'For side projects & URL monitoring', features: ['Up to 3 connected projects', '60s URL health checks', 'AI root-cause analysis'] },
            { name: 'Team SRE', price: '$49', desc: 'For growing engineering teams', features: ['Unlimited projects & org members', 'GitHub PR repair proposals', 'OpenTelemetry & SDK ingestion'] },
            { name: 'Enterprise', price: 'Custom', desc: 'For mission-critical infrastructure', features: ['Dedicated sandbox runners', 'Custom RBAC & audit exports', 'SLA & priority support'] },
          ].map((plan) => (
            <div key={plan.name} className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-6 flex flex-col justify-between">
              <div>
                <h3 className="text-lg font-medium text-white">{plan.name}</h3>
                <div className="mt-2 text-3xl font-bold text-white">{plan.price}<span className="text-sm font-normal text-zinc-400">{plan.price !== 'Custom' ? '/mo' : ''}</span></div>
                <p className="mt-1 text-sm text-zinc-400">{plan.desc}</p>
                <ul className="mt-6 space-y-2.5 text-sm text-zinc-300">
                  {plan.features.map((feat) => (
                    <li key={feat} className="flex items-center gap-2">
                      <CheckCircle2 className="h-4 w-4 text-emerald-400" /> {feat}
                    </li>
                  ))}
                </ul>
              </div>
              <Link
                to="/auth?mode=register"
                className="mt-8 block w-full rounded-lg border border-zinc-700 bg-zinc-800/80 py-2 text-center text-sm font-medium text-white hover:bg-zinc-700 transition-colors"
              >
                Start with {plan.name}
              </Link>
            </div>
          ))}
        </div>
      </section>

      <footer className="border-t border-zinc-900 py-8 text-center text-xs text-zinc-500">
        AgentZero Autonomous SRE Platform · Built for reliable operations
      </footer>
    </div>
  );
};

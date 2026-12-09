const API_BASE = '/api';

export function getToken(): string | null {
  return localStorage.getItem('az_token');
}

export function setToken(token: string | null) {
  if (token) localStorage.setItem('az_token', token);
  else localStorage.removeItem('az_token');
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> || {}),
  };
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || `Request failed (${res.status})`);
  }
  return res.json();
}

export const api = {
  // Auth
  register: (data: { email: string; name: string; password: string; organization_name?: string }) =>
    request<{ access_token: string; user: any }>('/auth/register', { method: 'POST', body: JSON.stringify(data) }),
  login: (data: { email: string; password: string }) =>
    request<{ access_token: string; user: any }>('/auth/login', { method: 'POST', body: JSON.stringify(data) }),
  me: () => request<{ user: any }>('/auth/me'),
  logout: () => request('/auth/logout', { method: 'POST' }),

  // Projects
  listProjects: () => request<any[]>('/projects'),
  createProject: (data: any) => request<any>('/projects', { method: 'POST', body: JSON.stringify(data) }),
  getProject: (id: string) => request<any>(`/projects/${id}`),
  updateProject: (id: string, data: any) => request<any>(`/projects/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
  deleteProject: (id: string) => request<any>(`/projects/${id}`, { method: 'DELETE' }),
  connectUrl: (id: string, data: any) => request<any>(`/projects/${id}/connect-url`, { method: 'POST', body: JSON.stringify(data) }),
  connectGithub: (id: string, data: any) => request<any>(`/projects/${id}/connect-github`, { method: 'POST', body: JSON.stringify(data) }),
  triggerHealthCheck: (id: string) => request<any>(`/projects/${id}/health-check`, { method: 'POST' }),
  getProjectMetrics: (id: string, limit = 50) => request<any>(`/projects/${id}/metrics?limit=${limit}`),
  getProjectIncidents: (id: string) => request<any[]>(`/projects/${id}/incidents`),
  getProjectAgents: (id: string) => request<any[]>(`/projects/${id}/agents`),
  createProjectToken: (id: string, label = 'sdk-token') => request<any>(`/projects/${id}/tokens?label=${encodeURIComponent(label)}`, { method: 'POST' }),

  // Incidents & Repairs
  investigateIncident: (id: string) => request<any>(`/incidents/${id}/investigate`, { method: 'POST' }),
  getIncidentTimeline: (id: string) => request<any[]>(`/incidents/${id}/timeline`),
  approveRepair: (id: string, approver: string, comments = '') =>
    request<any>(`/repairs/${id}/approve`, { method: 'POST', body: JSON.stringify({ approver, decision: 'approved', comments }) }),
  rejectRepair: (id: string, approver: string, comments = '') =>
    request<any>(`/repairs/${id}/reject`, { method: 'POST', body: JSON.stringify({ approver, decision: 'rejected', comments }) }),

  // Notifications
  listNotifications: () => request<any[]>('/notifications'),
  markNotificationRead: (id: string) => request<any>(`/notifications/${id}/read`, { method: 'POST' }),

  // GitHub
  listGithubRepos: (username: string) => request<any>(`/integrations/github/repositories?username=${encodeURIComponent(username)}`),
};

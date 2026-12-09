const API_BASE = '/api';
const TOKEN_KEY = 'deploysense_token';
const USER_KEY = 'deploysense_user';

export function getStoredAuth() {
  const token = localStorage.getItem(TOKEN_KEY);
  const rawUser = localStorage.getItem(USER_KEY);
  try {
    return { token, user: rawUser ? JSON.parse(rawUser) : null };
  } catch {
    return { token: null, user: null };
  }
}

export function setStoredAuth(token, user) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearStoredAuth() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

async function request(path, options = {}) {
  const token = localStorage.getItem(TOKEN_KEY);
  const isFormData = options.body instanceof FormData;
  const headers = {
    ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const err = await res.json();
      if (Array.isArray(err.detail)) {
        detail = err.detail.map((d) => d.msg).join(', ');
      } else {
        detail = err.detail || detail;
      }
    } catch {
      // ignore
    }
    const error = new Error(detail);
    error.status = res.status;
    throw error;
  }
  return res.json();
}

export const api = {
  getAuthStatus: () => request('/auth/status'),
  login: (payload) => request('/auth/login', { method: 'POST', body: JSON.stringify(payload) }),
  register: (payload) => request('/auth/register', { method: 'POST', body: JSON.stringify(payload) }),
  me: () => request('/auth/me'),
  getDemoState: () => request('/demo/state'),
  getMyProfile: () => request('/profile/me'),
  updateMyProfile: (payload) =>
    request('/profile/me', { method: 'PUT', body: JSON.stringify(payload) }),
  ingestAccount: (payload) =>
    request('/account/ingest', { method: 'POST', body: JSON.stringify(payload) }),
  ingestAccountFile: (formData) =>
    request('/account/ingest-file', { method: 'POST', body: formData }),
  deleteAccount: (accountId) =>
    request(`/account/${accountId}`, { method: 'DELETE' }),
  profileAssociate: (payload) =>
    request('/associate/profile', { method: 'POST', body: JSON.stringify(payload) }),
  profileAssociateFile: (formData) =>
    request('/associate/profile-file', { method: 'POST', body: formData }),
  generateElai: (payload) =>
    request('/prep/elai', { method: 'POST', body: JSON.stringify(payload) }),
  generateMcq: (payload) =>
    request('/mcq/generate', { method: 'POST', body: JSON.stringify(payload) }),
  submitMcq: (payload) =>
    request('/mcq/submit', { method: 'POST', body: JSON.stringify(payload) }),
  runSandbox: (payload) =>
    request('/sandbox/run', { method: 'POST', body: JSON.stringify(payload) }),
  evaluateInterview: (payload) =>
    request('/interview/evaluate', { method: 'POST', body: JSON.stringify(payload) }),
  getReadiness: (associateId) => request(`/readiness/${associateId}`),
  setDeployDecision: (associateId, approved, notes = '') =>
    request(`/readiness/${associateId}/deploy`, {
      method: 'POST',
      body: JSON.stringify({ approved, notes }),
    }),
  downloadReadinessPdf: async (associateId, filename = 'Readiness_Report.pdf') => {
    const token = localStorage.getItem(TOKEN_KEY);
    const res = await fetch(`${API_BASE}/readiness/${associateId}/report.pdf`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) {
      throw new Error('Could not generate PDF report.');
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  },

  // 20-Day Schedule
  generateSchedule: (payload) =>
    request('/schedule/generate', { method: 'POST', body: JSON.stringify(payload) }),
  getMySchedule: () => request('/schedule/me'),
  completeScheduleDay: (dayNumber) =>
    request(`/schedule/day/${dayNumber}/complete`, { method: 'POST' }),

  // Interview Slot Booking
  getAvailableSlots: (dateStr) =>
    request(`/slots/available${dateStr ? `?date=${encodeURIComponent(dateStr)}` : ''}`),
  bookSlot: (payload) =>
    request('/slots/book', { method: 'POST', body: JSON.stringify(payload) }),
  getMySlots: () => request('/slots/me'),
  launchSlot: (slotId) => request(`/slots/${slotId}/launch`, { method: 'POST' }),
  cancelSlot: (slotId) => request(`/slots/${slotId}`, { method: 'DELETE' }),

  // Proctoring Vision Check
  analyzeProctorFrame: (imageBase64) =>
    request('/proctor/analyze-frame', {
      method: 'POST',
      body: JSON.stringify({ image_base64: imageBase64 }),
    }),

  // Notifications
  getNotifications: () => request('/notifications/me'),
  markNotificationRead: (notifId) =>
    request(`/notifications/${notifId}/read`, { method: 'POST' }),
  markAllNotificationsRead: () =>
    request('/notifications/mark-all-read', { method: 'POST' }),

  // Manager & Team Supervision
  getManagers: () => request('/auth/managers'),
  getManagerEmployees: () => request('/manager/employees'),
  getAvailableAssociates: () => request('/manager/available-associates'),
  addManagerEmployee: (payload) =>
    request('/manager/employees', { method: 'POST', body: JSON.stringify(payload) }),
  assignExistingEmployee: (userId) =>
    request('/manager/employees/assign', {
      method: 'POST',
      body: JSON.stringify({ user_id: userId }),
    }),
  getManagerEmployeeReadiness: (associateId) =>
    request(`/manager/employees/${associateId}/readiness`),
  verifyEmployeeSkill: (associateId, payload) =>
    request(`/manager/employees/${associateId}/verify-skill`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
};

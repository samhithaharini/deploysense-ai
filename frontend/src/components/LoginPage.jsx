import React, { useEffect, useState } from 'react';
import { ShieldCheck, Lock, ArrowRight, Eye, EyeOff, CheckCircle2, Circle } from 'lucide-react';
import { api } from '../api';

export default function LoginPage({ onAuthenticated }) {
  const [mode, setMode] = useState('login'); // 'login' | 'register'
  const [firstTimeHint, setFirstTimeHint] = useState(false);
  const [name, setName] = useState('');
  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [role, setRole] = useState('associate');
  const [managers, setManagers] = useState([]);
  const [managerId, setManagerId] = useState('');
  const [managersLoading, setManagersLoading] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    api
      .getAuthStatus()
      .then((res) => {
        if (res && res.has_users === false) {
          setMode('register');
          setRole('manager');
          setFirstTimeHint(true);
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (mode !== 'register') return;
    setManagersLoading(true);
    api
      .getManagers()
      .then((list) => {
        const rows = Array.isArray(list) ? list : [];
        setManagers(rows);
        if (rows.length > 0) {
          setManagerId((prev) => (prev && rows.some((m) => m.user_id === prev) ? prev : rows[0].user_id));
        } else {
          setManagerId('');
        }
      })
      .catch(() => setManagers([]))
      .finally(() => setManagersLoading(false));
  }, [mode]);

  const pwdChecks = {
    length: password.length >= 8,
    upper: /[A-Z]/.test(password),
    lower: /[a-z]/.test(password),
    digit: /[0-9]/.test(password),
  };
  const pwdStrong = pwdChecks.length && pwdChecks.upper && pwdChecks.lower && pwdChecks.digit;

  async function handleSubmit(e) {
    e.preventDefault();
    setError('');
    if (mode === 'register' && !pwdStrong) {
      setError('Please meet all password strength requirements before signing up.');
      return;
    }
    if (mode === 'register' && role === 'associate' && !managerId) {
      setError('Every Associate must belong to 1 Manager. Select a Manager or register a Manager first.');
      return;
    }

    setLoading(true);
    try {
      const res =
        mode === 'login'
          ? await api.login({ email, password })
          : await api.register({
              name,
              username: username.trim() || null,
              email,
              password,
              role,
              manager_id: role === 'associate' ? managerId : null,
            });
      onAuthenticated(res.access_token, res.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-slate-50 via-indigo-50/40 to-slate-100 p-4 sm:p-8">
      <div className="w-full max-w-md rounded-3xl border border-slate-200 bg-white p-8 shadow-xl">
        <div className="text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-600 text-white shadow-sm">
            <ShieldCheck className="h-6 w-6" />
          </div>
          <h1 className="mt-4 text-2xl font-bold text-slate-900">DeploySense AI</h1>
          <p className="mt-1 text-xs text-slate-500">
            Secure sign in &amp; internal readiness workspace.
          </p>
        </div>

        <div className="mt-6 grid grid-cols-2 rounded-xl bg-slate-100 p-1 text-xs font-semibold">
          <button
            type="button"
            onClick={() => {
              setMode('login');
              setError('');
            }}
            className={`rounded-lg py-2 transition ${
              mode === 'login' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500'
            }`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => {
              setMode('register');
              setError('');
            }}
            className={`rounded-lg py-2 transition ${
              mode === 'register' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500'
            }`}
          >
            Sign Up
          </button>
        </div>

        {firstTimeHint && mode === 'register' && (
          <div className="mt-4 rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-3 text-xs font-medium text-indigo-800">
            Welcome! No accounts exist yet — create your account below first, then you can sign in anytime.
          </div>
        )}

        {error && (
          <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-700">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          {mode === 'register' && (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-semibold text-slate-700">Full Name</label>
                <input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Your full name"
                  required
                  className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">Username</label>
                <input
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="e.g. john_dev"
                  className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
                />
              </div>
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-700">
              {mode === 'login' ? 'Email or Username' : 'Email Address'}
            </label>
            <input
              type={mode === 'register' ? 'email' : 'text'}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder={mode === 'login' ? 'you@company.com or username' : 'you@company.com'}
              required
              className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700">Password</label>
            <div className="relative mt-1">
              <input
                type={showPassword ? 'text' : 'password'}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={mode === 'register' ? 'Create a strong password' : 'Enter your password'}
                required
                className="w-full rounded-xl border border-slate-300 bg-white py-2.5 pl-3.5 pr-10 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
              />
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                aria-label="Toggle password visibility"
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>

            {mode === 'register' && (
              <div className="mt-2.5 grid grid-cols-2 gap-1.5 rounded-xl bg-slate-50 p-3 text-[11px]">
                {[
                  { ok: pwdChecks.length, label: '8+ characters' },
                  { ok: pwdChecks.upper, label: '1 uppercase letter' },
                  { ok: pwdChecks.lower, label: '1 lowercase letter' },
                  { ok: pwdChecks.digit, label: '1 number' },
                ].map((c) => (
                  <div
                    key={c.label}
                    className={`flex items-center gap-1.5 ${c.ok ? 'font-semibold text-emerald-700' : 'text-slate-500'}`}
                  >
                    {c.ok ? <CheckCircle2 className="h-3.5 w-3.5" /> : <Circle className="h-3.5 w-3.5" />}
                    {c.label}
                  </div>
                ))}
              </div>
            )}
          </div>

          {mode === 'register' && (
            <div>
              <label className="block text-xs font-semibold text-slate-700">Account Role</label>
              <div className="mt-1.5 grid grid-cols-2 gap-2.5">
                <button
                  type="button"
                  onClick={() => setRole('associate')}
                  className={`rounded-xl border p-2.5 text-left text-xs transition ${
                    role === 'associate'
                      ? 'border-indigo-500 bg-indigo-50 text-indigo-900'
                      : 'border-slate-200 text-slate-600 hover:bg-slate-50'
                  }`}
                >
                  <div className="font-bold">Employee / Candidate</div>
                  <div className="mt-0.5 text-[10px] opacity-80">Study plan &amp; interviews</div>
                </button>
                <button
                  type="button"
                  onClick={() => setRole('manager')}
                  className={`rounded-xl border p-2.5 text-left text-xs transition ${
                    role === 'manager'
                      ? 'border-indigo-500 bg-indigo-50 text-indigo-900'
                      : 'border-slate-200 text-slate-600 hover:bg-slate-50'
                  }`}
                >
                  <div className="font-bold">Manager</div>
                  <div className="mt-0.5 text-[10px] opacity-80">Manage team &amp; verify skills</div>
                </button>
              </div>

              {role === 'associate' && (
                <div className="mt-3">
                  <label className="block text-xs font-semibold text-slate-700">
                    Assigned Manager <span className="text-rose-600">*</span>
                  </label>
                  {managersLoading ? (
                    <div className="mt-1 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-500">
                      Loading managers...
                    </div>
                  ) : managers.length === 0 ? (
                    <div className="mt-1 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
                      No Manager accounts registered yet. Create a <strong>Manager</strong> account first so Associates can join a team.
                    </div>
                  ) : (
                    <select
                      value={managerId}
                      onChange={(e) => setManagerId(e.target.value)}
                      required
                      className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-900 focus:border-indigo-500 focus:outline-none"
                    >
                      {managers.map((m) => (
                        <option key={m.user_id} value={m.user_id}>
                          {m.name} ({m.email})
                        </option>
                      ))}
                    </select>
                  )}
                </div>
              )}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-3 text-sm font-semibold text-white shadow-sm hover:bg-indigo-500 disabled:opacity-50"
          >
            <Lock className="h-4 w-4" />
            {loading ? 'Please wait...' : mode === 'login' ? 'Sign In' : 'Create Account'}
            <ArrowRight className="h-4 w-4" />
          </button>
        </form>
      </div>
    </div>
  );
}

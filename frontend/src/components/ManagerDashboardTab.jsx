import React, { useEffect, useState } from 'react';
import {
  Users,
  UserPlus,
  CheckCircle2,
  ShieldCheck,
  AlertTriangle,
  FileDown,
  Rocket,
  RefreshCw,
  Clock,
  BadgeCheck,
  X,
} from 'lucide-react';
import { api } from '../api';

function parseSkillsInput(raw) {
  const skills = {};
  if (!raw || !raw.trim()) return skills;
  for (const part of raw.split(',')) {
    const trimmed = part.trim();
    if (!trimmed) continue;
    if (trimmed.includes(':')) {
      const [name, lvlStr] = trimmed.split(':');
      const num = parseInt(lvlStr, 10);
      if (name.trim()) {
        skills[name.trim()] = Number.isNaN(num) ? 70 : Math.max(0, Math.min(100, num));
      }
    } else {
      skills[trimmed] = 70;
    }
  }
  return skills;
}

function formatDateTime(iso) {
  if (!iso) return 'Not updated yet';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString();
}

export default function ManagerDashboardTab({ currentUser }) {
  const [employees, setEmployees] = useState([]);
  const [selectedAssociateId, setSelectedAssociateId] = useState('');
  const [readiness, setReadiness] = useState(null);
  const [loadingList, setLoadingList] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [error, setError] = useState('');
  const [banner, setBanner] = useState('');

  // Add / Assign Employee Panel State
  const [showAddForm, setShowAddForm] = useState(false);
  const [panelMode, setPanelMode] = useState('new'); // 'new' | 'existing'
  const [availableAssociates, setAvailableAssociates] = useState([]);
  const [selectedExistingUserId, setSelectedExistingUserId] = useState('');
  const [loadingAvailable, setLoadingAvailable] = useState(false);
  const [assigningEmp, setAssigningEmp] = useState(false);
  const [empName, setEmpName] = useState('');
  const [empEmail, setEmpEmail] = useState('');
  const [empPassword, setEmpPassword] = useState('');
  const [empRole, setEmpRole] = useState('Software Engineer');
  const [empSkillsText, setEmpSkillsText] = useState('');
  const [addingEmp, setAddingEmp] = useState(false);

  // Skill verification & deploy state
  const [verifyNotes, setVerifyNotes] = useState('');
  const [verifyingSkill, setVerifyingSkill] = useState('');
  const [deployBusy, setDeployBusy] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);

  async function loadEmployees(preferredAssociateId = null) {
    setLoadingList(true);
    setError('');
    try {
      const data = await api.getManagerEmployees();
      const rows = data.employees || [];
      setEmployees(rows);

      const nextId =
        (preferredAssociateId && rows.some((r) => r.associate_id === preferredAssociateId)
          ? preferredAssociateId
          : selectedAssociateId && rows.some((r) => r.associate_id === selectedAssociateId)
          ? selectedAssociateId
          : rows[0]?.associate_id) || '';

      setSelectedAssociateId(nextId);
      if (nextId) {
        await loadEmployeeReadiness(nextId);
      } else {
        setReadiness(null);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingList(false);
    }
  }

  async function loadEmployeeReadiness(associateId) {
    if (!associateId) return;
    setLoadingDetail(true);
    setError('');
    try {
      const dash = await api.getManagerEmployeeReadiness(associateId);
      setReadiness(dash);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingDetail(false);
    }
  }

  async function loadAvailableAssociates() {
    setLoadingAvailable(true);
    try {
      const data = await api.getAvailableAssociates();
      const rows = data.associates || [];
      setAvailableAssociates(rows);
      setSelectedExistingUserId(rows[0]?.user_id || '');
    } catch {
      setAvailableAssociates([]);
    } finally {
      setLoadingAvailable(false);
    }
  }

  useEffect(() => {
    loadEmployees();
    loadAvailableAssociates();
  }, []);

  async function handleAddEmployee(e) {
    e.preventDefault();
    setAddingEmp(true);
    setError('');
    setBanner('');
    try {
      const created = await api.addManagerEmployee({
        name: empName.trim(),
        email: empEmail.trim(),
        password: empPassword,
        job_role: empRole.trim() || 'Software Engineer',
        experience_years: 2.0,
        skills: parseSkillsInput(empSkillsText),
      });
      setEmpName('');
      setEmpEmail('');
      setEmpPassword('');
      setEmpSkillsText('');
      setShowAddForm(false);
      setBanner(`Added ${created.name} under your team.`);
      await Promise.all([loadEmployees(created.linked_associate_id), loadAvailableAssociates()]);
    } catch (err) {
      setError(err.message);
    } finally {
      setAddingEmp(false);
    }
  }

  async function handleAssignExisting(e) {
    e.preventDefault();
    if (!selectedExistingUserId) return;
    setAssigningEmp(true);
    setError('');
    setBanner('');
    try {
      const updated = await api.assignExistingEmployee(selectedExistingUserId);
      setShowAddForm(false);
      setBanner(`Assigned ${updated.name} to your team.`);
      await Promise.all([loadEmployees(updated.linked_associate_id), loadAvailableAssociates()]);
    } catch (err) {
      setError(err.message);
    } finally {
      setAssigningEmp(false);
    }
  }

  async function handleVerifySkill(skillName, currentLevel) {
    if (!readiness) return;
    setVerifyingSkill(skillName);
    setError('');
    setBanner('');
    try {
      const res = await api.verifyEmployeeSkill(readiness.associate_id, {
        skill_name: skillName,
        verified_level: currentLevel,
        approved: true,
        notes: verifyNotes.trim(),
      });
      setVerifyNotes('');
      setBanner(`Verified "${res.skill_name}" (${res.verified_level}%) for ${readiness.associate_name}.`);
      await Promise.all([
        loadEmployeeReadiness(readiness.associate_id),
        loadEmployees(readiness.associate_id),
      ]);
    } catch (err) {
      setError(err.message);
    } finally {
      setVerifyingSkill('');
    }
  }

  async function handleToggleDeploy(approved) {
    if (!readiness) return;
    setDeployBusy(true);
    setError('');
    try {
      const updated = await api.setDeployDecision(readiness.associate_id, approved);
      setReadiness(updated);
      await loadEmployees(readiness.associate_id);
    } catch (err) {
      setError(err.message);
    } finally {
      setDeployBusy(false);
    }
  }

  async function handleDownloadPdf() {
    if (!readiness) return;
    setDownloadingPdf(true);
    setError('');
    try {
      const safeName = readiness.associate_name.replace(/\s+/g, '_');
      await api.downloadReadinessPdf(readiness.associate_id, `${safeName}_Readiness_Report.pdf`);
    } catch (err) {
      setError(err.message);
    } finally {
      setDownloadingPdf(false);
    }
  }

  const verificationMap = {};
  for (const v of readiness?.verified_skills || []) {
    verificationMap[v.skill_name.toLowerCase()] = v;
  }

  const skillEntries = Object.entries(readiness?.current_skills || {});
  const isReady = readiness?.readiness_status === 'Ready for Client';

  return (
    <div className="space-y-6">
      {/* Top Manager Header */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center gap-3.5">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
            <Users className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-slate-900">
              {currentUser?.name}&apos;s Team Dashboard
            </h1>
            <p className="text-xs text-slate-500">
              Manage your assigned employees, verify updated skills, and review their latest readiness reports.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => loadEmployees(selectedAssociateId)}
            disabled={loadingList}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loadingList ? 'animate-spin' : ''}`} />
            Refresh Team
          </button>
          <button
            type="button"
            onClick={() => {
              const next = !showAddForm;
              setShowAddForm(next);
              if (next) loadAvailableAssociates();
            }}
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-500"
          >
            {showAddForm ? <X className="h-3.5 w-3.5" /> : <UserPlus className="h-3.5 w-3.5" />}
            {showAddForm ? 'Close Panel' : 'Add / Assign Employee'}
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-700">
          {error}
        </div>
      )}

      {banner && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-800">
          <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          {banner}
        </div>
      )}

      {/* Add New OR Assign Existing Employee Panel */}
      {showAddForm && (
        <div className="rounded-2xl border border-indigo-200 bg-indigo-50/40 p-6 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-bold text-slate-900">
                Add or Assign Employee to Your Team
              </h2>
              <p className="mt-0.5 text-xs text-slate-500">
                Create a new associate account or select an existing associate user to manage under{' '}
                {currentUser?.name}.
              </p>
            </div>
            <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1 text-xs font-semibold">
              <button
                type="button"
                onClick={() => setPanelMode('new')}
                className={`rounded-lg px-3 py-1.5 transition ${
                  panelMode === 'new' ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                Create New Employee
              </button>
              <button
                type="button"
                onClick={() => {
                  setPanelMode('existing');
                  loadAvailableAssociates();
                }}
                className={`rounded-lg px-3 py-1.5 transition ${
                  panelMode === 'existing'
                    ? 'bg-indigo-600 text-white'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                Select Existing User ({availableAssociates.length})
              </button>
            </div>
          </div>

          {panelMode === 'new' ? (
            <form onSubmit={handleAddEmployee} className="mt-4">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
                <input
                  value={empName}
                  onChange={(e) => setEmpName(e.target.value)}
                  placeholder="Employee Full Name *"
                  required
                  className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900"
                />
                <input
                  type="email"
                  value={empEmail}
                  onChange={(e) => setEmpEmail(e.target.value)}
                  placeholder="Email Address *"
                  required
                  className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900"
                />
                <input
                  type="password"
                  value={empPassword}
                  onChange={(e) => setEmpPassword(e.target.value)}
                  placeholder="Password (8+ chars, Aa1) *"
                  required
                  className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900"
                />
                <input
                  value={empRole}
                  onChange={(e) => setEmpRole(e.target.value)}
                  placeholder="Role (e.g. Backend Engineer)"
                  className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900"
                />
                <input
                  value={empSkillsText}
                  onChange={(e) => setEmpSkillsText(e.target.value)}
                  placeholder="Skills (e.g. Python:75, React:80)"
                  className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900"
                />
              </div>

              <div className="mt-4 flex justify-end">
                <button
                  type="submit"
                  disabled={addingEmp}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-5 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
                >
                  <UserPlus className="h-3.5 w-3.5" />
                  {addingEmp ? 'Adding Employee...' : 'Create & Assign Employee'}
                </button>
              </div>
            </form>
          ) : (
            <form onSubmit={handleAssignExisting} className="mt-4">
              {loadingAvailable ? (
                <div className="rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs text-slate-500">
                  Loading existing associate users...
                </div>
              ) : availableAssociates.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-300 bg-white px-4 py-3 text-xs text-slate-500">
                  No unassigned or other associate users found. Switch to <strong>Create New Employee</strong> to register one.
                </div>
              ) : (
                <div className="flex flex-wrap items-center gap-3">
                  <select
                    value={selectedExistingUserId}
                    onChange={(e) => setSelectedExistingUserId(e.target.value)}
                    required
                    className="min-w-[260px] flex-1 rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-xs font-medium text-slate-900"
                  >
                    {availableAssociates.map((u) => (
                      <option key={u.user_id} value={u.user_id}>
                        {u.name} ({u.email}) — {u.job_role}
                        {u.current_manager_name
                          ? ` [Current Manager: ${u.current_manager_name}]`
                          : ' [Unassigned]'}
                      </option>
                    ))}
                  </select>
                  <button
                    type="submit"
                    disabled={assigningEmp || !selectedExistingUserId}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
                  >
                    <UserPlus className="h-3.5 w-3.5" />
                    {assigningEmp ? 'Assigning...' : 'Assign to My Team'}
                  </button>
                </div>
              )}
            </form>
          )}
        </div>
      )}

      {/* Main Content: Team Selector + Selected Employee Dashboard */}
      {loadingList && employees.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-xs text-slate-500">
          Loading your assigned team...
        </div>
      ) : employees.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center">
          <Users className="mx-auto h-10 w-10 text-slate-300" />
          <h3 className="mt-3 text-sm font-bold text-slate-900">No employees assigned under you yet</h3>
          <p className="mt-1 text-xs text-slate-500">
            Click <strong>Add Employee</strong> above, or ask your associates to select{' '}
            <strong>{currentUser?.name}</strong> when signing up.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Team List */}
          <div className="space-y-3 lg:col-span-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Assigned Employees ({employees.length})
                </h2>
                {employees.length === 1 && (
                  <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[10px] font-bold text-indigo-700">
                    Auto-selected
                  </span>
                )}
              </div>

              <div className="space-y-2">
                {employees.map((emp) => {
                  const selected = emp.associate_id === selectedAssociateId;
                  return (
                    <button
                      key={emp.associate_id}
                      type="button"
                      onClick={() => {
                        setSelectedAssociateId(emp.associate_id);
                        loadEmployeeReadiness(emp.associate_id);
                      }}
                      className={`w-full rounded-xl border p-3.5 text-left transition ${
                        selected
                          ? 'border-indigo-500 bg-indigo-50/70 shadow-sm'
                          : 'border-slate-200 bg-white hover:border-indigo-300'
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="text-sm font-bold text-slate-900">{emp.name}</div>
                          <div className="text-[11px] text-slate-500">{emp.job_role}</div>
                        </div>
                        <span
                          className={`rounded-full px-2 py-0.5 text-[11px] font-bold ${
                            emp.readiness_status === 'Ready for Client'
                              ? 'bg-emerald-100 text-emerald-800'
                              : 'bg-amber-100 text-amber-800'
                          }`}
                        >
                          {emp.acps_score}%
                        </span>
                      </div>

                      <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
                        <span>
                          Skills: {emp.verified_count}/{emp.total_skills} verified
                        </span>
                        <span className="truncate max-w-[140px]">
                          {emp.account_name || 'No active JD'}
                        </span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>

          {/* Selected Employee Dashboard & Last Updated Report */}
          <div className="space-y-6 lg:col-span-8">
            {loadingDetail && !readiness ? (
              <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-xs text-slate-500">
                Loading employee dashboard...
              </div>
            ) : readiness ? (
              <>
                {/* Employee Overview & Latest Report Card */}
                <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div>
                      <div className="flex items-center gap-2">
                        <h2 className="text-xl font-bold text-slate-900">
                          {readiness.associate_name}
                        </h2>
                        <span
                          className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-bold ${
                            isReady
                              ? 'bg-emerald-100 text-emerald-800'
                              : 'bg-amber-100 text-amber-800'
                          }`}
                        >
                          {isReady ? (
                            <CheckCircle2 className="h-3.5 w-3.5" />
                          ) : (
                            <AlertTriangle className="h-3.5 w-3.5" />
                          )}
                          {readiness.readiness_status}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-slate-500">
                        {readiness.role} · Target JD: {readiness.account_name}
                      </p>
                      <div className="mt-2 flex flex-wrap items-center gap-3 text-[11px] text-slate-500">
                        <span className="inline-flex items-center gap-1">
                          <Clock className="h-3.5 w-3.5 text-slate-400" />
                          Last Updated: {formatDateTime(readiness.last_updated_at)}
                        </span>
                        {readiness.booked_slot_summary && (
                          <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 font-semibold text-emerald-700">
                            Slot: {readiness.booked_slot_summary}
                          </span>
                        )}
                      </div>
                    </div>

                    <div className="flex items-center gap-4">
                      <div
                        className={`flex h-20 w-20 flex-col items-center justify-center rounded-full border-4 ${
                          isReady
                            ? 'border-emerald-500 bg-emerald-50'
                            : 'border-amber-400 bg-amber-50'
                        }`}
                      >
                        <span className="text-lg font-extrabold text-slate-900">
                          {readiness.acps_score}%
                        </span>
                        <span className="text-[9px] font-bold uppercase text-slate-500">ACPS</span>
                      </div>
                    </div>
                  </div>

                  <p className="mt-4 rounded-xl bg-slate-50 px-3.5 py-2.5 text-xs text-slate-700">
                    {readiness.recommendation}
                  </p>

                  <div className="mt-4 flex flex-wrap gap-3 border-t border-slate-100 pt-4">
                    <button
                      type="button"
                      onClick={handleDownloadPdf}
                      disabled={downloadingPdf}
                      className="inline-flex items-center gap-2 rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-2 text-xs font-bold text-indigo-700 hover:bg-indigo-100 disabled:opacity-50"
                    >
                      <FileDown className="h-4 w-4" />
                      {downloadingPdf ? 'Preparing PDF...' : 'Download Latest Report (PDF)'}
                    </button>

                    {readiness.deployment_approved ? (
                      <button
                        type="button"
                        onClick={() => handleToggleDeploy(false)}
                        disabled={deployBusy}
                        className="inline-flex items-center gap-2 rounded-xl border border-emerald-300 bg-emerald-50 px-4 py-2 text-xs font-bold text-emerald-800 hover:bg-emerald-100"
                      >
                        <CheckCircle2 className="h-4 w-4" />
                        Client Deployment Approved (Revoke)
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={() => handleToggleDeploy(true)}
                        disabled={deployBusy || !isReady}
                        className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-bold ${
                          isReady
                            ? 'bg-emerald-600 text-white hover:bg-emerald-500'
                            : 'cursor-not-allowed bg-slate-100 text-slate-400'
                        }`}
                      >
                        <Rocket className="h-4 w-4" />
                        {isReady
                          ? 'Approve for Client Deployment'
                          : `Reach ${readiness.threshold}% ACPS to Approve`}
                      </button>
                    )}
                  </div>
                </div>

                {/* Employee Updated Skills Verification Card */}
                <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <h3 className="flex items-center gap-2 text-sm font-bold text-slate-900">
                        <ShieldCheck className="h-4 w-4 text-indigo-600" />
                        Verify Employee Updated Skills
                      </h3>
                      <p className="text-xs text-slate-500">
                        Review skills added or updated by {readiness.associate_name} and mark them Verified.
                      </p>
                    </div>
                    <input
                      value={verifyNotes}
                      onChange={(e) => setVerifyNotes(e.target.value)}
                      placeholder="Optional verification note..."
                      className="w-full sm:w-64 rounded-xl border border-slate-300 px-3 py-1.5 text-xs text-slate-800"
                    />
                  </div>

                  {skillEntries.length === 0 ? (
                    <p className="mt-4 rounded-xl border border-dashed border-slate-200 p-4 text-xs text-slate-500">
                      This employee has not added any skills to their profile yet.
                    </p>
                  ) : (
                    <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
                      {skillEntries.map(([skillName, level]) => {
                        const ver = verificationMap[skillName.toLowerCase()];
                        const isVerified = ver && ver.status === 'Verified';
                        return (
                          <div
                            key={skillName}
                            className={`flex items-center justify-between gap-3 rounded-xl border p-3.5 ${
                              isVerified
                                ? 'border-emerald-200 bg-emerald-50/50'
                                : 'border-slate-200 bg-slate-50/70'
                            }`}
                          >
                            <div className="min-w-0">
                              <div className="flex items-center gap-1.5 text-xs font-bold text-slate-900">
                                <span className="truncate">{skillName}</span>
                                <span className="text-indigo-700">{level}%</span>
                              </div>
                              {isVerified ? (
                                <div className="mt-1 flex items-center gap-1 text-[11px] font-semibold text-emerald-700">
                                  <BadgeCheck className="h-3.5 w-3.5" />
                                  Verified by {ver.manager_name}
                                </div>
                              ) : (
                                <div className="mt-1 text-[11px] text-amber-700">
                                  Pending Manager Verification
                                </div>
                              )}
                            </div>

                            <button
                              type="button"
                              onClick={() => handleVerifySkill(skillName, level)}
                              disabled={verifyingSkill === skillName}
                              className={`shrink-0 rounded-xl px-3 py-1.5 text-[11px] font-bold transition ${
                                isVerified
                                  ? 'border border-emerald-300 bg-white text-emerald-700 hover:bg-emerald-50'
                                  : 'bg-indigo-600 text-white hover:bg-indigo-500'
                              } disabled:opacity-50`}
                            >
                              {verifyingSkill === skillName
                                ? 'Saving...'
                                : isVerified
                                ? 'Re-Verify'
                                : 'Verify Skill'}
                            </button>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>

                {/* Last Updated Assessment Report & Skill Breakdown */}
                <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
                  <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                    <h3 className="mb-3 text-sm font-bold text-slate-900">
                      JD Skill Readiness Breakdown
                    </h3>
                    {readiness.skill_heatmap.length === 0 ? (
                      <p className="text-xs text-slate-500">
                        Employee has not matched a Target JD yet.
                      </p>
                    ) : (
                      <div className="space-y-2.5">
                        {readiness.skill_heatmap.map((item) => (
                          <div key={item.skill} className="rounded-xl bg-slate-50 p-3 text-xs">
                            <div className="flex justify-between font-bold text-slate-800">
                              <span>{item.skill}</span>
                              <span>
                                {item.bkt_mastery}% · {item.status}
                              </span>
                            </div>
                            <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-200">
                              <div
                                className={`h-full rounded-full ${
                                  item.status === 'Ready'
                                    ? 'bg-emerald-500'
                                    : item.status === 'Borderline'
                                    ? 'bg-amber-400'
                                    : 'bg-rose-500'
                                }`}
                                style={{ width: `${item.bkt_mastery}%` }}
                              />
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                    <h3 className="mb-3 text-sm font-bold text-slate-900">
                      Last Updated Assessment Reports
                    </h3>
                    {readiness.recent_evaluations.length === 0 ? (
                      <p className="text-xs text-slate-500">
                        No assessments submitted by this employee yet.
                      </p>
                    ) : (
                      <div className="space-y-2">
                        {readiness.recent_evaluations.map((ev) => (
                          <div
                            key={ev.evaluation_id}
                            className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-3 py-2.5 text-xs"
                          >
                            <div>
                              <div className="font-bold text-slate-900">{ev.skill_topic}</div>
                              <div className="text-[11px] text-slate-500">
                                {ev.language === 'non_coding'
                                  ? 'Scenario (No Code)'
                                  : `Code: ${ev.code_passed ? 'Passed' : 'Needs work'}`}
                                {ev.proctored
                                  ? ` · Integrity ${Math.round(ev.integrity_score)}%`
                                  : ''}
                              </div>
                            </div>
                            <div className="flex items-center gap-2">
                              <span className="font-bold text-slate-800">{ev.consensus_score}%</span>
                              <span
                                className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                                  ev.decision === 'PASS'
                                    ? 'bg-emerald-100 text-emerald-800'
                                    : 'bg-rose-100 text-rose-800'
                                }`}
                              >
                                {ev.decision}
                              </span>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              </>
            ) : null}
          </div>
        </div>
      )}
    </div>
  );
}

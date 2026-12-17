import React, { useState } from 'react';
import {
  Briefcase,
  User,
  Upload,
  Plus,
  X,
  ArrowRight,
  CheckCircle2,
  AlertCircle,
  FileText,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { api } from '../api';

export default function AccountGapTab({
  currentUser,
  accounts,
  associates,
  selectedAccount,
  selectedAssociate,
  onSelectAccount,
  onSelectAssociate,
  onAccountCreated,
  onAccountDeleted,
  onAssociateUpdated,
  onLaunchElai,
  onGoToSchedule,
  onGoToProfile,
}) {
  const [error, setError] = useState('');
  const [busyJd, setBusyJd] = useState(false);
  const [busyResume, setBusyResume] = useState(false);

  // Show JD creation form immediately when no JD has been added yet
  const [showJdForm, setShowJdForm] = useState(false);
  const [jdInputMode, setJdInputMode] = useState('upload');
  const [jdAccountName, setJdAccountName] = useState('');
  const [jdFile, setJdFile] = useState(null);
  const [jdSkills, setJdSkills] = useState([]);
  const [jdSkillInput, setJdSkillInput] = useState('');
  const [jdNotes, setJdNotes] = useState('');

  // Show Resume/Skill form immediately when user has no skills yet
  const [showResumeForm, setShowResumeForm] = useState(false);
  const [resInputMode, setResInputMode] = useState('upload');
  const [resFile, setResFile] = useState(null);
  const [candSkills, setCandSkills] = useState([]);
  const [candSkillInput, setCandSkillInput] = useState('');
  const [candSkillLevel, setCandSkillLevel] = useState(75);
  const [candSummary, setCandSummary] = useState('');

  const isManager = ['manager', 'delivery_manager', 'admin'].includes(currentUser?.role);
  const hasAccounts = accounts.length > 0;
  const userHasSkills =
    selectedAssociate && Object.keys(selectedAssociate.current_skills || {}).length > 0;

  const isJdEditing = !hasAccounts || showJdForm;
  const isResumeEditing = !userHasSkills || showResumeForm;

  function addJdSkill(raw) {
    const sk = raw.trim();
    if (!sk || jdSkills.some((s) => s.toLowerCase() === sk.toLowerCase())) return;
    setJdSkills((prev) => [...prev, sk]);
    setJdSkillInput('');
  }

  function addCandidateSkill(raw) {
    const sk = raw.trim();
    if (!sk) return;
    setCandSkills((prev) => {
      const filtered = prev.filter((item) => item.skill.toLowerCase() !== sk.toLowerCase());
      return [...filtered, { skill: sk, level: candSkillLevel }];
    });
    setCandSkillInput('');
  }

  async function handleSaveJd(e) {
    e.preventDefault();
    setError('');
    setBusyJd(true);
    try {
      let created;
      if (jdInputMode === 'upload') {
        if (!jdFile && !jdNotes.trim() && jdSkills.length === 0) {
          throw new Error('Please upload a JD file (.pdf, .docx, .txt) or add skills.');
        }
        const fd = new FormData();
        fd.append(
          'account_name',
          jdAccountName.trim() || jdFile?.name?.replace(/\.[^.]+$/, '') || 'Uploaded Job Role'
        );
        fd.append('industry', 'Enterprise Technology');
        fd.append('typed_skills', jdSkills.join(','));
        fd.append('jd_text', jdNotes);
        if (jdFile) fd.append('file', jdFile);
        created = await api.ingestAccountFile(fd);
      } else {
        if (!jdSkills.length && !jdNotes.trim()) {
          throw new Error('Please enter at least one required skill or paste JD requirements.');
        }
        created = await api.ingestAccount({
          account_name: jdAccountName.trim() || 'Target Role',
          industry: 'Enterprise Technology',
          tech_stack: jdSkills,
          jd_requirements: jdNotes
            .split('\n')
            .map((l) => l.trim())
            .filter(Boolean),
        });
      }
      onAccountCreated(created);
      setShowJdForm(false);
      setJdFile(null);
      setJdAccountName('');
      setJdSkills([]);
      setJdNotes('');
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyJd(false);
    }
  }

  async function handleSaveResume(e) {
    e.preventDefault();
    setError('');
    setBusyResume(true);
    try {
      const skillMap = { ...(selectedAssociate?.current_skills || {}) };
      candSkills.forEach((item) => {
        skillMap[item.skill] = item.level;
      });

      if (resInputMode === 'upload' && !resFile && Object.keys(skillMap).length === 0 && !candSummary.trim()) {
        throw new Error('Please upload a resume (.pdf, .docx, .txt) or add at least one skill.');
      }
      if (resInputMode === 'type' && Object.keys(skillMap).length === 0 && !candSummary.trim()) {
        throw new Error('Please add at least one skill.');
      }

      const fd = new FormData();
      fd.append('account_id', selectedAccount?.account_id || '');
      fd.append('associate_id', selectedAssociate?.associate_id || '');
      fd.append('name', selectedAssociate?.name || currentUser?.name || 'Candidate');
      fd.append('role', selectedAssociate?.role || 'Software Engineer');
      fd.append('typed_skills_json', JSON.stringify(skillMap));
      fd.append('resume_text', candSummary);
      if (resInputMode === 'upload' && resFile) {
        fd.append('file', resFile);
      }
      const prof = await api.profileAssociateFile(fd);
      onAssociateUpdated(prof);
      setShowResumeForm(false);
      setResFile(null);
      setCandSkills([]);
      setCandSummary('');
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyResume(false);
    }
  }

  const gaps = selectedAssociate?.gaps || [];
  const topGap = gaps.find((g) => g.gap_score > 0) || gaps[0];

  return (
    <div className="space-y-6">
      {/* Simple Intro Banner */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-indigo-100 bg-white px-6 py-4 shadow-sm">
        <div>
          <h2 className="text-base font-bold text-slate-900">
            Step 1: Add Job Description &amp; Your Skills
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Nothing is pre-loaded. Upload a PDF/DOCX or type your skills below to see your skill match.
          </p>
        </div>
        {hasAccounts && userHasSkills && topGap && (
          <button
            onClick={() => (onGoToSchedule ? onGoToSchedule(topGap.skill) : onLaunchElai(topGap.skill))}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-xs font-semibold text-white shadow-sm hover:bg-indigo-500"
          >
            <Sparkles className="h-4 w-4" />
            Plan Day-Wise Roadmap: {topGap.skill}
            <ArrowRight className="h-4 w-4" />
          </button>
        )}
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-700">
          {error}
        </div>
      )}

      {/* Clean 2-Card Layout */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* LEFT CARD: JOB DESCRIPTION */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
                <Briefcase className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-sm font-bold text-slate-900">1. Target Job Description</h3>
                <p className="text-xs text-slate-500">Upload a JD file or type required skills</p>
              </div>
            </div>
            {hasAccounts && (
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={async () => {
                    if (!selectedAccount) return;
                    await api.deleteAccount(selectedAccount.account_id);
                    if (onAccountDeleted) onAccountDeleted(selectedAccount.account_id);
                  }}
                  className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-500 hover:border-rose-300 hover:text-rose-600"
                  title="Delete this JD"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => setShowJdForm((v) => !v)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:border-indigo-400"
                >
                  {showJdForm ? <X className="h-3.5 w-3.5" /> : <Plus className="h-3.5 w-3.5" />}
                  {showJdForm ? 'Cancel' : 'New JD'}
                </button>
              </div>
            )}
          </div>

          {!isJdEditing ? (
            <div className="mt-5 space-y-4">
              <select
                value={selectedAccount?.account_id || ''}
                onChange={(e) => onSelectAccount(e.target.value)}
                className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-semibold text-slate-900"
              >
                {accounts.map((acc) => (
                  <option key={acc.account_id} value={acc.account_id}>
                    {acc.account_name}
                  </option>
                ))}
              </select>

              {selectedAccount && (
                <div className="space-y-3">
                  <div className="flex flex-wrap gap-2">
                    {selectedAccount.skill_rubric.map((item) => (
                      <span
                        key={item.skill}
                        className="rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-800"
                      >
                        {item.skill}
                      </span>
                    ))}
                  </div>
                  {selectedAccount.verification_notes?.length > 0 && (
                    <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 px-3 py-2 text-[11px] font-medium text-emerald-800">
                      ✓ Account Digital Twin Verified: {selectedAccount.verification_notes.join(' · ')}
                    </div>
                  )}
                </div>
              )}
            </div>
          ) : (
            <form onSubmit={handleSaveJd} className="mt-5 space-y-4 border-t border-slate-100 pt-4">
              <div className="grid grid-cols-2 rounded-xl bg-slate-100 p-1 text-xs font-semibold">
                <button
                  type="button"
                  onClick={() => setJdInputMode('upload')}
                  className={`rounded-lg py-1.5 ${
                    jdInputMode === 'upload' ? 'bg-white text-indigo-700 shadow-sm' : 'text-slate-600'
                  }`}
                >
                  Upload PDF / DOCX
                </button>
                <button
                  type="button"
                  onClick={() => setJdInputMode('type')}
                  className={`rounded-lg py-1.5 ${
                    jdInputMode === 'type' ? 'bg-white text-indigo-700 shadow-sm' : 'text-slate-600'
                  }`}
                >
                  Type Skills
                </button>
              </div>

              <input
                value={jdAccountName}
                onChange={(e) => setJdAccountName(e.target.value)}
                placeholder="Role Name (e.g. Backend Engineer)"
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs text-slate-900"
              />

              {jdInputMode === 'upload' && (
                <label className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-indigo-200 bg-indigo-50/40 p-4 text-center hover:border-indigo-400">
                  <Upload className="h-5 w-5 text-indigo-600" />
                  <span className="mt-1.5 text-xs font-semibold text-slate-800">
                    {jdFile ? jdFile.name : 'Choose JD file (.pdf, .docx, .txt)'}
                  </span>
                  <input
                    type="file"
                    accept=".pdf,.docx,.txt,.md"
                    className="hidden"
                    onChange={(e) => setJdFile(e.target.files?.[0] || null)}
                  />
                </label>
              )}

              <div>
                <div className="flex gap-2">
                  <input
                    value={jdSkillInput}
                    onChange={(e) => setJdSkillInput(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') {
                        e.preventDefault();
                        addJdSkill(jdSkillInput);
                      }
                    }}
                    placeholder="Type a required skill (press Enter)..."
                    className="flex-1 rounded-xl border border-slate-300 px-3 py-2 text-xs text-slate-900"
                  />
                  <button
                    type="button"
                    onClick={() => addJdSkill(jdSkillInput)}
                    className="rounded-xl bg-slate-900 px-3 py-2 text-xs font-semibold text-white"
                  >
                    Add
                  </button>
                </div>
                {jdSkills.length > 0 && (
                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {jdSkills.map((sk) => (
                      <span
                        key={sk}
                        className="inline-flex items-center gap-1 rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-semibold text-indigo-800"
                      >
                        {sk}
                        <button type="button" onClick={() => setJdSkills((p) => p.filter((x) => x !== sk))}>
                          <X className="h-3 w-3" />
                        </button>
                      </span>
                    ))}
                  </div>
                )}
              </div>

              <textarea
                rows={2}
                value={jdNotes}
                onChange={(e) => setJdNotes(e.target.value)}
                placeholder="Optional: paste JD text here..."
                className="w-full rounded-xl border border-slate-300 p-2.5 text-xs text-slate-900"
              />

              <button
                type="submit"
                disabled={busyJd}
                className="w-full rounded-xl bg-indigo-600 py-2.5 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
              >
                {busyJd ? 'Saving JD...' : 'Save Job Description'}
              </button>
            </form>
          )}
        </div>

        {/* RIGHT CARD: YOUR SKILLS & RESUME */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600">
                <User className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-sm font-bold text-slate-900">
                  2. {selectedAssociate?.name || currentUser?.name} — Your Skills
                </h3>
                <p className="text-xs text-slate-500">Upload your resume or type your skills</p>
              </div>
            </div>
            {userHasSkills && (
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={onGoToProfile}
                  className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:border-indigo-400"
                >
                  Edit Profile
                </button>
                <button
                  type="button"
                  onClick={() => setShowResumeForm((v) => !v)}
                  className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:border-emerald-400"
                >
                  {showResumeForm ? <X className="h-3.5 w-3.5" /> : <Upload className="h-3.5 w-3.5" />}
                  {showResumeForm ? 'Cancel' : 'Upload Resume'}
                </button>
              </div>
            )}
          </div>

          {!isResumeEditing ? (
            <div className="mt-5 space-y-4">
              {isManager && associates.length > 1 && (
                <select
                  value={selectedAssociate?.associate_id || ''}
                  onChange={(e) => onSelectAssociate(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-900"
                >
                  {associates.map((a) => (
                    <option key={a.associate_id} value={a.associate_id}>
                      {a.name} ({a.role})
                    </option>
                  ))}
                </select>
              )}

              <div className="flex flex-wrap gap-2">
                {Object.entries(selectedAssociate.current_skills || {}).map(([sk, lvl]) => (
                  <span
                    key={sk}
                    className="rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-800"
                  >
                    {sk} ({lvl}%)
                  </span>
                ))}
              </div>

              {selectedAssociate.verification_notes?.length > 0 && (
                <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 px-3 py-2 text-[11px] font-medium text-emerald-800">
                  ✓ Resume Verified: {selectedAssociate.verification_notes.join(' · ')}
                </div>
              )}

              {hasAccounts && (
                <div className="grid grid-cols-2 gap-3">
                  <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                    <div className="text-xs text-slate-500">Current Match</div>
                    <div className="mt-1 text-2xl font-extrabold text-slate-900">
                      {selectedAssociate.overall_match_score}%
                    </div>
                  </div>
                  <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                    <div className="text-xs text-slate-500">Top Focus Skill</div>
                    <div className="mt-1 truncate text-sm font-bold text-amber-700">
                      {topGap ? topGap.skill : 'Matched'}
                    </div>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <form onSubmit={handleSaveResume} className="mt-5 space-y-4 border-t border-slate-100 pt-4">
              <div className="grid grid-cols-2 rounded-xl bg-slate-100 p-1 text-xs font-semibold">
                <button
                  type="button"
                  onClick={() => setResInputMode('upload')}
                  className={`rounded-lg py-1.5 ${
                    resInputMode === 'upload' ? 'bg-white text-emerald-700 shadow-sm' : 'text-slate-600'
                  }`}
                >
                  Upload PDF / DOCX
                </button>
                <button
                  type="button"
                  onClick={() => setResInputMode('type')}
                  className={`rounded-lg py-1.5 ${
                    resInputMode === 'type' ? 'bg-white text-emerald-700 shadow-sm' : 'text-slate-600'
                  }`}
                >
                  Type Skills
                </button>
              </div>

              {resInputMode === 'upload' && (
                <label className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-emerald-200 bg-emerald-50/40 p-4 text-center hover:border-emerald-400">
                  <FileText className="h-5 w-5 text-emerald-600" />
                  <span className="mt-1.5 text-xs font-semibold text-slate-800">
                    {resFile ? resFile.name : 'Choose Resume (.pdf, .docx, .txt)'}
                  </span>
                  <input
                    type="file"
                    accept=".pdf,.docx,.txt,.md"
                    className="hidden"
                    onChange={(e) => setResFile(e.target.files?.[0] || null)}
                  />
                </label>
              )}

              <div className="flex gap-2">
                <input
                  value={candSkillInput}
                  onChange={(e) => setCandSkillInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') {
                      e.preventDefault();
                      addCandidateSkill(candSkillInput);
                    }
                  }}
                  placeholder="Type your skill (press Enter)..."
                  className="flex-1 rounded-xl border border-slate-300 px-3 py-2 text-xs text-slate-900"
                />
                <select
                  value={candSkillLevel}
                  onChange={(e) => setCandSkillLevel(Number(e.target.value))}
                  className="rounded-xl border border-slate-300 bg-white px-2.5 py-2 text-xs"
                >
                  <option value={45}>Beginner (45%)</option>
                  <option value={75}>Intermediate (75%)</option>
                  <option value={90}>Strong (90%)</option>
                </select>
                <button
                  type="button"
                  onClick={() => addCandidateSkill(candSkillInput)}
                  className="rounded-xl bg-slate-900 px-3 py-2 text-xs font-semibold text-white"
                >
                  Add
                </button>
              </div>

              {candSkills.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {candSkills.map((item) => (
                    <span
                      key={item.skill}
                      className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-semibold text-emerald-800"
                    >
                      {item.skill} ({item.level}%)
                      <button
                        type="button"
                        onClick={() => setCandSkills((p) => p.filter((x) => x.skill !== item.skill))}
                      >
                        <X className="h-3 w-3" />
                      </button>
                    </span>
                  ))}
                </div>
              )}

              <textarea
                rows={2}
                value={candSummary}
                onChange={(e) => setCandSummary(e.target.value)}
                placeholder="Optional: paste resume summary..."
                className="w-full rounded-xl border border-slate-300 p-2.5 text-xs text-slate-900"
              />

              <button
                type="submit"
                disabled={busyResume}
                className="w-full rounded-xl bg-emerald-600 py-2.5 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
              >
                {busyResume ? 'Saving Skills...' : 'Save My Skills'}
              </button>
            </form>
          )}
        </div>
      </div>

      {/* Skill Match Breakdown — ONLY rendered once user provides BOTH a JD and skills */}
      {!hasAccounts || !userHasSkills ? (
        <div className="rounded-2xl border-2 border-dashed border-slate-200 bg-white p-10 text-center">
          <p className="text-sm font-bold text-slate-800">
            Waiting for your Job Description and Skills
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Once you save a Job Description on the left and your Skills/Resume on the right, your personalized gap analysis will appear here.
          </p>
        </div>
      ) : (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900">Skill Match Breakdown</h3>
          <p className="mb-4 text-xs text-slate-500">Pick any skill below to open your Day-Wise Study Plan in Step 2.</p>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {gaps.map((gap) => {
              const needsPractice = gap.gap_score >= 15;
              return (
                <div
                  key={gap.skill}
                  className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-slate-50/70 p-4"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        {needsPractice ? (
                          <AlertCircle className="h-4 w-4 shrink-0 text-amber-500" />
                        ) : (
                          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-500" />
                        )}
                        <span className="text-sm font-bold text-slate-900">{gap.skill}</span>
                      </div>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                          needsPractice ? 'bg-amber-100 text-amber-800' : 'bg-emerald-100 text-emerald-800'
                        }`}
                      >
                        {needsPractice ? 'Needs Practice' : 'Ready'}
                      </span>
                    </div>

                    <div className="mt-3 flex justify-between text-xs text-slate-600">
                      <span>Your level: <strong>{gap.current_level}%</strong></span>
                      <span>Target: <strong>{gap.required_level}%</strong></span>
                    </div>
                    <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-slate-200">
                      <div
                        className={`h-full rounded-full ${needsPractice ? 'bg-amber-500' : 'bg-emerald-500'}`}
                        style={{ width: `${gap.current_level}%` }}
                      />
                    </div>
                  </div>

                  <button
                    onClick={() => (onGoToSchedule ? onGoToSchedule(gap.skill) : onLaunchElai(gap.skill))}
                    className="mt-4 flex w-full items-center justify-center gap-1.5 rounded-xl border border-indigo-200 bg-white py-2 text-xs font-semibold text-indigo-700 hover:bg-indigo-600 hover:text-white transition"
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    Go to Day-Wise Plan
                  </button>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

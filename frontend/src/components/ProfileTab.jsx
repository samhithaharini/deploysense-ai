import React, { useEffect, useState } from 'react';
import { UserCheck, Plus, Trash2, Save, CheckCircle2, Award, BadgeCheck, ShieldCheck } from 'lucide-react';
import { api } from '../api';

const SUGGESTED_SKILLS = [
  'Python',
  'React',
  'Spring Boot',
  'Spring Security JWT',
  'Async Concurrency',
  'Kafka Event Streaming',
  'AWS Cloud & Containers',
  'Docker',
  'SQL & Databases',
];

export default function ProfileTab({ onProfileSaved }) {
  const [profile, setProfile] = useState(null);
  const [name, setName] = useState('');
  const [jobRole, setJobRole] = useState('');
  const [experienceYears, setExperienceYears] = useState(2);
  const [resumeSummary, setResumeSummary] = useState('');
  const [skills, setSkills] = useState({});
  const [newSkillName, setNewSkillName] = useState('');
  const [newSkillLevel, setNewSkillLevel] = useState(75);
  const [saving, setSaving] = useState(false);
  const [savedBanner, setSavedBanner] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    async function load() {
      try {
        const data = await api.getMyProfile();
        setProfile(data);
        setName(data.name);
        setJobRole(data.job_role);
        setExperienceYears(data.experience_years);
        setResumeSummary(data.resume_summary || '');
        setSkills(data.skills || {});
      } catch (err) {
        setError(err.message);
      }
    }
    load();
  }, []);

  function handleAddSkill(skillLabel) {
    const cleaned = skillLabel.trim();
    if (!cleaned) return;
    setSkills((prev) => ({ ...prev, [cleaned]: newSkillLevel }));
    setNewSkillName('');
    setSavedBanner(false);
  }

  function handleRemoveSkill(skillLabel) {
    setSkills((prev) => {
      const next = { ...prev };
      delete next[skillLabel];
      return next;
    });
    setSavedBanner(false);
  }

  async function handleSave(e) {
    e.preventDefault();
    setSaving(true);
    setError('');
    setSavedBanner(false);
    try {
      const updated = await api.updateMyProfile({
        name,
        role: jobRole,
        experience_years: Number(experienceYears) || 0,
        skills,
        resume_summary: resumeSummary,
        account_id: profile?.account_id,
      });
      setProfile(updated);
      setSavedBanner(true);
      if (onProfileSaved) onProfileSaved(updated);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  if (!profile && !error) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
        Loading your profile...
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-700">
          {error}
        </div>
      )}

      {savedBanner && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-800">
          <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          Profile &amp; skills saved! Your match score and readiness report are updated.
        </div>
      )}

      {/* Profile Overview Card */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center gap-4">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
            <UserCheck className="h-7 w-7" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-slate-900">{name || profile?.name}</h2>
            <p className="text-xs text-slate-500">
              {jobRole} · {profile?.email}
            </p>
            {profile?.user_role === 'associate' && (
              <div className="mt-1 inline-flex items-center gap-1.5 rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-700">
                <ShieldCheck className="h-3.5 w-3.5" />
                Assigned Manager: {profile?.manager_name || 'Unassigned'}
              </div>
            )}
          </div>
        </div>

        <div className="flex items-center gap-4">
          <div className="rounded-2xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-center">
            <div className="text-[11px] font-medium text-slate-500">JD Match</div>
            <div className="text-lg font-extrabold text-slate-900">{profile?.overall_match_score ?? 0}%</div>
          </div>
          <div className="rounded-2xl border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-center">
            <div className="flex items-center justify-center gap-1 text-[11px] font-medium text-indigo-700">
              <Award className="h-3.5 w-3.5" />
              Readiness Score
            </div>
            <div className="text-lg font-extrabold text-indigo-900">{profile?.acps_score ?? 0}%</div>
          </div>
        </div>
      </div>

      {/* Assigned Manager Details Card (Associate Profile) */}
      {profile?.user_role === 'associate' && (
        <div className="rounded-2xl border border-indigo-200 bg-gradient-to-r from-indigo-50/70 to-white p-5 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3.5">
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-600 text-white">
                <ShieldCheck className="h-5 w-5" />
              </div>
              <div>
                <div className="text-[11px] font-bold uppercase tracking-wider text-indigo-700">
                  Reporting Manager Details
                </div>
                <div className="text-sm font-bold text-slate-900">
                  {profile?.manager_name || 'No Manager Assigned'}
                </div>
                {profile?.manager_email && (
                  <div className="text-xs text-slate-600">
                    {profile.manager_email}
                    {profile.manager_username ? ` · @${profile.manager_username}` : ''}
                  </div>
                )}
              </div>
            </div>

            <div className="flex items-center gap-2 text-xs">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 font-semibold text-emerald-800">
                <BadgeCheck className="h-4 w-4 text-emerald-600" />
                {(profile?.verified_skills || []).filter((v) => v.status === 'Verified').length}{' '}
                Manager-Verified Skill(s)
              </span>
            </div>
          </div>
        </div>
      )}

      {/* Editable Profile & Dynamic Skills */}
      <form onSubmit={handleSave} className="space-y-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div>
          <h3 className="text-sm font-bold text-slate-900">Personal Details</h3>
          <p className="text-xs text-slate-500">Update your role or add newly learned skills anytime.</p>

          <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700">Full Name</label>
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">Role / Title</label>
              <input
                value={jobRole}
                onChange={(e) => setJobRole(e.target.value)}
                required
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">Experience (Years)</label>
              <input
                type="number"
                step="0.5"
                min="0"
                max="50"
                value={experienceYears}
                onChange={(e) => setExperienceYears(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
          </div>

          <div className="mt-4">
            <label className="block text-xs font-semibold text-slate-700">Bio / Experience Summary</label>
            <textarea
              rows={2}
              value={resumeSummary}
              onChange={(e) => setResumeSummary(e.target.value)}
              className="mt-1 w-full rounded-xl border border-slate-300 p-3 text-xs text-slate-900"
            />
          </div>
        </div>

        <div className="border-t border-slate-100 pt-5">
          <h3 className="text-sm font-bold text-slate-900">My Skills ({Object.keys(skills).length})</h3>
          <p className="text-xs text-slate-500">Add new skills you learn over time or adjust your confidence level.</p>

          {/* Add New Skill Row */}
          <div className="mt-3 flex flex-wrap gap-2">
            <input
              value={newSkillName}
              onChange={(e) => setNewSkillName(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();
                  handleAddSkill(newSkillName);
                }
              }}
              placeholder="Type a new skill (e.g. Kubernetes, GraphQL)..."
              className="min-w-[200px] flex-1 rounded-xl border border-slate-300 px-3.5 py-2 text-xs text-slate-900"
            />
            <select
              value={newSkillLevel}
              onChange={(e) => setNewSkillLevel(Number(e.target.value))}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-800"
            >
              <option value={45}>Beginner (45%)</option>
              <option value={75}>Intermediate (75%)</option>
              <option value={90}>Strong (90%)</option>
            </select>
            <button
              type="button"
              onClick={() => handleAddSkill(newSkillName)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Skill
            </button>
          </div>

          <div className="mt-2.5 flex flex-wrap gap-1.5">
            {SUGGESTED_SKILLS.filter((s) => !(s in skills)).map((s) => (
              <button
                type="button"
                key={s}
                onClick={() => handleAddSkill(s)}
                className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] text-slate-600 hover:border-indigo-300 hover:text-indigo-700"
              >
                + {s}
              </button>
            ))}
          </div>

          {/* Skills Grid */}
          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
            {Object.entries(skills).map(([sk, level]) => {
              const verified = (profile?.verified_skills || []).find(
                (v) => v.skill_name.toLowerCase() === sk.toLowerCase() && v.status === 'Verified'
              );
              return (
              <div
                key={sk}
                className={`flex items-center justify-between gap-3 rounded-xl border px-3.5 py-2.5 ${
                  verified ? 'border-emerald-200 bg-emerald-50/50' : 'border-slate-200 bg-slate-50/70'
                }`}
              >
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2 text-xs font-bold text-slate-900">
                    <div className="flex items-center gap-1.5 truncate">
                      <span className="truncate">{sk}</span>
                      {verified && (
                        <span
                          className="inline-flex shrink-0 items-center gap-0.5 rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-bold text-emerald-800"
                          title={`Verified by ${verified.manager_name}`}
                        >
                          <BadgeCheck className="h-3 w-3" />
                          Verified
                        </span>
                      )}
                    </div>
                    <span className="text-indigo-700">{level}%</span>
                  </div>
                  <input
                    type="range"
                    min="10"
                    max="100"
                    step="5"
                    value={level}
                    onChange={(e) =>
                      setSkills((prev) => ({ ...prev, [sk]: Number(e.target.value) }))
                    }
                    className="mt-1.5 w-full accent-indigo-600"
                  />
                </div>
                <button
                  type="button"
                  onClick={() => handleRemoveSkill(sk)}
                  className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                  title="Remove skill"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
              );
            })}
          </div>
        </div>

        <div className="flex justify-end border-t border-slate-100 pt-4">
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-semibold text-white shadow-sm hover:bg-indigo-500 disabled:opacity-50"
          >
            <Save className="h-4 w-4" />
            {saving ? 'Saving Profile...' : 'Save Profile Changes'}
          </button>
        </div>
      </form>
    </div>
  );
}

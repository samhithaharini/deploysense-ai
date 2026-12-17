import React, { useState } from 'react';
import {
  CheckCircle2,
  AlertTriangle,
  Rocket,
  RefreshCw,
  FileDown,
  Lock,
  TrendingUp,
  BadgeCheck,
} from 'lucide-react';
import { api } from '../api';

export default function DashboardTab({
  currentUser,
  readiness,
  loading,
  onRefresh,
  onReadinessUpdated,
  onGoToElai,
}) {
  const [deployBusy, setDeployBusy] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);
  const [error, setError] = useState('');

  if (!readiness) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-12 text-center text-sm text-slate-500">
        Loading Readiness Report...
      </div>
    );
  }

  const isReady = readiness.readiness_status === 'Ready for Client';
  const isManager = ['manager', 'delivery_manager', 'admin'].includes(currentUser?.role);
  const acps = readiness.acps_score;
  const verifiedMap = {};
  for (const v of readiness.verified_skills || []) {
    if (v.status === 'Verified') {
      verifiedMap[v.skill_name.toLowerCase()] = v;
    }
  }

  async function handleToggleDeploy(approved) {
    setDeployBusy(true);
    setError('');
    try {
      const updated = await api.setDeployDecision(readiness.associate_id, approved);
      onReadinessUpdated(updated);
    } catch (err) {
      setError(err.message);
    } finally {
      setDeployBusy(false);
    }
  }

  async function handleDownloadPdf() {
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

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-700">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Readiness Summary Card */}
        <div className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-6 shadow-sm lg:col-span-5">
          <div className="flex items-start justify-between gap-2">
            <div>
              <span className="inline-flex items-center rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-bold text-indigo-700">
                Step 4 · Readiness Summary
              </span>
              <h2 className="mt-1.5 text-xl font-bold text-slate-900">{readiness.associate_name}</h2>
              <p className="text-xs text-slate-500">
                {readiness.role} · {readiness.account_name}
                {readiness.manager_name ? ` · Manager: ${readiness.manager_name}` : ''}
              </p>
              {(readiness.schedule_total_days > 0 || readiness.booked_slot_summary) && (
                <div className="mt-2 flex flex-wrap gap-2 text-[11px] font-semibold">
                  {readiness.schedule_total_days > 0 && (
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-slate-700">
                      Plan: {readiness.schedule_completed_days}/{readiness.schedule_total_days} days
                    </span>
                  )}
                  {readiness.booked_slot_summary && (
                    <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-emerald-800">
                      Slot: {readiness.booked_slot_summary}
                    </span>
                  )}
                </div>
              )}
            </div>
            <button
              onClick={onRefresh}
              disabled={loading}
              className="rounded-xl border border-slate-200 bg-slate-50 p-2 text-slate-600 hover:bg-slate-100"
              title="Refresh"
            >
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            </button>
          </div>

          <div className="my-6 flex items-center gap-5">
            <div
              className={`flex h-28 w-28 shrink-0 flex-col items-center justify-center rounded-full border-8 ${
                isReady ? 'border-emerald-500 bg-emerald-50' : 'border-amber-400 bg-amber-50'
              }`}
            >
              <span className="text-2xl font-extrabold text-slate-900">{acps}%</span>
              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
                Readiness
              </span>
            </div>

            <div className="space-y-2">
              <span
                className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold ${
                  isReady ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'
                }`}
              >
                {isReady ? <CheckCircle2 className="h-4 w-4" /> : <AlertTriangle className="h-4 w-4" />}
                {readiness.readiness_status}
              </span>
              <p className="text-xs leading-relaxed text-slate-600">{readiness.recommendation}</p>
            </div>
          </div>

          {/* Actions: Download PDF + RBAC Manager Approval */}
          <div className="space-y-3 border-t border-slate-100 pt-4">
            <button
              onClick={handleDownloadPdf}
              disabled={downloadingPdf}
              className="flex w-full items-center justify-center gap-2 rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-xs font-bold text-indigo-700 hover:bg-indigo-100 disabled:opacity-50"
            >
              <FileDown className="h-4 w-4" />
              {downloadingPdf ? 'Generating PDF Report...' : 'Download PDF Readiness Report'}
            </button>

            {!isManager ? (
              <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs text-slate-600">
                <Lock className="h-4 w-4 shrink-0 text-slate-400" />
                <span>
                  {readiness.deployment_approved
                    ? `Approved for client deployment by ${readiness.manager_name || 'Manager'}.`
                    : `${readiness.manager_name || 'Assigned Manager'} approval required for final client sign-off.`}
                </span>
              </div>
            ) : readiness.deployment_approved ? (
              <button
                onClick={() => handleToggleDeploy(false)}
                disabled={deployBusy}
                className="flex w-full items-center justify-center gap-2 rounded-xl border border-emerald-300 bg-emerald-50 px-4 py-2.5 text-xs font-bold text-emerald-800 hover:bg-emerald-100"
              >
                <CheckCircle2 className="h-4 w-4" />
                Client Deployment Approved (Revoke)
              </button>
            ) : (
              <button
                onClick={() => handleToggleDeploy(true)}
                disabled={deployBusy || !isReady}
                className={`flex w-full items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-xs font-bold shadow-sm transition ${
                  isReady
                    ? 'bg-emerald-600 text-white hover:bg-emerald-500'
                    : 'cursor-not-allowed bg-slate-100 text-slate-400'
                }`}
              >
                <Rocket className="h-4 w-4" />
                {isReady
                  ? 'Approve for Client Deployment'
                  : `Reach ${readiness.threshold}% Readiness to Unlock`}
              </button>
            )}
          </div>
        </div>

        {/* Skill Breakdown */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm lg:col-span-7">
          <div className="mb-4 flex items-center justify-between">
            <h3 className="text-sm font-bold text-slate-900">Skill-by-Skill Progress</h3>
            <span className="text-xs text-slate-500">Target clearance bar: {readiness.threshold}%</span>
          </div>

          <div className="space-y-3">
            {readiness.skill_heatmap.map((item) => {
              const barColor =
                item.status === 'Ready'
                  ? 'bg-emerald-500'
                  : item.status === 'Borderline'
                  ? 'bg-amber-400'
                  : 'bg-rose-500';
              const badgeColor =
                item.status === 'Ready'
                  ? 'bg-emerald-100 text-emerald-800'
                  : item.status === 'Borderline'
                  ? 'bg-amber-100 text-amber-800'
                  : 'bg-rose-100 text-rose-800';

              return (
                <div
                  key={item.skill}
                  className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <div className="flex items-center gap-1.5">
                      <span className="font-bold text-slate-900">{item.skill}</span>
                      {verifiedMap[item.skill.toLowerCase()] && (
                        <span className="inline-flex items-center gap-0.5 rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-bold text-emerald-800">
                          <BadgeCheck className="h-3 w-3" />
                          Verified by {verifiedMap[item.skill.toLowerCase()].manager_name}
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-2.5">
                      <span className="font-semibold text-slate-700">{item.bkt_mastery}%</span>
                      <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${badgeColor}`}>
                        {item.status}
                      </span>
                      {item.status !== 'Ready' && (
                        <button
                          onClick={() => onGoToElai(item.skill)}
                          className="font-semibold text-indigo-600 hover:text-indigo-500"
                        >
                          Practice →
                        </button>
                      )}
                    </div>
                  </div>
                  <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-200">
                    <div className={`h-full rounded-full ${barColor}`} style={{ width: `${item.bkt_mastery}%` }} />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* History Row */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
            <TrendingUp className="h-4 w-4 text-indigo-600" />
            Readiness Progress Over Time
          </div>
          {readiness.bkt_history.length === 0 ? (
            <p className="text-xs text-slate-500">No interview sessions completed yet.</p>
          ) : (
            <div className="space-y-2">
              {readiness.bkt_history.map((pt) => (
                <div
                  key={pt.step}
                  className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-3.5 py-2.5 text-xs"
                >
                  <span className="font-semibold text-slate-800">
                    #{pt.step} · {pt.skill}
                  </span>
                  <span className="font-bold text-indigo-700">Readiness: {pt.acps_score}%</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="mb-3 text-sm font-bold text-slate-900">Recent AI Interview Sessions</div>
          {readiness.recent_evaluations.length === 0 ? (
            <p className="text-xs text-slate-500">
              Complete a practice interview in Step 3 to see your verified scores here.
            </p>
          ) : (
            <div className="space-y-2">
              {readiness.recent_evaluations.map((ev) => (
                <div
                  key={ev.evaluation_id}
                  className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-3.5 py-2.5 text-xs"
                >
                  <div>
                    <div className="font-bold text-slate-900">{ev.skill_topic}</div>
                    <div className="text-[11px] text-slate-500">
                      {ev.language === 'non_coding'
                        ? 'Scenario (No Code)'
                        : `Code: ${ev.code_passed ? 'Passed' : 'Needs work'}`}
                      {ev.proctored ? ` · Proctored (${Math.round(ev.integrity_score)}%)` : ''}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-slate-800">{ev.consensus_score}%</span>
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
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
    </div>
  );
}

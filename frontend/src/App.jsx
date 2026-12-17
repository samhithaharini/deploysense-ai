import React, { useEffect, useState } from 'react';
import {
  Briefcase,
  Sparkles,
  TerminalSquare,
  LayoutDashboard,
  ShieldCheck,
  LogOut,
  UserCircle2,
  UserCog,
  CalendarDays,
  Bell,
  CheckCheck,
  Users,
} from 'lucide-react';
import { api, clearStoredAuth, getStoredAuth, setStoredAuth } from './api';
import LoginPage from './components/LoginPage';
import AccountGapTab from './components/AccountGapTab';
import ScheduleTab from './components/ScheduleTab';
import ElaiPrepTab from './components/ElaiPrepTab';
import InterviewTab from './components/InterviewTab';
import DashboardTab from './components/DashboardTab';
import ProfileTab from './components/ProfileTab';
import ManagerDashboardTab from './components/ManagerDashboardTab';

const ASSOCIATE_STEPS = [
  { id: 'gaps', label: '1. Match JD & Resume', icon: Briefcase },
  { id: 'schedule', label: '2. Study Plan & Slots', icon: CalendarDays },
  { id: 'elai', label: '3. Study Guide', icon: Sparkles },
  { id: 'interview', label: '4. Proctored Interview', icon: TerminalSquare },
  { id: 'dashboard', label: '5. Readiness Report', icon: LayoutDashboard },
  { id: 'profile', label: 'My Profile', icon: UserCog },
];

const MANAGER_STEPS = [
  { id: 'manager', label: 'Team Dashboard', icon: Users },
  { id: 'profile', label: 'My Profile', icon: UserCog },
];

function isManagerRole(role) {
  return ['manager', 'delivery_manager', 'admin'].includes(role);
}

export default function App() {
  const initialAuth = getStoredAuth();
  const [token, setToken] = useState(initialAuth.token);
  const [currentUser, setCurrentUser] = useState(initialAuth.user);

  const [activeTab, setActiveTab] = useState(
    isManagerRole(initialAuth.user?.role) ? 'manager' : 'gaps'
  );
  const [accounts, setAccounts] = useState([]);
  const [associates, setAssociates] = useState([]);
  const [selectedAccountId, setSelectedAccountId] = useState('');
  const [selectedAssociateId, setSelectedAssociateId] = useState('');
  const [bootError, setBootError] = useState('');

  const [targetSkill, setTargetSkill] = useState('');
  const [capsule, setCapsule] = useState(null);
  const [elaiLoading, setElaiLoading] = useState(false);

  const [interviewState, setInterviewState] = useState(null);
  const [readiness, setReadiness] = useState(null);
  const [readinessLoading, setReadinessLoading] = useState(false);

  // Notifications state
  const [notifications, setNotifications] = useState([]);
  const [notifOpen, setNotifOpen] = useState(false);

  function handleAuthenticated(newToken, user) {
    setStoredAuth(newToken, user);
    setToken(newToken);
    setCurrentUser(user);
    setActiveTab(isManagerRole(user?.role) ? 'manager' : 'gaps');
    setBootError('');
  }

  function handleLogout() {
    clearStoredAuth();
    setToken(null);
    setCurrentUser(null);
    setAccounts([]);
    setAssociates([]);
    setSelectedAccountId('');
    setSelectedAssociateId('');
    setReadiness(null);
    setCapsule(null);
    setInterviewState(null);
    setNotifications([]);
  }

  async function refreshNotifications() {
    if (!token) return;
    try {
      const items = await api.getNotifications();
      setNotifications(items || []);
    } catch {
      // ignore
    }
  }

  async function loadWorkspace() {
    try {
      const data = await api.getDemoState();
      setAccounts(data.accounts || []);
      setAssociates(data.associates || []);
      if (data.accounts?.length && !selectedAccountId) {
        setSelectedAccountId(data.accounts[0].account_id);
        if (data.accounts[0].skill_rubric?.length) {
          setTargetSkill(data.accounts[0].skill_rubric[0].skill);
        }
      }
      const preferred = data.my_profile || data.associates?.[0];
      if (preferred) {
        setSelectedAssociateId(preferred.associate_id);
        if (preferred.gaps?.length) setTargetSkill(preferred.gaps[0].skill);
      }
      refreshNotifications();
    } catch (err) {
      if (err.status === 401) {
        handleLogout();
      } else {
        setBootError(`Could not connect to backend: ${err.message}`);
      }
    }
  }

  useEffect(() => {
    if (!token) return;
    loadWorkspace();
  }, [token]);

  const selectedAccount = accounts.find((a) => a.account_id === selectedAccountId) || null;
  const selectedAssociate = associates.find((a) => a.associate_id === selectedAssociateId) || null;

  async function refreshReadiness(assocId = selectedAssociateId) {
    if (!assocId || !token) return;
    setReadinessLoading(true);
    try {
      const dash = await api.getReadiness(assocId);
      setReadiness(dash);
    } catch {
      // ignore
    } finally {
      setReadinessLoading(false);
    }
  }

  useEffect(() => {
    if (selectedAssociateId && token) {
      refreshReadiness(selectedAssociateId);
    }
  }, [selectedAssociateId, token]);

  async function handleGenerateElai(skillName, focusModule = null) {
    if (!selectedAssociate || !selectedAccount) return null;
    const skill = skillName || targetSkill || selectedAccount.skill_rubric?.[0]?.skill;
    if (!skill) return null;
    setTargetSkill(skill);
    setElaiLoading(true);
    try {
      const cap = await api.generateElai({
        associate_id: selectedAssociate.associate_id,
        account_id: selectedAccount.account_id,
        target_skill: skill,
        focus_module: focusModule,
      });
      setCapsule(cap);
      return cap;
    } finally {
      setElaiLoading(false);
    }
  }

  function handleLaunchElaiFromGap(skill, focusModule = null) {
    setActiveTab('elai');
    handleGenerateElai(skill, focusModule);
  }

  function handleLaunchMcqFromStudy(skill) {
    setInterviewState((prev) => ({
      ...(prev || {}),
      skillTopic: skill,
      preferredMode: 'mcq',
      proctoredRequested: true,
    }));
    setActiveTab('interview');
  }

  function handleStartInterviewFromKata(cap, options = {}) {
    setInterviewState({
      skillTopic: cap.target_skill,
      question: cap.coding_kata.interview_question,
      candidateAnswer: '',
      starterCode: cap.coding_kata.starter_code,
      code: cap.coding_kata.starter_code,
      sampleStrongAnswer: cap.coding_kata.sample_strong_answer,
      sampleStrongCode: cap.coding_kata.sample_strong_code,
      sampleWeakAnswer: cap.coding_kata.sample_weak_answer,
      sampleWeakCode: cap.coding_kata.sample_weak_code,
      language: cap.coding_kata.language,
      testCases: cap.coding_kata.test_cases,
      proctoredRequested: Boolean(options.proctored),
      preferredMode: options.preferredMode || 'coding',
      scheduleDay: options.scheduleDay || null,
    });
    setActiveTab('interview');
  }

  async function handleStartProctoredFromSchedule(skillName, dayNumber) {
    const cap = await handleGenerateElai(skillName);
    if (cap) {
      handleStartInterviewFromKata(cap, { proctored: true, scheduleDay: dayNumber });
    }
  }

  async function handleNotificationAction(ntf) {
    if (!ntf.notif_id.startsWith('live-')) {
      await api.markNotificationRead(ntf.notif_id);
    }
    setNotifOpen(false);
    if (ntf.action_tab === 'elai' && ntf.action_skill) {
      handleLaunchElaiFromGap(ntf.action_skill);
    } else if (ntf.action_tab) {
      setActiveTab(ntf.action_tab);
    }
    refreshNotifications();
  }

  if (!token || !currentUser) {
    return <LoginPage onAuthenticated={handleAuthenticated} />;
  }

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-bold text-slate-900">DeploySense AI</h1>
              <p className="text-[11px] text-slate-500">Internal Hiring &amp; Readiness Platform</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 text-xs">
            {/* Notification Bell Dropdown */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  refreshNotifications();
                  setNotifOpen((v) => !v);
                }}
                className="relative flex h-8 w-8 items-center justify-center rounded-full border border-slate-200 bg-white text-slate-700 hover:border-indigo-400"
                aria-label="Notifications"
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-rose-600 px-1 text-[10px] font-bold text-white">
                    {unreadCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 sm:w-96 rounded-2xl border border-slate-200 bg-white p-4 shadow-xl z-30">
                  <div className="mb-3 flex items-center justify-between">
                    <span className="text-xs font-bold text-slate-900">
                      Smart Learning &amp; Score Alerts
                    </span>
                    <button
                      type="button"
                      onClick={async () => {
                        await api.markAllNotificationsRead();
                        refreshNotifications();
                      }}
                      className="inline-flex items-center gap-1 text-[11px] font-semibold text-indigo-600 hover:text-indigo-500"
                    >
                      <CheckCheck className="h-3.5 w-3.5" />
                      Mark all read
                    </button>
                  </div>

                  {notifications.length === 0 ? (
                    <p className="py-4 text-center text-xs text-slate-500">
                      No notifications yet. Add a JD &amp; skills to get started.
                    </p>
                  ) : (
                    <div className="max-h-80 space-y-2 overflow-y-auto">
                      {notifications.map((n) => (
                        <button
                          key={n.notif_id}
                          type="button"
                          onClick={() => handleNotificationAction(n)}
                          className={`block w-full rounded-xl border p-3 text-left transition ${
                            n.is_read
                              ? 'border-slate-100 bg-slate-50/50 text-slate-600'
                              : 'border-indigo-100 bg-indigo-50/60 text-slate-900 hover:bg-indigo-50'
                          }`}
                        >
                          <div className="text-xs font-bold">{n.title}</div>
                          <div className="mt-0.5 text-[11px] leading-relaxed text-slate-600">
                            {n.message}
                          </div>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>

            <button
              onClick={() => setActiveTab('profile')}
              className="flex items-center gap-2 rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 hover:bg-indigo-100"
            >
              <UserCircle2 className="h-4 w-4 text-indigo-600" />
              <span className="font-semibold text-indigo-950">{currentUser.name}</span>
              <span className="rounded-full bg-white px-2 py-0.5 text-[10px] font-bold uppercase text-indigo-700">
                {isManagerRole(currentUser.role) && currentUser.role !== 'admin'
                  ? 'Manager'
                  : currentUser.role.replace('_', ' ')}
              </span>
            </button>

            <button
              onClick={handleLogout}
              className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-white px-3 py-1 font-semibold text-slate-600 hover:border-rose-300 hover:text-rose-700"
            >
              <LogOut className="h-3.5 w-3.5" />
              Sign Out
            </button>
          </div>
        </div>

        <div className="border-t border-slate-100 bg-slate-50/70">
          <nav className="mx-auto flex max-w-7xl gap-2 overflow-x-auto px-4 py-2 sm:px-6">
            {(isManagerRole(currentUser.role) ? MANAGER_STEPS : ASSOCIATE_STEPS).map((step) => {
              const Icon = step.icon;
              const active = activeTab === step.id;
              return (
                <button
                  key={step.id}
                  onClick={() => setActiveTab(step.id)}
                  className={`inline-flex items-center gap-2 whitespace-nowrap rounded-xl px-4 py-2 text-xs font-semibold transition ${
                    active
                      ? 'bg-indigo-600 text-white shadow-sm'
                      : 'border border-slate-200 bg-white text-slate-600 hover:border-indigo-300 hover:text-indigo-700'
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {step.label}
                </button>
              );
            })}
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {bootError && (
          <div className="mb-5 rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs font-medium text-rose-700">
            {bootError}
          </div>
        )}

        {activeTab === 'manager' && isManagerRole(currentUser.role) && (
          <ManagerDashboardTab currentUser={currentUser} />
        )}

        {activeTab === 'gaps' && (
          <AccountGapTab
            currentUser={currentUser}
            accounts={accounts}
            associates={associates}
            selectedAccount={selectedAccount}
            selectedAssociate={selectedAssociate}
            onSelectAccount={(id) => setSelectedAccountId(id)}
            onSelectAssociate={(id) => {
              setSelectedAssociateId(id);
              const found = associates.find((a) => a.associate_id === id);
              if (found?.gaps?.length) setTargetSkill(found.gaps[0].skill);
            }}
            onAccountCreated={(acc) => {
              setAccounts((prev) => [acc, ...prev]);
              setSelectedAccountId(acc.account_id);
              if (acc.skill_rubric?.length) setTargetSkill(acc.skill_rubric[0].skill);
              loadWorkspace();
            }}
            onAccountDeleted={(deletedId) => {
              const remaining = accounts.filter((a) => a.account_id !== deletedId);
              setAccounts(remaining);
              setSelectedAccountId(remaining[0]?.account_id || '');
              setCapsule(null);
              loadWorkspace();
            }}
            onAssociateUpdated={(prof) => {
              setAssociates((prev) => {
                const exists = prev.some((a) => a.associate_id === prof.associate_id);
                return exists
                  ? prev.map((a) => (a.associate_id === prof.associate_id ? prof : a))
                  : [prof, ...prev];
              });
              setSelectedAssociateId(prof.associate_id);
              if (prof.gaps?.length) setTargetSkill(prof.gaps[0].skill);
              refreshReadiness(prof.associate_id);
              refreshNotifications();
            }}
            onLaunchElai={handleLaunchElaiFromGap}
            onGoToSchedule={(skill) => {
              if (skill) setTargetSkill(skill);
              setActiveTab('schedule');
            }}
            onGoToProfile={() => setActiveTab('profile')}
          />
        )}

        {activeTab === 'schedule' && (
          <ScheduleTab
            selectedAccount={selectedAccount}
            onGoToStep1={() => setActiveTab('gaps')}
            onOpenStudyGuide={handleLaunchElaiFromGap}
            onStartProctoredAssessment={handleStartProctoredFromSchedule}
            onScheduleChanged={() => {
              refreshNotifications();
              refreshReadiness(selectedAssociateId);
            }}
          />
        )}

        {activeTab === 'elai' && (
          <ElaiPrepTab
            selectedAccount={selectedAccount}
            capsule={capsule}
            loading={elaiLoading}
            targetSkill={targetSkill}
            onSelectTargetSkill={setTargetSkill}
            onGenerateCapsule={handleGenerateElai}
            onStartInterviewFromKata={(cap) =>
              handleStartInterviewFromKata(cap, { proctored: true, preferredMode: 'coding' })
            }
            onStartMcqQuiz={handleLaunchMcqFromStudy}
            onGoToStep1={() => setActiveTab('gaps')}
          />
        )}

        {activeTab === 'interview' && (
          <InterviewTab
            selectedAssociate={selectedAssociate}
            selectedAccount={selectedAccount}
            interviewState={interviewState}
            onUpdateInterviewState={(patch) =>
              setInterviewState((prev) => ({ ...prev, ...patch }))
            }
            onEvaluationComplete={() => {
              refreshReadiness(selectedAssociateId);
              refreshNotifications();
            }}
            onRemediateToElai={(skill) => {
              setActiveTab('elai');
              if (skill) handleGenerateElai(skill);
            }}
            onGoToDashboard={() => setActiveTab('dashboard')}
          />
        )}

        {activeTab === 'dashboard' && (
          <DashboardTab
            currentUser={currentUser}
            readiness={readiness}
            loading={readinessLoading}
            onRefresh={() => refreshReadiness(selectedAssociateId)}
            onReadinessUpdated={setReadiness}
            onGoToElai={handleLaunchElaiFromGap}
          />
        )}

        {activeTab === 'profile' && (
          <ProfileTab
            onProfileSaved={(updated) => {
              const updatedUser = { ...currentUser, name: updated.name };
              setCurrentUser(updatedUser);
              setStoredAuth(token, updatedUser);
              loadWorkspace();
              refreshReadiness(updated.associate_id);
            }}
          />
        )}
      </main>
    </div>
  );
}

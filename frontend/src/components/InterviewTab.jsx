import React, { useEffect, useRef, useState } from 'react';
import {
  Play,
  ShieldAlert,
  Bot,
  Scale,
  Mic,
  MicOff,
  CheckCircle2,
  XCircle,
  Terminal,
  ArrowLeft,
  ArrowRight,
  Sparkles,
  Lightbulb,
  RotateCcw,
  Camera,
  Clock,
  Eye,
  ScanFace,
  ListChecks,
} from 'lucide-react';
import { api } from '../api';

export default function InterviewTab({
  selectedAssociate,
  selectedAccount,
  interviewState,
  onUpdateInterviewState,
  onEvaluationComplete,
  onRemediateToElai,
  onGoToDashboard,
}) {
  const [assessmentMode, setAssessmentMode] = useState('coding'); // 'coding' | 'mcq'
  const [runningSandbox, setRunningSandbox] = useState(false);
  const [evaluating, setEvaluating] = useState(false);
  const [sandboxOnlyResult, setSandboxOnlyResult] = useState(null);
  const [evaluationResult, setEvaluationResult] = useState(null);
  const [listening, setListening] = useState(false);
  const [showHint, setShowHint] = useState(false);
  const [error, setError] = useState('');

  // Authenticated 5-10 MCQ State
  const [mcqSkill, setMcqSkill] = useState('');
  const [mcqCount, setMcqCount] = useState(6);
  const [mcqQuiz, setMcqQuiz] = useState(null);
  const [mcqAnswers, setMcqAnswers] = useState({});
  const [mcqResult, setMcqResult] = useState(null);
  const [mcqBusy, setMcqBusy] = useState(false);

  // Live Proctoring State
  const [proctoringActive, setProctoringActive] = useState(false);
  const [cameraActive, setCameraActive] = useState(false);
  const [cameraNotice, setCameraNotice] = useState('');
  const [tabSwitches, setTabSwitches] = useState(0);
  const [pasteEvents, setPasteEvents] = useState(0);
  const [faceAlerts, setFaceAlerts] = useState(0);
  const [deviceAlerts, setDeviceAlerts] = useState(0);
  const [proctorStatus, setProctorStatus] = useState(null);
  const [proctorLog, setProctorLog] = useState([]);
  const [checkingCam, setCheckingCam] = useState(false);
  const [secondsLeft, setSecondsLeft] = useState(15 * 60);

  const editorRef = useRef(null);
  const gutterRef = useRef(null);
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const lastTabEventRef = useRef(0);
  const proctorStartRef = useRef(0);

  const {
    skillTopic,
    question,
    candidateAnswer,
    code,
    language,
    testCases,
    starterCode,
    sampleStrongAnswer,
    sampleStrongCode,
    sampleWeakAnswer,
    sampleWeakCode,
    proctoredRequested,
    scheduleDay,
    preferredMode,
  } = interviewState || {};

  const jdSkills = selectedAccount?.skill_rubric?.map((r) => r.skill) || [];

  useEffect(() => {
    if (preferredMode === 'mcq') {
      setAssessmentMode('mcq');
    } else if (preferredMode === 'coding') {
      setAssessmentMode('coding');
    }
    if (skillTopic) {
      setMcqSkill(skillTopic);
    } else if (jdSkills.length && !mcqSkill) {
      setMcqSkill(jdSkills[0]);
    }
  }, [preferredMode, skillTopic, selectedAccount?.account_id]);

  function appendLog(msg) {
    const timeLabel = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    setProctorLog((prev) => [`${timeLabel} — ${msg}`, ...prev].slice(0, 8));
  }

  async function runCameraVisionCheck() {
    if (!videoRef.current || !streamRef.current || videoRef.current.readyState < 2) return;
    setCheckingCam(true);
    try {
      const canvas = document.createElement('canvas');
      canvas.width = 480;
      canvas.height = 360;
      const ctx = canvas.getContext('2d');
      ctx.drawImage(videoRef.current, 0, 0, canvas.width, canvas.height);
      const dataUrl = canvas.toDataURL('image/jpeg', 0.75);
      const res = await api.analyzeProctorFrame(dataUrl);
      setProctorStatus(res);

      if (res.no_person_detected || res.multiple_people_detected || res.camera_covered) {
        setFaceAlerts((c) => c + 1);
      }
      if (res.phone_detected || res.earbuds_or_airpods_detected) {
        setDeviceAlerts((c) => c + 1);
      }
      if (res.violations?.length) {
        res.violations.forEach((v) => appendLog(v));
      }
    } catch {
      // ignore transient errors
    } finally {
      setCheckingCam(false);
    }
  }

  useEffect(() => {
    if (proctoredRequested) {
      setProctoringActive(true);
      setSecondsLeft(15 * 60);
      setTabSwitches(0);
      setPasteEvents(0);
      setFaceAlerts(0);
      setDeviceAlerts(0);
      setProctorLog([]);
      setProctorStatus(null);
    }
  }, [proctoredRequested, skillTopic]);

  useEffect(() => {
    if (!proctoringActive) {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
      setCameraActive(false);
      return;
    }

    proctorStartRef.current = Date.now();
    const timer = setInterval(() => {
      setSecondsLeft((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);

    function onVisibilityChange() {
      const now = Date.now();
      if (now - proctorStartRef.current < 3000) return;
      if (document.visibilityState === 'hidden' && now - lastTabEventRef.current > 1500) {
        lastTabEventRef.current = now;
        setTabSwitches((c) => c + 1);
        appendLog('Tab switched or minimized during proctored session.');
      }
    }

    document.addEventListener('visibilitychange', onVisibilityChange);

    let camInterval = null;
    if (navigator.mediaDevices?.getUserMedia) {
      navigator.mediaDevices
        .getUserMedia({ video: true, audio: false })
        .then((stream) => {
          streamRef.current = stream;
          setCameraActive(true);
          setCameraNotice('');
          if (videoRef.current) {
            videoRef.current.srcObject = stream;
          }
          setTimeout(() => runCameraVisionCheck(), 2000);
          camInterval = setInterval(() => runCameraVisionCheck(), 10000);
        })
        .catch(() => {
          setCameraActive(false);
          setCameraNotice('Camera access blocked — allow camera for 1-person, phone & AirPods monitoring.');
        });
    } else {
      setCameraNotice('Browser camera API unavailable — tab-switch & paste monitoring active.');
    }

    return () => {
      clearInterval(timer);
      if (camInterval) clearInterval(camInterval);
      document.removeEventListener('visibilitychange', onVisibilityChange);
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
    };
  }, [proctoringActive]);

  const integrityScore = Math.max(
    0,
    100 - tabSwitches * 10 - pasteEvents * 5 - faceAlerts * 15 - deviceAlerts * 20
  );
  const mins = String(Math.floor(secondsLeft / 60)).padStart(2, '0');
  const secs = String(secondsLeft % 60).padStart(2, '0');

  async function handleGenerateMcq(skillOverride) {
    if (!selectedAssociate || !selectedAccount) return;
    const topic = skillOverride || mcqSkill || jdSkills[0];
    if (!topic) return;
    setMcqBusy(true);
    setError('');
    setMcqResult(null);
    setMcqAnswers({});
    try {
      const qz = await api.generateMcq({
        associate_id: selectedAssociate.associate_id,
        account_id: selectedAccount.account_id,
        skill_topic: topic,
        num_questions: Math.max(5, Math.min(10, Number(mcqCount) || 6)),
      });
      setMcqQuiz(qz);
    } catch (err) {
      setError(err.message);
    } finally {
      setMcqBusy(false);
    }
  }

  async function handleSubmitMcq() {
    if (!mcqQuiz) return;
    setMcqBusy(true);
    setError('');
    try {
      if (proctoringActive && cameraActive) {
        await runCameraVisionCheck();
      }
      const res = await api.submitMcq({
        quiz_id: mcqQuiz.quiz_id,
        answers: mcqAnswers,
        schedule_day: scheduleDay || null,
        proctoring: {
          enabled: proctoringActive,
          camera_active: cameraActive,
          tab_switches: tabSwitches,
          paste_events: pasteEvents,
          face_alerts: faceAlerts,
          device_alerts: deviceAlerts,
          duration_seconds: proctoringActive ? 15 * 60 - secondsLeft : 0,
          integrity_score: proctoringActive ? integrityScore : 100.0,
          notes: proctorLog.length ? proctorLog : ['Clean MCQ session'],
        },
      });
      setMcqResult(res);
      onEvaluationComplete(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setMcqBusy(false);
    }
  }

  if (!selectedAccount || jdSkills.length === 0) {
    return (
      <div className="rounded-2xl border-2 border-dashed border-slate-200 bg-white p-12 text-center">
        <Terminal className="mx-auto h-10 w-10 text-indigo-500" />
        <h3 className="mt-3 text-base font-bold text-slate-900">No active assessment loaded yet</h3>
        <p className="mt-1 text-xs text-slate-500">
          Add a Job Description in Step 1 first to unlock Coding &amp; MCQ Assessments.
        </p>
        <button
          onClick={() => onRemediateToElai('')}
          className="mt-5 inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-semibold text-white hover:bg-indigo-500"
        >
          Go to Study Guide
          <ArrowRight className="h-4 w-4" />
        </button>
      </div>
    );
  }

  const lineCount = Math.max(12, (code || '').split('\n').length);

  function syncScroll() {
    if (editorRef.current && gutterRef.current) {
      gutterRef.current.scrollTop = editorRef.current.scrollTop;
    }
  }

  function handleVoiceToggle() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      setError('Voice input is not supported in this browser; please type your explanation.');
      return;
    }
    if (listening) {
      setListening(false);
      return;
    }
    setError('');
    const rec = new SpeechRecognition();
    rec.lang = 'en-US';
    rec.interimResults = false;
    rec.onstart = () => setListening(true);
    rec.onend = () => setListening(false);
    rec.onerror = () => setListening(false);
    rec.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      onUpdateInterviewState({
        candidateAnswer: candidateAnswer ? `${candidateAnswer} ${transcript}` : transcript,
      });
    };
    rec.start();
  }

  async function handleRunSandbox() {
    setRunningSandbox(true);
    setError('');
    try {
      const res = await api.runSandbox({
        language,
        code,
        test_cases: testCases,
      });
      setSandboxOnlyResult(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setRunningSandbox(false);
    }
  }

  async function handleEvaluateMadHac() {
    if (!selectedAssociate || !selectedAccount) return;
    setEvaluating(true);
    setError('');
    try {
      if (proctoringActive && cameraActive) {
        await runCameraVisionCheck();
      }
      const res = await api.evaluateInterview({
        associate_id: selectedAssociate.associate_id,
        account_id: selectedAccount.account_id,
        skill_topic: skillTopic,
        question,
        candidate_answer: candidateAnswer,
        code,
        language,
        test_cases: testCases,
        schedule_day: scheduleDay || null,
        proctoring: {
          enabled: proctoringActive,
          camera_active: cameraActive,
          tab_switches: tabSwitches,
          paste_events: pasteEvents,
          face_alerts: faceAlerts,
          device_alerts: deviceAlerts,
          duration_seconds: proctoringActive ? 15 * 60 - secondsLeft : 0,
          integrity_score: proctoringActive ? integrityScore : 100.0,
          notes: proctorLog.length ? proctorLog : ['Clean session'],
        },
      });
      setEvaluationResult(res);
      setSandboxOnlyResult(res.sandbox_result);
      onEvaluationComplete(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setEvaluating(false);
    }
  }

  function fillStrongDemo() {
    onUpdateInterviewState({
      candidateAnswer: sampleStrongAnswer || '',
      code: sampleStrongCode || code,
    });
    setEvaluationResult(null);
    setSandboxOnlyResult(null);
  }

  function fillWeakDemo() {
    onUpdateInterviewState({
      candidateAnswer: sampleWeakAnswer || 'We just return true.',
      code: sampleWeakCode || starterCode || code,
    });
    setEvaluationResult(null);
    setSandboxOnlyResult(null);
  }

  const activeLang = language || 'python';
  const isNonCoding = activeLang === 'non_coding';
  const ENV_META = {
    python: {
      file: 'solution.py',
      label: 'Python 3',
      runBtn: 'Run Python Tests',
      hint: 'Explain your approach clearly and implement input checks with try/except or raise ValueError (for Data Visualization use matplotlib.pyplot & seaborn with axis titles/labels and empty-data guards).',
    },
    java: {
      file: 'Solution.java',
      label: 'Java 22',
      runBtn: 'Compile & Run Java Tests',
      hint: 'Explain your approach clearly in Java and guard null inputs with IllegalArgumentException and try/catch error isolation.',
    },
    javascript: {
      file: 'solution.js',
      label: 'JavaScript',
      runBtn: 'Run JS Tests',
      hint: 'Explain your approach clearly and validate inputs (Array.isArray) with try/catch error handling.',
    },
    git: {
      file: 'git-commands.sh',
      label: 'Git & GitHub CLI',
      runBtn: 'Validate Git Workflow',
      hint: 'Enter one Git/GitHub command per line: create a feature branch (git checkout -b / switch -c), commit cleanly, run git fetch & git rebase origin/main, and never force-push to main.',
    },
    sql: {
      file: 'query.sql',
      label: 'SQL (SQLite)',
      runBtn: 'Run SQL Query Tests',
      hint: 'Write a clean SELECT query using WHERE filtering, GROUP BY aggregation, COALESCE null-safety, and deterministic ORDER BY.',
    },
    non_coding: {
      file: 'Scenario Assessment',
      label: 'Non-Coding (No Code)',
      runBtn: '',
      hint: 'No coding test is required for this skill. Explain stakeholder priorities, scope/risk trade-offs, root-cause mitigation, and measurable metrics.',
    },
  };
  const envMeta = ENV_META[activeLang] || ENV_META.python;
  const activeSandbox = evaluationResult?.sandbox_result || sandboxOnlyResult;

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-700">
          {error}
        </div>
      )}

      {/* Mode Switcher: Coding Interview vs Authenticated 5-10 MCQ Quiz */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white px-5 py-3.5 shadow-sm">
        <div className="inline-flex rounded-xl bg-slate-100 p-1 text-xs font-semibold">
          <button
            type="button"
            onClick={() => setAssessmentMode('coding')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 transition ${
              assessmentMode === 'coding' ? 'bg-white text-indigo-700 shadow-sm' : 'text-slate-600'
            }`}
          >
            <Terminal className="h-3.5 w-3.5" />
            {isNonCoding ? 'Scenario & Verbal Interview' : 'Coding & Verbal Interview'}
          </button>
          <button
            type="button"
            onClick={() => setAssessmentMode('mcq')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 transition ${
              assessmentMode === 'mcq' ? 'bg-white text-indigo-700 shadow-sm' : 'text-slate-600'
            }`}
          >
            <ListChecks className="h-3.5 w-3.5" />
            MCQ Assessment (5–10 Questions)
          </button>
        </div>

        <span className="text-xs text-slate-500">
          Authenticated Assessment · Scores update your Readiness Report
        </span>
      </div>

      {/* Proctoring Guard Bar */}
      <div
        className={`rounded-2xl border px-5 py-4 shadow-sm ${
          proctorStatus?.status === 'VIOLATION'
            ? 'border-rose-300 bg-rose-50/70'
            : proctoringActive
            ? 'border-emerald-200 bg-emerald-50/70'
            : 'border-slate-200 bg-white'
        }`}
      >
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div
              className={`flex h-10 w-10 items-center justify-center rounded-xl ${
                proctorStatus?.status === 'VIOLATION'
                  ? 'bg-rose-600 text-white'
                  : proctoringActive
                  ? 'bg-emerald-600 text-white'
                  : 'bg-slate-100 text-slate-600'
              }`}
            >
              <Eye className="h-5 w-5" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2 text-xs font-bold text-slate-900">
                <span>AI Camera &amp; Browser Proctoring</span>
                <span
                  className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                    proctoringActive ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-100 text-slate-600'
                  }`}
                >
                  {proctoringActive ? 'ACTIVE' : 'OFF'}
                </span>
                {proctorStatus && (
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                      proctorStatus.status === 'CLEAR'
                        ? 'bg-emerald-100 text-emerald-800'
                        : 'bg-rose-100 text-rose-800'
                    }`}
                  >
                    {proctorStatus.status} ({proctorStatus.proctor_engine === 'gemini_vision' ? 'Gemini Vision' : 'Liveness'})
                  </span>
                )}
              </div>
              <p className="mt-0.5 text-[11px] text-slate-600">
                {proctoringActive
                  ? cameraNotice ||
                    'Checks: Only 1 person in frame · No mobile phones · No AirPods/earbuds · Tab-switch & paste guard.'
                  : 'Enable proctoring for camera verification (1 person, no phone/AirPods) and tab-switch monitoring.'}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {proctoringActive && (
              <>
                <div className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 font-mono text-xs font-bold text-slate-800">
                  <Clock className="h-3.5 w-3.5 text-indigo-600" />
                  {mins}:{secs}
                </div>
                <div className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700">
                  Integrity:{' '}
                  <strong className={integrityScore >= 85 ? 'text-emerald-700' : 'text-rose-700'}>
                    {integrityScore}%
                  </strong>{' '}
                  · Tabs: {tabSwitches} · Cam: {faceAlerts} · Devices: {deviceAlerts}
                </div>
                {cameraActive && (
                  <>
                    <button
                      type="button"
                      onClick={runCameraVisionCheck}
                      disabled={checkingCam}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-white px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-50"
                    >
                      <ScanFace className="h-3.5 w-3.5" />
                      {checkingCam ? 'Scanning...' : 'Verify Camera'}
                    </button>
                    <div className="relative h-12 w-16 overflow-hidden rounded-xl border border-emerald-400 bg-black">
                      <video ref={videoRef} autoPlay muted playsInline className="h-full w-full object-cover" />
                      <Camera className="absolute bottom-0.5 right-0.5 h-3 w-3 text-emerald-400" />
                    </div>
                  </>
                )}
              </>
            )}
            <button
              type="button"
              onClick={() => setProctoringActive((v) => !v)}
              className={`rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
                proctoringActive
                  ? 'border border-slate-300 bg-white text-slate-700 hover:bg-slate-50'
                  : 'bg-indigo-600 text-white hover:bg-indigo-500'
              }`}
            >
              {proctoringActive ? 'Disable Proctoring' : 'Enable Proctoring'}
            </button>
          </div>
        </div>

        {proctoringActive && proctorLog.length > 0 && (
          <div className="mt-3 rounded-xl border border-rose-200 bg-white p-3 text-[11px] text-rose-800">
            <div className="font-bold">Proctoring Violation Log:</div>
            <ul className="mt-1 space-y-0.5">
              {proctorLog.map((entry, idx) => (
                <li key={idx}>• {entry}</li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* MODE B: AUTHENTICATED 5-10 MCQ ASSESSMENT */}
      {assessmentMode === 'mcq' ? (
        <div className="space-y-6">
          <div className="flex flex-wrap items-end justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Authenticated Skill MCQ Assessment
              </h2>
              <p className="mt-0.5 text-xs text-slate-500">
                Choose a skill and 5 to 10 questions. Answers are graded securely on the server.
              </p>
            </div>
            <div className="flex flex-wrap items-end gap-3">
              <div>
                <label className="block text-[11px] font-semibold text-slate-600">Skill</label>
                <select
                  value={mcqSkill || jdSkills[0]}
                  onChange={(e) => setMcqSkill(e.target.value)}
                  className="mt-1 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-800"
                >
                  {jdSkills.map((sk) => (
                    <option key={sk} value={sk}>
                      {sk}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-600">Questions (5–10)</label>
                <input
                  type="number"
                  min="5"
                  max="10"
                  value={mcqCount}
                  onChange={(e) => setMcqCount(Math.max(5, Math.min(10, Number(e.target.value) || 5)))}
                  className="mt-1 w-24 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-800"
                />
              </div>
              <button
                type="button"
                onClick={() => handleGenerateMcq()}
                disabled={mcqBusy}
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
              >
                <Sparkles className="h-4 w-4" />
                {mcqBusy ? 'Generating Quiz...' : mcqQuiz ? 'New MCQ Quiz' : 'Start MCQ Quiz'}
              </button>
            </div>
          </div>

          {mcqQuiz && (
            <div className="space-y-4">
              <div className="flex items-center justify-between rounded-xl border border-indigo-100 bg-indigo-50/70 px-5 py-3 text-xs font-semibold text-indigo-900">
                <span>
                  Topic: {mcqQuiz.skill_topic} · Level: {mcqQuiz.level_label}
                </span>
                <span>
                  Answered: {Object.keys(mcqAnswers).length} / {mcqQuiz.questions.length}
                </span>
              </div>

              {mcqQuiz.questions.map((q, idx) => {
                const resItem = mcqResult?.results?.find((r) => r.question_id === q.question_id);
                return (
                  <div key={q.question_id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                    <div className="flex items-start justify-between gap-3">
                      <h4 className="text-sm font-bold text-slate-900">
                        Q{idx + 1}. {q.question}
                      </h4>
                      <span className="shrink-0 rounded-full bg-slate-100 px-2.5 py-0.5 text-[10px] font-bold text-slate-700">
                        {q.difficulty}
                      </span>
                    </div>

                    <div className="mt-3 space-y-2">
                      {q.options.map((opt, optIdx) => {
                        const selected = mcqAnswers[q.question_id] === optIdx;
                        let style = 'border-slate-200 bg-slate-50/60 hover:border-indigo-300';
                        if (resItem) {
                          if (optIdx === resItem.correct_index) {
                            style = 'border-emerald-400 bg-emerald-50 text-emerald-900';
                          } else if (selected && !resItem.is_correct) {
                            style = 'border-rose-400 bg-rose-50 text-rose-900';
                          }
                        } else if (selected) {
                          style = 'border-indigo-500 bg-indigo-50 text-indigo-950';
                        }

                        return (
                          <button
                            key={optIdx}
                            type="button"
                            disabled={!!mcqResult}
                            onClick={() =>
                              setMcqAnswers((prev) => ({ ...prev, [q.question_id]: optIdx }))
                            }
                            className={`flex w-full items-center gap-3 rounded-xl border px-4 py-2.5 text-left text-xs font-medium transition ${style}`}
                          >
                            <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full border border-current text-[10px] font-bold">
                              {String.fromCharCode(65 + optIdx)}
                            </span>
                            <span>{opt}</span>
                          </button>
                        );
                      })}
                    </div>

                    {resItem && (
                      <div
                        className={`mt-3 rounded-xl p-3 text-xs ${
                          resItem.is_correct ? 'bg-emerald-50 text-emerald-900' : 'bg-amber-50 text-amber-900'
                        }`}
                      >
                        <strong>{resItem.is_correct ? '✓ Correct: ' : '✗ Explanation: '}</strong>
                        {resItem.explanation}
                      </div>
                    )}
                  </div>
                );
              })}

              {!mcqResult ? (
                <button
                  type="button"
                  onClick={handleSubmitMcq}
                  disabled={mcqBusy || Object.keys(mcqAnswers).length < mcqQuiz.questions.length}
                  className="flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 py-3 text-sm font-semibold text-white shadow-sm hover:bg-emerald-500 disabled:opacity-50"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  {mcqBusy ? 'Grading...' : `Submit All ${mcqQuiz.questions.length} Answers`}
                </button>
              ) : (
                <div
                  className={`rounded-2xl border p-6 shadow-sm ${
                    mcqResult.decision === 'PASS'
                      ? 'border-emerald-300 bg-emerald-50'
                      : 'border-rose-300 bg-rose-50'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <div className="text-base font-extrabold text-slate-900">
                        MCQ Score: {mcqResult.correct_count} / {mcqResult.total_questions} ({mcqResult.score_percent}%)
                      </div>
                      <p className="mt-1 text-xs text-slate-700">
                        Decision: <strong>{mcqResult.decision}</strong> · Updated Readiness Score:{' '}
                        <strong>{mcqResult.bkt_update.acps_score}%</strong>
                      </p>
                    </div>
                    <button
                      onClick={onGoToDashboard}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
                    >
                      View Readiness Report
                      <ArrowRight className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      ) : !interviewState ? (
        <div className="rounded-2xl border-2 border-dashed border-slate-200 bg-white p-12 text-center">
          <Terminal className="mx-auto h-10 w-10 text-indigo-500" />
          <h3 className="mt-3 text-base font-bold text-slate-900">No coding task loaded yet</h3>
          <p className="mt-1 text-xs text-slate-500">
            Open your Study Guide to launch a coding task, or switch to the <strong>MCQ Assessment (5–10 Questions)</strong> tab above.
          </p>
          <button
            onClick={() => onRemediateToElai('')}
            className="mt-5 inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-semibold text-white hover:bg-indigo-500"
          >
            Go to Study Guide
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      ) : (
        <>
          {/* Question Banner */}
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <span className="inline-flex items-center rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-bold text-indigo-700">
                  {envMeta.label} Assessment · {skillTopic} {scheduleDay ? `· Day ${scheduleDay}` : ''}
                </span>
                <h2 className="mt-1.5 text-base font-bold text-slate-900">{question}</h2>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => setShowHint((v) => !v)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-800 hover:bg-amber-100"
                >
                  <Lightbulb className="h-3.5 w-3.5" />
                  {showHint ? 'Hide Hint' : 'Hint'}
                </button>
                <button
                  type="button"
                  onClick={fillStrongDemo}
                  className="rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-700 hover:bg-emerald-100"
                >
                  Demo: Strong Answer
                </button>
                <button
                  type="button"
                  onClick={fillWeakDemo}
                  className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                >
                  Demo: Weak Answer
                </button>
              </div>
            </div>

            {showHint && (
              <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50/70 p-3.5 text-xs text-amber-900">
                <strong>Tip:</strong> {envMeta.hint}
              </div>
            )}
          </div>

          <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-12">
            <div className="space-y-5 lg:col-span-7">
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="mb-2.5 flex items-center justify-between">
                  <label className="text-xs font-bold text-slate-800">
                    {isNonCoding
                      ? '1. Your Scenario / Conceptual Response (Speak or Type — No Code Required)'
                      : '1. Explain Your Approach (Speak or Type)'}
                  </label>
                  <button
                    type="button"
                    onClick={handleVoiceToggle}
                    className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold ${
                      listening
                        ? 'bg-rose-600 text-white'
                        : 'border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100'
                    }`}
                  >
                    {listening ? <MicOff className="h-3.5 w-3.5" /> : <Mic className="h-3.5 w-3.5" />}
                    {listening ? 'Listening...' : 'Voice'}
                  </button>
                </div>
                <textarea
                  rows={isNonCoding ? 8 : 3}
                  value={candidateAnswer}
                  onPaste={() => {
                    if (proctoringActive) {
                      setPasteEvents((p) => p + 1);
                      appendLog('Paste detected in explanation field.');
                    }
                  }}
                  onChange={(e) => onUpdateInterviewState({ candidateAnswer: e.target.value })}
                  placeholder={
                    isNonCoding
                      ? 'Describe your step-by-step approach, stakeholder priorities, trade-offs, risks, and measurable metrics...'
                      : 'Write your explanation here...'
                  }
                  className="w-full rounded-xl border border-slate-300 bg-slate-50/50 p-3 text-xs leading-relaxed text-slate-900 focus:border-indigo-500 focus:bg-white focus:outline-none"
                />

                {isNonCoding && (
                  <div className="mt-4 flex items-center justify-between gap-3 border-t border-slate-100 pt-3">
                    <span className="text-[11px] font-medium text-slate-500">
                      Non-coding skill mode: evaluated directly on clarity, structure, and domain trade-offs.
                    </span>
                    <button
                      type="button"
                      onClick={handleEvaluateMadHac}
                      disabled={evaluating}
                      className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-500 disabled:opacity-50"
                    >
                      <Sparkles className="h-3.5 w-3.5" />
                      {evaluating ? 'Reviewing...' : 'Submit Scenario Assessment'}
                    </button>
                  </div>
                )}
              </div>

              {!isNonCoding && (
              <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 bg-slate-900 px-4 py-2.5 text-white">
                  <div className="flex items-center gap-2">
                    <Terminal className="h-4 w-4 text-emerald-400" />
                    <span className="font-mono text-xs font-semibold text-slate-200">
                      {envMeta.file}
                    </span>
                  </div>

                  <div className="flex items-center gap-2">
                    <select
                      value={activeLang}
                      onChange={(e) => onUpdateInterviewState({ language: e.target.value })}
                      className="rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1 font-mono text-xs text-slate-200"
                    >
                      <option value="python">Python 3</option>
                      <option value="java">Java 22</option>
                      <option value="javascript">JavaScript</option>
                      <option value="git">Git &amp; GitHub CLI</option>
                      <option value="sql">SQL (SQLite)</option>
                      <option value="non_coding">Non-Coding (No Code)</option>
                    </select>
                    {starterCode && (
                      <button
                        type="button"
                        onClick={() => {
                          onUpdateInterviewState({ code: starterCode, candidateAnswer: '' });
                          setEvaluationResult(null);
                          setSandboxOnlyResult(null);
                        }}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs text-slate-300 hover:text-white"
                      >
                        <RotateCcw className="h-3 w-3" />
                        Reset
                      </button>
                    )}
                  </div>
                </div>

                <div className="flex h-80 bg-[#0f172a]">
                  <div
                    ref={gutterRef}
                    aria-hidden="true"
                    className="w-12 shrink-0 select-none overflow-hidden border-r border-slate-800 bg-slate-950/60 py-3 pr-3 text-right font-mono text-[13px] leading-6 text-slate-500"
                  >
                    {Array.from({ length: lineCount }, (_, i) => (
                      <div key={i}>{i + 1}</div>
                    ))}
                  </div>
                  <textarea
                    ref={editorRef}
                    onScroll={syncScroll}
                    spellCheck={false}
                    wrap="off"
                    value={code}
                    onPaste={() => {
                      if (proctoringActive) {
                        setPasteEvents((p) => p + 1);
                        appendLog('Paste detected in code editor.');
                      }
                    }}
                    onChange={(e) => onUpdateInterviewState({ code: e.target.value })}
                    onKeyDown={(e) => {
                      if (e.key === 'Tab') {
                        e.preventDefault();
                        const start = e.target.selectionStart;
                        const end = e.target.selectionEnd;
                        const next = code.substring(0, start) + '    ' + code.substring(end);
                        onUpdateInterviewState({ code: next });
                      }
                    }}
                    className="h-full w-full resize-none overflow-auto bg-transparent px-4 py-3 font-mono text-[13px] leading-6 text-emerald-300 focus:outline-none"
                  />
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 bg-slate-50 px-4 py-3">
                  <button
                    type="button"
                    onClick={handleRunSandbox}
                    disabled={runningSandbox}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-800 shadow-sm hover:bg-slate-100 disabled:opacity-50"
                  >
                    <Play className="h-3.5 w-3.5 text-emerald-600" />
                    {runningSandbox ? 'Running...' : envMeta.runBtn}
                  </button>

                  <button
                    type="button"
                    onClick={handleEvaluateMadHac}
                    disabled={evaluating}
                    className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-500 disabled:opacity-50"
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    {evaluating ? 'Reviewing...' : 'Submit Assessment'}
                  </button>
                </div>

                {activeSandbox && (
                  <div className="space-y-2 border-t border-slate-200 bg-white px-4 py-3 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-1.5 font-bold">
                        {activeSandbox.passed ? (
                          <>
                            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                            <span className="text-emerald-700">
                              Tests Passed ({activeSandbox.passed_tests}/{activeSandbox.total_tests})
                            </span>
                          </>
                        ) : (
                          <>
                            <XCircle className="h-4 w-4 text-rose-600" />
                            <span className="text-rose-700">
                              Tests Failed ({activeSandbox.passed_tests}/{activeSandbox.total_tests})
                            </span>
                          </>
                        )}
                      </div>
                      <div className="flex gap-1.5 text-[11px]">
                        <span
                          className={`rounded-full px-2.5 py-0.5 font-semibold ${
                            activeSandbox.ast_report.has_error_handling
                              ? 'bg-emerald-100 text-emerald-800'
                              : 'bg-rose-100 text-rose-800'
                          }`}
                        >
                          {activeSandbox.ast_report.has_error_handling
                            ? activeLang === 'git'
                              ? '✓ Safe Sync'
                              : '✓ Error Handling'
                            : activeLang === 'git'
                            ? '✗ Safe Sync'
                            : '✗ Error Handling'}
                        </span>
                        <span
                          className={`rounded-full px-2.5 py-0.5 font-semibold ${
                            activeSandbox.ast_report.has_edge_case_guards
                              ? 'bg-emerald-100 text-emerald-800'
                              : 'bg-amber-100 text-amber-800'
                          }`}
                        >
                          {activeSandbox.ast_report.has_edge_case_guards
                            ? activeLang === 'git'
                              ? '✓ Branch Guard'
                              : '✓ Edge Guards'
                            : activeLang === 'git'
                            ? '✗ Branch Guard'
                            : '✗ Edge Guards'}
                        </span>
                      </div>
                    </div>

                    {activeSandbox.stderr && (
                      <pre className="max-h-24 overflow-auto rounded-lg border border-rose-200 bg-rose-50 p-2.5 font-mono text-[11px] text-rose-700">
                        {activeSandbox.stderr}
                      </pre>
                    )}
                  </div>
                )}
              </div>
              )}
            </div>

            {/* Right: AI Review Panel */}
            <div className="lg:col-span-5">
              <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                <div className="mb-4 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Scale className="h-5 w-5 text-indigo-600" />
                    <h3 className="text-sm font-bold text-slate-900">AI Review Panel</h3>
                  </div>
                  {evaluationResult && (
                    <span
                      className={`rounded-full px-3 py-1 text-xs font-bold ${
                        evaluationResult.meta_supervisor.decision === 'PASS'
                          ? 'bg-emerald-100 text-emerald-800'
                          : 'bg-rose-100 text-rose-800'
                      }`}
                    >
                      {evaluationResult.meta_supervisor.decision === 'PASS' ? 'PASSED' : 'NEEDS PRACTICE'} ·{' '}
                      {evaluationResult.meta_supervisor.consensus_score}%
                    </span>
                  )}
                </div>

                {!evaluationResult ? (
                  <div className="rounded-2xl border-2 border-dashed border-slate-200 bg-slate-50 p-8 text-center">
                    <Bot className="mx-auto h-9 w-9 text-indigo-500" />
                    <p className="mt-3 text-sm font-bold text-slate-800">
                      Write your code &amp; click Submit Assessment
                    </p>
                    <p className="mt-1.5 text-xs text-slate-500">
                      Or click <strong>Demo: Strong Answer</strong> / <strong>Demo: Weak Answer</strong> above to test scoring.
                    </p>
                  </div>
                ) : (
                  <div className="space-y-4">
                    {evaluationResult.debate_rounds.map((round) => (
                      <div
                        key={round.round_number}
                        className="space-y-3 rounded-2xl border border-slate-200 bg-slate-50/70 p-4"
                      >
                        <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                          Round {round.round_number}
                        </div>

                        <div className="rounded-xl border border-sky-200 bg-sky-50 p-3">
                          <div className="flex items-center justify-between text-xs font-bold text-sky-900">
                            <span className="flex items-center gap-1.5">
                              <Bot className="h-3.5 w-3.5 text-sky-600" />
                              Interviewer
                            </span>
                            <span>{round.interviewer_score}%</span>
                          </div>
                          <p className="mt-1 text-xs leading-relaxed text-slate-700">
                            {round.interviewer_claim}
                          </p>
                        </div>

                        <div className="rounded-xl border border-amber-200 bg-amber-50 p-3">
                          <div className="flex items-center justify-between text-xs font-bold text-amber-900">
                            <span className="flex items-center gap-1.5">
                              <ShieldAlert className="h-3.5 w-3.5 text-amber-600" />
                              Strict Reviewer
                            </span>
                            <span>{round.critic_score}%</span>
                          </div>
                          <p className="mt-1 text-xs leading-relaxed text-slate-700">
                            {round.critic_challenge}
                          </p>
                          {round.critic_flags?.length > 0 && (
                            <ul className="mt-2 list-disc space-y-0.5 pl-4 text-[11px] text-amber-900">
                              {round.critic_flags.map((flag, i) => (
                                <li key={i}>{flag}</li>
                              ))}
                            </ul>
                          )}
                        </div>
                      </div>
                    ))}

                    <div
                      className={`rounded-2xl border p-4 ${
                        evaluationResult.meta_supervisor.decision === 'PASS'
                          ? 'border-emerald-200 bg-emerald-50'
                          : 'border-rose-200 bg-rose-50'
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-bold uppercase tracking-wider text-slate-800">
                          Final Score
                        </span>
                        <span className="text-xl font-extrabold text-slate-900">
                          {evaluationResult.meta_supervisor.consensus_score}%
                        </span>
                      </div>
                      <p className="mt-1.5 text-xs leading-relaxed text-slate-700">
                        {evaluationResult.meta_supervisor.rationale}
                      </p>
                      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-black/10 pt-3">
                        <span className="text-xs text-slate-700">
                          Overall Readiness: <strong>{evaluationResult.bkt_update.acps_score}%</strong>
                        </span>

                        {evaluationResult.meta_supervisor.remediation_triggered ? (
                          <button
                            onClick={() => onRemediateToElai(evaluationResult.skill_topic)}
                            className="inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-500"
                          >
                            <ArrowLeft className="h-3.5 w-3.5" />
                            Review Study Guide
                          </button>
                        ) : (
                          <button
                            onClick={onGoToDashboard}
                            className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500"
                          >
                            View Readiness Report
                            <ArrowRight className="h-3.5 w-3.5" />
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

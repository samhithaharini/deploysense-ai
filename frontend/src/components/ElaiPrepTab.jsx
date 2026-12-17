import React, { useState } from 'react';
import {
  BookOpen,
  Layers,
  Code2,
  RotateCw,
  Play,
  Sparkles,
  AlertTriangle,
  ArrowRight,
  Check,
  RefreshCw,
} from 'lucide-react';

const LEVEL_BADGE_STYLE = {
  Introduction: 'bg-purple-100 text-purple-800 border border-purple-200',
  Beginner: 'bg-amber-100 text-amber-800 border border-amber-200',
  Intermediate: 'bg-sky-100 text-sky-800 border border-sky-200',
  Advanced: 'bg-emerald-100 text-emerald-800 border border-emerald-200',
};

export default function ElaiPrepTab({
  selectedAccount,
  capsule,
  loading,
  targetSkill,
  onSelectTargetSkill,
  onGenerateCapsule,
  onStartInterviewFromKata,
  onStartMcqQuiz,
  onGoToStep1,
}) {
  const [flippedIds, setFlippedIds] = useState({});
  const [masteredIds, setMasteredIds] = useState({});
  const skills = selectedAccount?.skill_rubric?.map((r) => r.skill) || [];

  function toggleCard(id) {
    setFlippedIds((prev) => ({ ...prev, [id]: !prev[id] }));
  }

  function markMastered(e, id, mastered) {
    e.stopPropagation();
    setMasteredIds((prev) => ({ ...prev, [id]: mastered }));
    setFlippedIds((prev) => ({ ...prev, [id]: false }));
  }

  if (!selectedAccount || skills.length === 0) {
    return (
      <div className="rounded-2xl border-2 border-dashed border-slate-200 bg-white p-12 text-center">
        <BookOpen className="mx-auto h-10 w-10 text-indigo-500" />
        <h3 className="mt-3 text-base font-bold text-slate-900">Add a Job Description first</h3>
        <p className="mt-1 text-xs text-slate-500">
          Go to Step 1 and upload a JD or type required skills to unlock personalized study guides.
        </p>
        <button
          onClick={onGoToStep1}
          className="mt-5 inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-semibold text-white hover:bg-indigo-500"
        >
          Go to Step 1
          <ArrowRight className="h-4 w-4" />
        </button>
      </div>
    );
  }

  const flashcards = capsule?.flashcards || [];
  const masteredCount = flashcards.filter((f) => masteredIds[f.id]).length;
  const concepts = capsule?.concepts?.length
    ? capsule.concepts
    : capsule?.summary_notes
    ? [{ title: 'Key Concepts', explanation: capsule.summary_notes, code_example: '' }]
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div>
          <h2 className="text-base font-bold text-slate-900">
            Personalized Study Guide &amp; Interactive Flashcards
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            0% starts with Introduction; 75%+ jumps straight to Advanced internals.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={targetSkill || skills[0]}
            onChange={(e) => onSelectTargetSkill(e.target.value)}
            className="rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-800"
          >
            {skills.map((sk) => (
              <option key={sk} value={sk}>
                {sk}
              </option>
            ))}
          </select>
          <button
            onClick={() => {
              setFlippedIds({});
              setMasteredIds({});
              onGenerateCapsule(targetSkill || skills[0]);
            }}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-500 disabled:opacity-50"
          >
            <Sparkles className="h-4 w-4" />
            {loading ? 'Generating...' : 'Load Study Guide'}
          </button>
        </div>
      </div>

      {!capsule ? (
        <div className="rounded-2xl border-2 border-dashed border-slate-200 bg-white p-12 text-center">
          <BookOpen className="mx-auto h-10 w-10 text-indigo-500" />
          <h3 className="mt-3 text-base font-bold text-slate-900">
            Ready to study {targetSkill || skills[0]}?
          </h3>
          <p className="mt-1 text-xs text-slate-500">
            Generate level-adapted concepts, 6+ interactive flashcards, and a hands-on coding task.
          </p>
          <button
            onClick={() => onGenerateCapsule(targetSkill || skills[0])}
            disabled={loading}
            className="mt-5 inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-semibold text-white hover:bg-indigo-500"
          >
            <Sparkles className="h-4 w-4" />
            Generate Study Guide
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-7">
            {/* Concepts & Code Examples */}
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2 text-base font-bold text-slate-900">
                    <BookOpen className="h-5 w-5 text-indigo-600" />
                    {capsule.target_skill} — AI Tutor ({concepts.length} Lessons)
                  </div>
                  {capsule.focus_module && (
                    <div className="mt-1 text-xs font-semibold text-indigo-700">
                      Module: {capsule.focus_module}
                    </div>
                  )}
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`rounded-full px-3 py-1 text-xs font-bold ${
                      LEVEL_BADGE_STYLE[capsule.user_level_label] || LEVEL_BADGE_STYLE.Introduction
                    }`}
                  >
                    {capsule.user_level_label} ({capsule.user_level_score}% → {capsule.target_level_score}%)
                  </span>
                  <span
                    className={`rounded-full px-2.5 py-1 text-[11px] font-bold ${
                      capsule.generation_source === 'gemini' || capsule.generation_source === 'openai'
                        ? 'bg-emerald-100 text-emerald-800'
                        : 'bg-slate-100 text-slate-600'
                    }`}
                  >
                    {capsule.generation_source === 'gemini'
                      ? 'Generated by Gemini'
                      : capsule.generation_source === 'openai'
                      ? 'Generated by OpenAI'
                      : 'Local Curriculum'}
                  </span>
                </div>
              </div>

              <div className="space-y-4">
                {concepts.map((concept, idx) => (
                  <div key={idx} className="rounded-2xl border border-slate-200 bg-slate-50/80 p-4">
                    <h4 className="text-sm font-bold text-slate-900">{concept.title}</h4>
                    <p className="mt-1.5 text-xs leading-relaxed text-slate-700">{concept.explanation}</p>
                    {concept.code_example && (
                      <pre className="mt-3 overflow-x-auto rounded-xl bg-slate-900 p-3.5 font-mono text-xs leading-relaxed text-emerald-300">
                        {concept.code_example}
                      </pre>
                    )}
                  </div>
                ))}
              </div>

              {capsule.key_pitfalls?.length > 0 && (
                <div className="mt-5 rounded-xl border border-amber-200 bg-amber-50 p-4">
                  <div className="mb-2 flex items-center gap-2 text-xs font-bold text-amber-900">
                    <AlertTriangle className="h-4 w-4 text-amber-600" />
                    Watch Out For
                  </div>
                  <ul className="list-disc space-y-1 pl-5 text-xs text-amber-900/90">
                    {capsule.key_pitfalls.map((p, idx) => (
                      <li key={idx}>{p}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>

            {/* 6+ Interactive Flashcards with Mastery Tracking */}
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-base font-bold text-slate-900">
                  <Layers className="h-5 w-5 text-emerald-600" />
                  Interactive Flashcards ({flashcards.length} Cards)
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-xs font-bold text-emerald-700">
                    {masteredCount} / {flashcards.length} Mastered
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      setFlippedIds({});
                      setMasteredIds({});
                    }}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2 py-1 text-[11px] font-semibold text-slate-600 hover:bg-slate-50"
                  >
                    <RefreshCw className="h-3 w-3" />
                    Reset
                  </button>
                </div>
              </div>

              <div className="mb-4 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full rounded-full bg-emerald-500 transition-all"
                  style={{ width: `${flashcards.length ? (masteredCount / flashcards.length) * 100 : 0}%` }}
                />
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {flashcards.map((fc) => {
                  const flipped = !!flippedIds[fc.id];
                  const isMastered = !!masteredIds[fc.id];
                  return (
                    <div
                      key={fc.id}
                      onClick={() => toggleCard(fc.id)}
                      role="button"
                      tabIndex={0}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' || e.key === ' ') toggleCard(fc.id);
                      }}
                      className={`flex min-h-[160px] cursor-pointer flex-col justify-between rounded-2xl border p-4 text-left transition ${
                        isMastered
                          ? 'border-emerald-400 bg-emerald-50/70'
                          : flipped
                          ? 'border-indigo-300 bg-indigo-50/50'
                          : 'border-slate-200 bg-slate-50 hover:border-indigo-300'
                      }`}
                    >
                      <div className="flex w-full items-center justify-between text-[11px] font-bold uppercase tracking-wider">
                        <span className={isMastered ? 'text-emerald-700' : flipped ? 'text-indigo-700' : 'text-slate-600'}>
                          {isMastered ? '✓ Mastered' : flipped ? 'Answer' : `${fc.difficulty}`}
                        </span>
                        <RotateCw className="h-3.5 w-3.5 text-slate-400" />
                      </div>
                      <p className="mt-2 text-xs leading-relaxed text-slate-800">
                        {flipped ? fc.back : fc.front}
                      </p>

                      {flipped ? (
                        <div className="mt-3 flex gap-2">
                          <button
                            type="button"
                            onClick={(e) => markMastered(e, fc.id, true)}
                            className="inline-flex flex-1 items-center justify-center gap-1 rounded-lg bg-emerald-600 py-1.5 text-[11px] font-semibold text-white hover:bg-emerald-500"
                          >
                            <Check className="h-3 w-3" />
                            Got It
                          </button>
                          <button
                            type="button"
                            onClick={(e) => markMastered(e, fc.id, false)}
                            className="flex-1 rounded-lg border border-slate-300 bg-white py-1.5 text-[11px] font-semibold text-slate-700 hover:bg-slate-100"
                          >
                            Review Again
                          </button>
                        </div>
                      ) : (
                        <span className="mt-3 text-[11px] font-medium text-slate-400">
                          Click to flip &amp; test yourself
                        </span>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          </div>

          <div className="lg:col-span-5">
            <div className="sticky top-24 rounded-2xl border border-indigo-200 bg-white p-6 shadow-sm">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-base font-bold text-slate-900">
                  <Code2 className="h-5 w-5 text-indigo-600" />
                  {capsule.coding_kata.language === 'non_coding'
                    ? 'End-of-Lesson Scenario Check'
                    : capsule.coding_kata.language === 'git'
                    ? 'End-of-Lesson Git CLI Check'
                    : 'End-of-Lesson Coding Check'}
                </div>
                <span className="rounded-lg bg-slate-100 px-2.5 py-1 font-mono text-xs font-semibold text-slate-700">
                  {{
                    python: 'Python 3',
                    javascript: 'JavaScript',
                    java: 'Java 22',
                    git: 'Git & GitHub CLI',
                    sql: 'SQL (SQLite)',
                    non_coding: 'No Coding Required',
                  }[capsule.coding_kata.language] || capsule.coding_kata.language}
                </span>
              </div>

              <h3 className="mt-4 text-sm font-bold text-indigo-700">{capsule.coding_kata.title}</h3>
              <p className="mt-2 whitespace-pre-wrap text-xs leading-relaxed text-slate-600">
                {capsule.coding_kata.prompt}
              </p>

              <div className="mt-4">
                <div className="mb-1.5 text-xs font-semibold text-slate-700">Concepts Tested</div>
                <div className="flex flex-wrap gap-1.5">
                  {capsule.coding_kata.expected_concepts.map((c) => (
                    <span
                      key={c}
                      className="rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-medium text-slate-700"
                    >
                      {c}
                    </span>
                  ))}
                </div>
              </div>

              <button
                onClick={() => onStartInterviewFromKata(capsule)}
                className="mt-6 flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 px-4 py-3 text-xs font-semibold text-white shadow-sm hover:bg-emerald-500"
              >
                <Play className="h-4 w-4" />
                {capsule.coding_kata.language === 'non_coding'
                  ? 'Start Proctored Scenario Assessment'
                  : capsule.coding_kata.language === 'git'
                  ? 'Start Proctored Git Assessment'
                  : 'Start Proctored Coding Assessment'}
              </button>

              <button
                onClick={() => onStartMcqQuiz(capsule.target_skill)}
                className="mt-2.5 flex w-full items-center justify-center gap-2 rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
              >
                <Sparkles className="h-4 w-4" />
                Take 5–10 MCQ Assessment Instead
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

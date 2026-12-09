import React, { useEffect, useState } from 'react';
import {
  CalendarDays,
  Clock,
  CheckCircle2,
  BookOpen,
  ShieldAlert,
  Play,
  Sparkles,
  Trash2,
  ArrowRight,
} from 'lucide-react';
import { api } from '../api';

export default function ScheduleTab({
  selectedAccount,
  onGoToStep1,
  onOpenStudyGuide,
  onStartProctoredAssessment,
  onScheduleChanged,
}) {
  const [schedule, setSchedule] = useState(null);
  const [daysCount, setDaysCount] = useState(20);
  const [targetDate, setTargetDate] = useState(() => {
    const d = new Date();
    d.setDate(d.getDate() + 19);
    return d.toISOString().slice(0, 10);
  });
  const [dailyMinutes, setDailyMinutes] = useState(60);
  const [loadingSched, setLoadingSched] = useState(false);

  const [slotDate, setSlotDate] = useState('');
  const [availableData, setAvailableData] = useState({ date: '', upcoming_dates: [], slots: [] });
  const [mySlots, setMySlots] = useState([]);
  const [panelType, setPanelType] = useState('Internal Technical Panel');
  const [bookingBusy, setBookingBusy] = useState(false);
  const [error, setError] = useState('');
  const [slotWarning, setSlotWarning] = useState('');
  const [statusMsg, setStatusMsg] = useState('');

  async function loadAll() {
    try {
      const [sched, slotsAvail, booked] = await Promise.all([
        api.getMySchedule(),
        api.getAvailableSlots(slotDate || undefined),
        api.getMySlots(),
      ]);
      setSchedule(sched);
      setAvailableData(slotsAvail);
      if (!slotDate && slotsAvail.date) setSlotDate(slotsAvail.date);
      setMySlots(booked || []);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    loadAll();
  }, []);

  async function handleDateChange(newDate) {
    setSlotDate(newDate);
    try {
      const res = await api.getAvailableSlots(newDate);
      setAvailableData(res);
    } catch (err) {
      setError(err.message);
    }
  }

  function handleDaysInput(val) {
    const num = Math.max(1, Math.min(90, Number(val) || 1));
    setDaysCount(num);
    const d = new Date();
    d.setDate(d.getDate() + num - 1);
    setTargetDate(d.toISOString().slice(0, 10));
  }

  function handleTargetDateInput(dateVal) {
    setTargetDate(dateVal);
    if (!dateVal) return;
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const target = new Date(`${dateVal}T00:00:00`);
    const diffDays = Math.round((target - today) / (1000 * 60 * 60 * 24)) + 1;
    if (diffDays >= 1 && diffDays <= 90) {
      setDaysCount(diffDays);
    }
  }

  async function handleGenerateSchedule() {
    if (!selectedAccount) return;
    setLoadingSched(true);
    setError('');
    setStatusMsg('');
    try {
      const res = await api.generateSchedule({
        account_id: selectedAccount.account_id,
        days: Math.max(1, Math.min(90, Number(daysCount) || 20)),
        daily_minutes: Math.max(15, Math.min(300, Number(dailyMinutes) || 60)),
        target_interview_date: targetDate || null,
      });
      setSchedule(res);
      setStatusMsg(`Generated your ${res.total_days}-day study roadmap starting ${res.start_date}.`);
      if (onScheduleChanged) onScheduleChanged();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingSched(false);
    }
  }

  async function handleMarkDayRead(dayNum) {
    try {
      const updated = await api.completeScheduleDay(dayNum);
      setSchedule(updated);
      if (onScheduleChanged) onScheduleChanged();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleBookSlot(timeStr) {
    if (!selectedAccount) return;
    setBookingBusy(true);
    setError('');
    setStatusMsg('');
    try {
      await api.bookSlot({
        account_id: selectedAccount.account_id,
        slot_date: slotDate || availableData.date,
        slot_time: timeStr,
        panel_type: panelType,
      });
      const booked = await api.getMySlots();
      setMySlots(booked);
      const avail = await api.getAvailableSlots(slotDate || availableData.date);
      setAvailableData(avail);
      setStatusMsg(`Internal interview slot booked for ${slotDate || availableData.date} at ${timeStr}.`);
      if (onScheduleChanged) onScheduleChanged();
    } catch (err) {
      setError(err.message);
    } finally {
      setBookingBusy(false);
    }
  }

  async function handleLaunchBookedSlot(slot) {
    setSlotWarning('');
    setError('');
    try {
      await api.launchSlot(slot.slot_id);
      onStartProctoredAssessment(
        selectedAccount.skill_rubric?.[0]?.skill || 'Python',
        todayItem?.day_number || null
      );
    } catch (err) {
      setSlotWarning(err.message);
    }
  }
  async function handleCancelSlot(slotId) {
    try {
      await api.cancelSlot(slotId);
      const [booked, avail] = await Promise.all([
        api.getMySlots(),
        api.getAvailableSlots(slotDate || availableData.date),
      ]);
      setMySlots(booked);
      setAvailableData(avail);
      if (onScheduleChanged) onScheduleChanged();
    } catch (err) {
      setError(err.message);
    }
  }

  if (!selectedAccount) {
    return (
      <div className="rounded-2xl border-2 border-dashed border-slate-200 bg-white p-12 text-center">
        <CalendarDays className="mx-auto h-10 w-10 text-indigo-500" />
        <h3 className="mt-3 text-base font-bold text-slate-900">
          Add a Target Job Description first
        </h3>
        <p className="mt-1 text-xs text-slate-500">
          We build your 20-day internal hiring schedule &amp; interview slots around your team&apos;s JD requirements.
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

  const todayItem = schedule?.plan?.find((d) => d.day_number === schedule.today_day_number) || schedule?.plan?.[0];

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-700">
          {error}
        </div>
      )}
      {slotWarning && (
        <div className="flex items-center gap-2 rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-xs font-semibold text-amber-900">
          <Clock className="h-4 w-4 shrink-0 text-amber-600" />
          <span>{slotWarning}</span>
        </div>
      )}
      {statusMsg && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-800">
          {statusMsg}
        </div>
      )}

      {/* Header & Dynamic User-Input Plan Generator */}
      <div className="flex flex-wrap items-end justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div>
          <h2 className="text-base font-bold text-slate-900">
            Custom Study Plan &amp; Interview Slot Booking
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Enter how many days remain until your interview (or pick the exact date) for <strong>{selectedAccount.account_name}</strong>.
          </p>
        </div>

        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label className="block text-[11px] font-semibold text-slate-600">Days Until Interview</label>
            <input
              type="number"
              min="1"
              max="90"
              value={daysCount}
              onChange={(e) => handleDaysInput(e.target.value)}
              className="mt-1 w-28 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-800"
            />
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-600">Interview Date</label>
            <input
              type="date"
              value={targetDate}
              min={new Date().toISOString().slice(0, 10)}
              onChange={(e) => handleTargetDateInput(e.target.value)}
              className="mt-1 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-800"
            />
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-600">Min / Day</label>
            <input
              type="number"
              min="15"
              max="300"
              step="5"
              value={dailyMinutes}
              onChange={(e) => setDailyMinutes(e.target.value)}
              className="mt-1 w-24 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-800"
            />
          </div>
          <button
            onClick={handleGenerateSchedule}
            disabled={loadingSched}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-500 disabled:opacity-50"
          >
            <Sparkles className="h-4 w-4" />
            {loadingSched ? 'Building...' : schedule ? 'Update Plan' : `Create ${daysCount}-Day Plan`}
          </button>
        </div>
      </div>

      {/* Main Grid: Left = Today & 20-Day Roadmap, Right = Slot Booking */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left: 20-Day Schedule */}
        <div className="space-y-6 lg:col-span-7">
          {!schedule ? (
            <div className="rounded-2xl border-2 border-dashed border-slate-200 bg-white p-10 text-center">
              <CalendarDays className="mx-auto h-9 w-9 text-indigo-500" />
              <p className="mt-3 text-sm font-bold text-slate-800">
                No study schedule generated yet
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Click &ldquo;Create 20-Day Plan&rdquo; above to map real calendar dates and daily courses up to your internal interview.
              </p>
            </div>
          ) : (
            <>
              {/* Today's Course & End-of-Day Proctored Assessment */}
              {todayItem && (
                <div className="rounded-2xl border border-indigo-200 bg-gradient-to-br from-indigo-50/70 to-white p-6 shadow-sm">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="rounded-full bg-indigo-600 px-3 py-1 text-[11px] font-bold text-white">
                      Today · Day {todayItem.day_number} ({todayItem.weekday}, {todayItem.date})
                    </span>
                    <span className="text-xs font-bold text-indigo-800">
                      {schedule.days_remaining} day(s) until target date ({schedule.target_interview_date})
                    </span>
                  </div>

                  <h3 className="mt-3 text-base font-bold text-slate-900">{todayItem.course_title}</h3>
                  <p className="mt-1 text-xs text-slate-600">
                    Topic: <strong>{todayItem.skill_topic}</strong> · Level: <strong>{todayItem.level_tier}</strong> · {todayItem.daily_minutes} mins
                  </p>

                  <div className="mt-4 space-y-2">
                    {todayItem.modules.map((m, idx) => {
                      const isAssessmentMod =
                        m.title.toLowerCase().includes('mock check') ||
                        m.title.toLowerCase().includes('assessment');
                      return (
                        <button
                          type="button"
                          key={idx}
                          onClick={() =>
                            isAssessmentMod
                              ? onStartProctoredAssessment(todayItem.skill_topic, todayItem.day_number)
                              : onOpenStudyGuide(todayItem.skill_topic, m.title)
                          }
                          className="flex w-full items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-left text-xs transition hover:border-indigo-400 hover:bg-indigo-50/40"
                        >
                          <div>
                            <div className="font-bold text-slate-800">{m.title}</div>
                            <div className="text-[11px] text-slate-500">{m.objective}</div>
                          </div>
                          <div className="flex shrink-0 items-center gap-2">
                            <span className="font-semibold text-indigo-700">{m.duration_minutes}m</span>
                            <ArrowRight className="h-3.5 w-3.5 text-indigo-500" />
                          </div>
                        </button>
                      );
                    })}
                  </div>

                  <div className="mt-5 flex flex-wrap gap-2.5">
                    <button
                      onClick={() => onOpenStudyGuide(todayItem.skill_topic)}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-white px-4 py-2 text-xs font-semibold text-indigo-700 hover:bg-indigo-50"
                    >
                      <BookOpen className="h-3.5 w-3.5" />
                      Read Today&apos;s Course
                    </button>
                    {!todayItem.reading_completed && (
                      <button
                        onClick={() => handleMarkDayRead(todayItem.day_number)}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                        Mark Reading Done
                      </button>
                    )}
                    <button
                      onClick={() => onStartProctoredAssessment(todayItem.skill_topic, todayItem.day_number)}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-emerald-500"
                    >
                      <ShieldAlert className="h-3.5 w-3.5" />
                      Take End-of-Day Proctored Check
                    </button>
                  </div>
                </div>
              )}

              {/* Full 20-Day Calendar List */}
              <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                <div className="mb-4 flex items-center justify-between">
                  <h3 className="text-sm font-bold text-slate-900">
                    Full {schedule.total_days}-Day Study Roadmap
                  </h3>
                  <span className="text-xs font-semibold text-indigo-700">
                    {schedule.completed_days} / {schedule.total_days} completed
                  </span>
                </div>

                <div className="max-h-96 space-y-2.5 overflow-y-auto pr-1">
                  {schedule.plan.map((day) => (
                    <div
                      key={day.day_number}
                      className={`flex flex-wrap items-center justify-between gap-3 rounded-xl border p-3.5 text-xs ${
                        day.status === 'today'
                          ? 'border-indigo-300 bg-indigo-50/50'
                          : day.status === 'completed'
                          ? 'border-emerald-200 bg-emerald-50/40'
                          : 'border-slate-200 bg-slate-50/50'
                      }`}
                    >
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-bold text-slate-900">
                            Day {day.day_number} · {day.weekday}, {day.date}
                          </span>
                          <span className="rounded-full bg-white px-2 py-0.5 text-[10px] font-bold text-slate-700 border border-slate-200">
                            {day.level_tier}
                          </span>
                        </div>
                        <div className="mt-0.5 text-slate-600">{day.course_title}</div>
                      </div>

                      <div className="flex items-center gap-2">
                        {day.assessment_completed ? (
                          <span className="rounded-full bg-emerald-100 px-2.5 py-1 text-[11px] font-bold text-emerald-800">
                            Scored {day.assessment_score}%
                          </span>
                        ) : (
                          <button
                            onClick={() => onStartProctoredAssessment(day.skill_topic, day.day_number)}
                            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-50"
                          >
                            <Play className="h-3 w-3" />
                            Assess
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>

        {/* Right: Internal Interview Slot Booking */}
        <div className="space-y-6 lg:col-span-5">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
              <Clock className="h-5 w-5 text-indigo-600" />
              Book Your Internal Interview Slot
            </div>
            <p className="mt-1 text-xs text-slate-500">
              Select a real date &amp; time slot to schedule your proctored internal hiring interview.
            </p>

            <div className="mt-4 space-y-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700">Interview Date</label>
                <select
                  value={slotDate}
                  onChange={(e) => handleDateChange(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-800"
                >
                  {(availableData.upcoming_dates || []).map((dt) => (
                    <option key={dt} value={dt}>
                      {dt}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700">Panel Type</label>
                <select
                  value={panelType}
                  onChange={(e) => setPanelType(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-800"
                >
                  <option value="Internal Technical Panel">Internal Technical Panel</option>
                  <option value="Final Hiring Manager Panel">Final Hiring Manager Panel</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700">Available Time Slots</label>
                <div className="mt-2 grid grid-cols-2 gap-2">
                  {(availableData.slots || []).map((s) => (
                    <button
                      key={s.time}
                      type="button"
                      disabled={!s.available || bookingBusy}
                      onClick={() => handleBookSlot(s.time)}
                      className={`rounded-xl border px-3 py-2 text-xs font-semibold transition ${
                        s.available
                          ? 'border-indigo-200 bg-indigo-50/50 text-indigo-800 hover:bg-indigo-600 hover:text-white'
                          : 'cursor-not-allowed border-slate-200 bg-slate-100 text-slate-400'
                      }`}
                    >
                      {s.time}
                      <span className="block text-[10px] font-normal">
                        {s.available ? 'Click to Book' : s.reason}
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>

          {/* Confirmed Bookings */}
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h3 className="text-sm font-bold text-slate-900">Your Booked Interview Slots</h3>
            {mySlots.length === 0 ? (
              <p className="mt-2 text-xs text-slate-500">No interview slot booked yet.</p>
            ) : (
              <div className="mt-3 space-y-2.5">
                {mySlots.map((sl) => (
                  <div
                    key={sl.slot_id}
                    className="rounded-xl border border-emerald-200 bg-emerald-50/60 p-3.5 text-xs"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="font-bold text-emerald-950">
                          {sl.slot_date} at {sl.slot_time}
                        </div>
                        <div className="text-[11px] text-emerald-800">{sl.panel_type}</div>
                        {sl.time_left_label && (
                          <div className="mt-1 inline-flex items-center gap-1 rounded-full bg-white px-2 py-0.5 text-[10px] font-bold text-amber-700 border border-amber-200">
                            <Clock className="h-3 w-3" />
                            {sl.time_left_label}
                          </div>
                        )}
                      </div>
                      <button
                        onClick={() => handleCancelSlot(sl.slot_id)}
                        className="rounded-lg p-1 text-slate-500 hover:bg-rose-100 hover:text-rose-700"
                        title="Cancel slot"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                    <button
                      onClick={() => handleLaunchBookedSlot(sl)}
                      className={`mt-3 flex w-full items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-semibold text-white transition ${
                        sl.can_launch
                          ? 'bg-emerald-600 hover:bg-emerald-500'
                          : 'bg-emerald-600/85 hover:bg-emerald-600'
                      }`}
                    >
                      <ShieldAlert className="h-3.5 w-3.5" />
                      {sl.can_launch ? 'Launch Proctored Internal Interview' : `Launch Proctored Interview (${sl.time_left_label || 'Check Time'})`}
                    </button>
                    {slotWarning && (
                      <div className="mt-2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-[11px] font-semibold text-amber-900">
                        {slotWarning}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

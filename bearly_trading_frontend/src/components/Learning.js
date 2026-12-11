import React, { useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, ArrowRight, BookOpen, Check, Clock3 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { getApiErrorMessage, learning } from '../services/api';

const moduleKey = (module) => String(module.id ?? module.slug ?? module.title);
const lessonKey = (lesson, module, index) =>
  String(lesson.id ?? lesson.slug ?? `${moduleKey(module)}-${index + 1}`);

const Learning = () => {
  const { moduleId } = useParams();
  const { user } = useAuth();
  const userId = user?.id ?? user?.user_id;
  const [modules, setModules] = useState([]);
  const [completedLessons, setCompletedLessons] = useState([]);
  const [moduleProgress, setModuleProgress] = useState([]);
  const [loading, setLoading] = useState(true);
  const [progressLoading, setProgressLoading] = useState(false);
  const [error, setError] = useState('');
  const [progressError, setProgressError] = useState('');
  const [notice, setNotice] = useState('');
  const [savingLesson, setSavingLesson] = useState('');

  useEffect(() => {
    let active = true;
    const fetchModules = async () => {
      try {
        const response = await learning.getModules();
        if (active) {
          setModules(Array.isArray(response.data) ? response.data : response.data?.modules || []);
          setError('');
        }
      } catch (requestError) {
        if (active) {
          setError(getApiErrorMessage(requestError, 'Unable to load learning modules.'));
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };
    fetchModules();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    if (!userId) return () => { active = false; };

    const fetchProgress = async () => {
      setProgressLoading(true);
      try {
        const response = await learning.getProgress(userId);
        if (active) {
          const records = normalizeProgress(response.data);
          setModuleProgress(records);
          setCompletedLessons(records.flatMap((record) => record.completed_lesson_ids || []));
          setProgressError('');
        }
      } catch (requestError) {
        if (active) {
          setProgressError(getApiErrorMessage(requestError, 'Unable to load learning progress.'));
        }
      } finally {
        if (active) {
          setProgressLoading(false);
        }
      }
    };
    fetchProgress();
    return () => {
      active = false;
    };
  }, [userId]);

  const selectedModule = useMemo(
    () => modules.find((item) => moduleKey(item) === String(moduleId)),
    [moduleId, modules],
  );
  const selectedLessons = selectedModule?.lessons || [];
  const selectedCompleted = selectedLessons.filter((lesson, index) =>
    completedLessons.includes(lessonKey(lesson, selectedModule, index)),
  ).length;

  const markLessonComplete = async (lesson, index) => {
    const id = lessonKey(lesson, selectedModule, index);
    if (!userId || completedLessons.includes(id)) return;
    setSavingLesson(id);
    setNotice('');
    setProgressError('');
    try {
      const response = await learning.completeLesson(userId, id);
      setCompletedLessons((current) => [...new Set([...current, id])]);
      try {
        const progressResponse = await learning.getProgress(userId);
        const records = normalizeProgress(progressResponse.data);
        setModuleProgress(records);
        setCompletedLessons(records.flatMap((record) => record.completed_lesson_ids || []));
      } catch (refreshError) {
        setProgressError(getApiErrorMessage(refreshError, 'Lesson saved, but updated progress could not be loaded.'));
      }
      const unlocked = response.data?.unlocked_achievements || response.data?.new_achievements || [];
      setNotice(
        unlocked.length
          ? `Lesson completed. Achievement unlocked: ${unlocked.map((item) => item.name || item.title).join(', ')}`
          : 'Lesson completion saved.',
      );
    } catch (requestError) {
      setProgressError(getApiErrorMessage(requestError, 'Unable to save lesson progress.'));
    } finally {
      setSavingLesson('');
    }
  };

  const renderContent = (content) => {
    if (Array.isArray(content)) {
      return content.map((paragraph, index) => <p key={index}>{paragraph}</p>);
    }
    return String(content || '').split(/\n{2,}/).filter(Boolean).map((paragraph, index) => (
      <p key={index}>{paragraph}</p>
    ));
  };
  const selectedProgress = moduleProgress.find(
    (record) => String(record.module_id) === String(moduleId),
  );
  const selectedAvailable = selectedProgress?.available !== false;

  return (
    <div className="space-y-6">
      {moduleId ? (
        <Link to="/learning" className="inline-flex items-center gap-2 text-sm text-muted transition hover:text-gold-light">
          <ArrowLeft size={16} />
          All modules
        </Link>
      ) : null}

      <section>
        <p className="text-sm font-medium text-gold">Market education</p>
        <h2 className="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">
          {moduleId ? selectedModule?.title || 'Learning module' : 'Learning centre'}
        </h2>
        <p className="mt-2 text-sm text-muted">
          {moduleId
            ? selectedModule?.description || 'Explore the lessons in this module.'
            : 'Structured lessons from foundational market knowledge to advanced analysis.'}
        </p>
      </section>

      {error && (
        <div role="alert" className="rounded-lg border border-negative/40 bg-negative/10 px-4 py-3 text-sm text-ink">
          {error}
        </div>
      )}
      {progressError && (
        <div role="alert" className="rounded-lg border border-negative/40 bg-negative/10 px-4 py-3 text-sm text-ink">
          Progress could not be saved or loaded: {progressError}
        </div>
      )}
      {notice && (
        <div role="status" className="rounded-lg border border-positive/40 bg-positive/10 px-4 py-3 text-sm text-ink">
          {notice}
        </div>
      )}

      {loading ? (
        <div className="rounded-xl border border-line bg-panel p-8 text-center text-sm text-muted">
          Loading learning modules…
        </div>
      ) : moduleId ? (
        selectedModule && !selectedAvailable ? (
          <div className="rounded-xl border border-line bg-panel p-8 text-center shadow-panel">
            <p className="font-semibold">Module locked</p>
            <p className="mt-2 text-sm text-muted">
              Complete the previous module to unlock this learning content.
            </p>
          </div>
        ) : selectedModule ? (
          <section className="space-y-4">
            <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
              <span className="rounded-full border border-line bg-midnight px-2.5 py-1">
                {selectedModule.difficulty || 'Difficulty not specified'}
              </span>
              {selectedModule.estimated_minutes && (
                <span className="inline-flex items-center gap-1">
                  <Clock3 size={13} />
                  {selectedModule.estimated_minutes} min
                </span>
              )}
              <span>{selectedCompleted} / {selectedLessons.length} lessons complete</span>
            </div>
            {selectedLessons.map((lesson, index) => {
              const id = lessonKey(lesson, selectedModule, index);
              const isComplete = completedLessons.includes(id);
              return (
                <article key={id} className="rounded-xl border border-line bg-panel p-5 shadow-panel sm:p-6">
                  <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
                    <div className="flex gap-3">
                      <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-gold/30 bg-gold/10 text-xs font-semibold text-gold-light">
                        {index + 1}
                      </span>
                      <div>
                        <h3 className="font-semibold">{lesson.title}</h3>
                        <div className="mt-3 space-y-3 text-sm leading-6 text-muted">
                          {renderContent(lesson.content)}
                        </div>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => markLessonComplete(lesson, index)}
                      disabled={isComplete || progressLoading || savingLesson === id}
                      className={`inline-flex shrink-0 items-center justify-center gap-2 rounded-lg border px-3 py-2 text-xs font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${
                        isComplete
                          ? 'border-positive/40 bg-positive/10 text-positive'
                          : 'border-gold/50 text-gold-light hover:bg-gold/10'
                      }`}
                    >
                      {isComplete ? <Check size={15} /> : null}
                      {savingLesson === id ? 'Saving…' : isComplete ? 'Completed' : 'Mark complete'}
                    </button>
                  </div>
                </article>
              );
            })}
            {!selectedLessons.length && (
              <div className="rounded-xl border border-line bg-panel p-8 text-sm text-muted">
                No lessons are configured for this module.
              </div>
            )}
          </section>
        ) : (
          <div className="rounded-xl border border-line bg-panel p-8 text-center text-sm text-muted">
            This module could not be found.
          </div>
        )
      ) : modules.length ? (
        <section className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {modules.map((module, index) => {
            const lessons = module.lessons || [];
            const doneCount = lessons.filter((lesson, lessonIndex) =>
              completedLessons.includes(lessonKey(lesson, module, lessonIndex)),
            ).length;
            const progress = lessons.length ? Math.round((doneCount / lessons.length) * 100) : 0;
            const id = moduleKey(module);
            const progressRecord = moduleProgress.find(
              (record) => String(record.module_id) === String(module.id),
            );
            const available = progressRecord?.available !== false;
            return (
              <Link
                to={`/learning/${encodeURIComponent(id)}`}
                key={id}
                aria-disabled={!available}
                tabIndex={available ? 0 : -1}
                onClick={(event) => {
                  if (!available) event.preventDefault();
                }}
                title={available ? undefined : 'Complete the previous module to unlock this module.'}
                className="group flex min-h-56 flex-col rounded-xl border border-line bg-panel p-5 shadow-panel transition-colors hover:border-gold/50"
              >
                <div className="flex items-start justify-between gap-3">
                  <span className="flex h-10 w-10 items-center justify-center rounded-lg border border-gold/30 bg-gold/10 text-gold">
                    <BookOpen size={19} />
                  </span>
                  <span className="text-xs font-medium uppercase tracking-wide text-muted">
                    {available ? `Module ${String(index + 1).padStart(2, '0')}` : 'Locked'}
                  </span>
                </div>
                <h3 className="mt-5 text-lg font-semibold group-hover:text-gold-light">{module.title}</h3>
                <p className="mt-2 flex-1 text-sm leading-6 text-muted">{module.description}</p>
                <div className="mt-5 border-t border-line pt-4">
                  <div className="mb-2 flex items-center justify-between text-xs text-muted">
                    <span>{module.difficulty || 'Difficulty not specified'}</span>
                    <span>{lessons.length ? `${doneCount}/${lessons.length} lessons` : 'Open module'}</span>
                  </div>
                  {lessons.length > 0 && (
                    <div className="h-1.5 overflow-hidden rounded-full bg-navy">
                      <div className="h-full rounded-full bg-gold" style={{ width: `${progress}%` }} />
                    </div>
                  )}
                  <span className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-gold-light">
                    {doneCount ? 'Resume module' : 'Open module'} <ArrowRight size={14} />
                  </span>
                </div>
              </Link>
            );
          })}
        </section>
      ) : (
        <div className="rounded-xl border border-line bg-panel p-8 text-center text-sm text-muted">
          No learning modules are available.
        </div>
      )}
    </div>
  );
};

export default Learning;

const normalizeProgress = (data) =>
  Array.isArray(data)
    ? data
    : data?.modules || data?.progress || [];

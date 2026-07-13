import { ArrowDown, ArrowUp, Check, Plus, Trash2, X } from "lucide-react";
import { useEffect, useState } from "react";

import type { ResearchPlan, SubQuestion, TaskStatus } from "../types";

interface PlanPanelProps {
  plan: ResearchPlan | null;
  status: TaskStatus;
  onDecision: (approved: boolean, plan: ResearchPlan) => Promise<void>;
}

export function PlanPanel({ plan, status, onDecision }: PlanPanelProps) {
  const [draft, setDraft] = useState<ResearchPlan | null>(plan);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const editable = status === "WAITING_APPROVAL";

  useEffect(() => setDraft(plan), [plan]);

  if (!draft) {
    return <div className="content-empty">Planner 尚未生成研究计划。</div>;
  }

  const updateQuestion = (index: number, patch: Partial<SubQuestion>) => {
    setDraft((current) => {
      if (!current) return current;
      const subquestions = current.subquestions.map((item, itemIndex) =>
        itemIndex === index ? { ...item, ...patch } : item,
      );
      return { ...current, subquestions };
    });
  };

  const move = (index: number, offset: number) => {
    setDraft((current) => {
      if (!current) return current;
      const nextIndex = index + offset;
      if (nextIndex < 0 || nextIndex >= current.subquestions.length) return current;
      const subquestions = [...current.subquestions];
      [subquestions[index], subquestions[nextIndex]] = [
        subquestions[nextIndex],
        subquestions[index],
      ];
      return { ...current, subquestions };
    });
  };

  const remove = (index: number) => {
    setDraft((current) =>
      current && current.subquestions.length > 1
        ? {
            ...current,
            subquestions: current.subquestions.filter((_, itemIndex) => itemIndex !== index),
          }
        : current,
    );
  };

  const add = () => {
    setDraft((current) => {
      if (!current || current.subquestions.length >= 12) return current;
      return {
        ...current,
        subquestions: [
          ...current.subquestions,
          {
            id: `sq-custom-${Date.now()}`,
            question: "补充一个需要验证的具体问题",
            priority: 3,
            suggested_queries: [],
            source_preferences: ["OFFICIAL", "ACADEMIC"],
            completion_criteria: ["至少找到一个可追溯来源"],
          },
        ],
      };
    });
  };

  const decide = async (approved: boolean) => {
    if (!draft) return;
    setSaving(true);
    setError(null);
    try {
      await onDecision(approved, draft);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "计划操作未完成。");
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="plan-workspace">
      <div className="plan-intro">
        <div>
          <span className="panel-kicker">PLAN VERSION {draft.version}</span>
          <h2>{editable ? "确认研究路径" : "研究计划"}</h2>
        </div>
        <p>{draft.summary}</p>
      </div>

      <div className="subquestion-list">
        {draft.subquestions.map((item, index) => (
          <article className="subquestion-item" key={item.id}>
            <div className="subquestion-index">SQ-{String(index + 1).padStart(2, "0")}</div>
            <div className="subquestion-body">
              {editable ? (
                <textarea
                  aria-label={`子问题 ${index + 1}`}
                  value={item.question}
                  onChange={(event) => updateQuestion(index, { question: event.target.value })}
                  rows={2}
                />
              ) : (
                <h3>{item.question}</h3>
              )}
              <div className="subquestion-meta">
                <span>优先级</span>
                {editable ? (
                  <select
                    value={item.priority}
                    onChange={(event) =>
                      updateQuestion(index, { priority: Number(event.target.value) })
                    }
                  >
                    {[1, 2, 3, 4, 5].map((value) => (
                      <option value={value} key={value}>
                        P{value}
                      </option>
                    ))}
                  </select>
                ) : (
                  <strong>P{item.priority}</strong>
                )}
                <span>{item.source_preferences.join(" · ") || "不限来源"}</span>
              </div>
            </div>
            {editable && (
              <div className="subquestion-actions">
                <button type="button" onClick={() => move(index, -1)} aria-label="上移">
                  <ArrowUp size={14} />
                </button>
                <button type="button" onClick={() => move(index, 1)} aria-label="下移">
                  <ArrowDown size={14} />
                </button>
                <button type="button" onClick={() => remove(index)} aria-label="删除">
                  <Trash2 size={14} />
                </button>
              </div>
            )}
          </article>
        ))}
      </div>

      {editable && (
        <>
          <button className="add-question" type="button" onClick={add}>
            <Plus size={15} />
            添加子问题
          </button>
          {error && <div className="form-error">{error}</div>}
          <div className="plan-decision-bar">
            <div>
              <strong>{draft.subquestions.length}</strong>
              <span>个子问题将在批准后进入检索</span>
            </div>
            <button type="button" className="reject-button" onClick={() => void decide(false)}>
              <X size={16} />
              驳回并结束
            </button>
            <button
              type="button"
              className="approve-button"
              disabled={saving}
              onClick={() => void decide(true)}
            >
              <Check size={16} />
              {saving ? "正在批准…" : "批准并继续"}
            </button>
          </div>
        </>
      )}
    </section>
  );
}

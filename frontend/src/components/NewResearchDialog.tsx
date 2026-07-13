import { ChevronDown, Gauge, X } from "lucide-react";
import { useEffect, useState } from "react";

import type { BudgetLimits, ResearchMode, ResearchRequest } from "../types";
import { DEFAULT_LIMITS } from "../types";

interface NewResearchDialogProps {
  open: boolean;
  onClose: () => void;
  onCreate: (request: ResearchRequest) => Promise<void>;
}

export function NewResearchDialog({ open, onClose, onCreate }: NewResearchDialogProps) {
  const [question, setQuestion] = useState("");
  const [mode, setMode] = useState<ResearchMode>("AUTO");
  const [language, setLanguage] = useState("zh-CN");
  const [limits, setLimits] = useState<BudgetLimits>(DEFAULT_LIMITS);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [onClose, open]);

  if (!open) return null;

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (question.trim().length < 10) {
      setError("请把研究问题写得更具体，至少输入 10 个字符。");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await onCreate({ question: question.trim(), mode, language, limits });
      setQuestion("");
      setMode("AUTO");
      setLimits(DEFAULT_LIMITS);
      onClose();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "研究任务创建失败。");
    } finally {
      setSubmitting(false);
    }
  };

  const updateLimit = (key: keyof BudgetLimits, value: number) => {
    setLimits((current) => ({ ...current, [key]: value }));
  };

  return (
    <div className="dialog-backdrop" role="presentation" onMouseDown={onClose}>
      <section
        className="research-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="new-research-title"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <header className="dialog-header">
          <div>
            <span className="eyebrow">NEW TRACE</span>
            <h2 id="new-research-title">定义研究边界</h2>
          </div>
          <button className="icon-button" type="button" onClick={onClose} aria-label="关闭">
            <X size={18} />
          </button>
        </header>

        <form onSubmit={submit}>
          <label className="field-block">
            <span>研究问题</span>
            <textarea
              autoFocus
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder="例如：对比 LangGraph 与 AutoGen 在可恢复多 Agent 工作流中的架构取舍"
              rows={5}
              maxLength={2000}
            />
            <small>{question.length} / 2000</small>
          </label>

          <div className="field-grid">
            <fieldset className="field-block">
              <legend>运行模式</legend>
              <div className="segmented-control">
                <button
                  type="button"
                  className={mode === "AUTO" ? "is-active" : ""}
                  onClick={() => setMode("AUTO")}
                >
                  自动执行
                </button>
                <button
                  type="button"
                  className={mode === "REVIEW_PLAN" ? "is-active" : ""}
                  onClick={() => setMode("REVIEW_PLAN")}
                >
                  先审计划
                </button>
              </div>
            </fieldset>
            <label className="field-block">
              <span>报告语言</span>
              <select value={language} onChange={(event) => setLanguage(event.target.value)}>
                <option value="zh-CN">简体中文</option>
                <option value="en-US">English</option>
              </select>
            </label>
          </div>

          <details className="advanced-settings">
            <summary>
              <span>
                <Gauge size={16} />
                高级预算
              </span>
              <span className="budget-summary">
                最多 {limits.max_search_queries} 次检索
                <ChevronDown size={15} />
              </span>
            </summary>
            <div className="limit-grid">
              <LimitInput
                label="子问题"
                value={limits.max_subquestions}
                min={1}
                max={12}
                onChange={(value) => updateLimit("max_subquestions", value)}
              />
              <LimitInput
                label="检索次数"
                value={limits.max_search_queries}
                min={1}
                max={100}
                onChange={(value) => updateLimit("max_search_queries", value)}
              />
              <LimitInput
                label="补搜轮次"
                value={limits.max_research_rounds}
                min={0}
                max={5}
                onChange={(value) => updateLimit("max_research_rounds", value)}
              />
              <LimitInput
                label="报告修订"
                value={limits.max_report_revisions}
                min={0}
                max={3}
                onChange={(value) => updateLimit("max_report_revisions", value)}
              />
            </div>
          </details>

          {error && <div className="form-error">{error}</div>}
          <footer className="dialog-footer">
            <p>
              系统只记录研究状态与证据，不会执行 shell、发信或修改外部系统。
            </p>
            <div>
              <button className="text-button" type="button" onClick={onClose}>
                取消
              </button>
              <button className="submit-button" type="submit" disabled={submitting}>
                {submitting ? "正在建立 Trace…" : "创建研究"}
              </button>
            </div>
          </footer>
        </form>
      </section>
    </div>
  );
}

function LimitInput({
  label,
  value,
  min,
  max,
  onChange,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  onChange: (value: number) => void;
}) {
  return (
    <label>
      <span>{label}</span>
      <input
        type="number"
        value={value}
        min={min}
        max={max}
        onChange={(event) => onChange(Number(event.target.value))}
      />
    </label>
  );
}

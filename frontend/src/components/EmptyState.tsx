import { ArrowUpRight, Braces, FileCheck2, Network } from "lucide-react";

export function EmptyState({ onCreate }: { onCreate: () => void }) {
  return (
    <main className="empty-workspace">
      <div className="empty-thesis">
        <span className="eyebrow">EVIDENCE-GROUNDED RESEARCH</span>
        <h1>
          先追溯，
          <br />
          再相信。
        </h1>
        <p>
          把一个复杂问题变成可检查的计划、证据、主张和报告。每一步都有状态，每个结论都有出处。
        </p>
        <button type="button" className="thesis-action" onClick={onCreate}>
          开始第一项研究
          <ArrowUpRight size={17} />
        </button>
      </div>
      <div className="trace-manifest" aria-label="DeepTrace 研究过程">
        <ManifestStep icon={<Braces />} label="拆解问题" meta="PLAN" />
        <ManifestStep icon={<Network />} label="建立证据链" meta="TRACE" />
        <ManifestStep icon={<FileCheck2 />} label="审计结论" meta="VERIFY" />
      </div>
    </main>
  );
}

function ManifestStep({ icon, label, meta }: { icon: React.ReactNode; label: string; meta: string }) {
  return (
    <div className="manifest-step">
      <span className="manifest-node">{icon}</span>
      <div>
        <small>{meta}</small>
        <strong>{label}</strong>
      </div>
    </div>
  );
}

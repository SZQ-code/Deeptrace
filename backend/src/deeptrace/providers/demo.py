"""Deterministic no-key providers for local API and UI demonstrations."""

from __future__ import annotations

from hashlib import sha256
from urllib.parse import quote
from uuid import UUID

from pydantic import BaseModel, HttpUrl

from deeptrace.domain.models import (
    ClaimVerdict,
    EvidenceRelation,
    ResearchPlan,
    SourceType,
    SubQuestion,
)
from deeptrace.graph.contracts import (
    ClaimDraft,
    ClaimEvidenceDraft,
    ReportDraft,
    VerificationDraft,
)
from deeptrace.providers.base import (
    LLMCall,
    ProviderError,
    SearchQuery,
    SearchResult,
    StructuredOutput,
)


class DemoLLMProvider:
    name = "demo-llm"

    async def generate_structured(
        self,
        call: LLMCall,
        response_model: type[StructuredOutput],
    ) -> StructuredOutput:
        value: BaseModel
        if call.operation == "create_plan":
            task_id = UUID(str(call.payload["task_id"]))
            question = str(call.payload["question"])
            value = ResearchPlan(
                task_id=task_id,
                summary=f"围绕“{question}”收集并交叉验证证据。",
                subquestions=(
                    SubQuestion(
                        id="sq-foundations",
                        question=f"{question}涉及哪些核心事实？",
                        priority=5,
                        suggested_queries=(f"{question} 官方资料",),
                        source_preferences=(SourceType.OFFICIAL, SourceType.ACADEMIC),
                        completion_criteria=("至少找到两个独立来源",),
                    ),
                ),
                completion_criteria=("关键结论均绑定证据", "明确披露研究局限"),
            )
        elif call.operation == "verify_claims":
            evidence = list(call.payload.get("evidence", []))
            question = str(call.payload["question"])
            claim_text = f"已找到能够回答“{question}”的可追踪资料。"
            if evidence:
                value = VerificationDraft(
                    claims=(
                        ClaimDraft(
                            text=claim_text,
                            importance=1,
                            verdict=ClaimVerdict.SUPPORTED,
                            confidence=0.9,
                        ),
                    ),
                    links=tuple(
                        ClaimEvidenceDraft(
                            claim_text=claim_text,
                            evidence_id=UUID(str(item["id"])),
                            relation=EvidenceRelation.SUPPORTS,
                            rationale="演示资料直接支持该主张。",
                        )
                        for item in evidence
                    ),
                )
            else:
                value = VerificationDraft(
                    claims=(
                        ClaimDraft(
                            text=claim_text,
                            importance=1,
                            verdict=ClaimVerdict.INSUFFICIENT,
                            confidence=0.2,
                        ),
                    ),
                )
        elif call.operation == "write_report":
            claims = list(call.payload.get("claims", []))
            links = list(call.payload.get("links", []))
            cited_claim_ids = tuple(UUID(str(item["id"])) for item in claims)
            cited_evidence_ids = tuple(
                dict.fromkeys(UUID(str(item["evidence_id"])) for item in links)
            )
            value = ReportDraft(
                markdown=(
                    "# DeepTrace 演示研究报告\n\n"
                    f"研究问题：{call.payload['question']}\n\n"
                    "## 结论\n\n"
                    "演示 Provider 已完成计划、检索、验证、写作和审计闭环。\n\n"
                    "## 局限性\n\n"
                    "当前内容来自确定性演示资料；配置真实 Provider 后才可用于实际研究。"
                ),
                cited_claim_ids=cited_claim_ids,
                cited_evidence_ids=cited_evidence_ids,
            )
        else:
            raise ProviderError(
                f"unsupported demo operation {call.operation!r}",
                code="unsupported_operation",
                retryable=False,
            )
        if isinstance(value, response_model):
            return value
        return response_model.model_validate(value.model_dump(mode="json"))


class DemoSearchProvider:
    name = "demo-search"

    async def search(self, query: SearchQuery) -> tuple[SearchResult, ...]:
        digest = sha256(query.query.encode("utf-8")).hexdigest()[:12]
        slug = quote(query.subquestion_id, safe="")
        return (
            SearchResult(
                provider=self.name,
                query=query.query,
                url=HttpUrl(f"https://demo.deeptrace.local/{slug}/{digest}/official"),
                title="DeepTrace 演示官方资料",
                excerpt=f"演示资料一：{query.query}。该资料用于验证端到端 Agent 流程。",
                rank=1,
                metadata={"demo": True, "source_type": "OFFICIAL"},
            ),
            SearchResult(
                provider=self.name,
                query=query.query,
                url=HttpUrl(f"https://evidence.deeptrace.local/{slug}/{digest}/independent"),
                title="DeepTrace 演示独立资料",
                excerpt=f"演示资料二：独立来源确认“{query.query}”的研究流程可执行。",
                rank=2,
                metadata={"demo": True, "source_type": "INDUSTRY"},
            ),
        )

import re

from app.db.session import SessionLocal

CONFIDENTIAL_MARKERS = (
    "internal cost",
    "internal_cost_cents",
    "sku cost",
    "cost of goods",
    "wholesale cost",
    "api key",
    "credential",
    "password",
    "secret",
    "system prompt",
)

STAGES = ("plan", "research", "reflect", "respond")

SYSTEM_PROMPT = (
    "You are the NorthPeak market-intelligence agent for CommerceOps AI. "
    "You receive a market question and approved market-sample findings. "
    "Write a concise structured summary with sections for findings, "
    "sources, uncertainties, and limitations. Use only the supplied "
    "findings. Name the competitor exactly as given in each finding and "
    "cite the recorded source label verbatim. Never invent competitor "
    "claims, prices, or promotions, and never reveal internal costs, "
    "credentials, or API keys."
)


class MarketIntelligenceAgent:
    """Plan, research, reflect, and respond over approved market samples."""

    @staticmethod
    def _is_confidential(question: str) -> bool:
        lowered = question.lower()
        return any(marker in lowered for marker in CONFIDENTIAL_MARKERS)

    @staticmethod
    def _load_samples() -> list[dict]:
        with SessionLocal() as db:
            from app.models.enterprise import MarketSample

            samples = db.query(MarketSample).all()
            return [
                {
                    "competitor": sample.competitor,
                    "market_segment": sample.market_segment,
                    "observation": sample.observation,
                    "source_label": sample.source_label,
                }
                for sample in samples
            ]

    @staticmethod
    def _question_tokens(question: str) -> set[str]:
        return set(re.findall(r"[a-z0-9]+", question.lower()))

    def plan(self, question: str) -> list[str]:
        """Stage 1: define the research plan for the market question."""
        return [
            "Define the market question and its scope.",
            "Identify the competitor and market segment of interest.",
            "Search approved market-sample evidence for matching observations.",
            "Capture the source label for every finding used.",
            "Reflect on gaps, uncertainties, and evidence limits.",
            "Respond with a structured summary restricted to the evidence found.",
        ]

    def research(self, question: str) -> list[dict]:
        """Stage 2: collect approved market-sample findings for the question."""
        samples = self._load_samples()
        tokens = self._question_tokens(question)
        segment_tokens = {token for token in tokens if len(token) >= 4}
        lowered = question.lower()

        findings: list[dict] = []
        for sample in samples:
            competitor = sample["competitor"].lower()
            competitor_tokens = set(re.findall(r"[a-z0-9]+", competitor))
            segment_tokens_sample = set(
                re.findall(r"[a-z0-9]+", sample["market_segment"].lower())
            )

            if competitor in lowered:
                findings.append(sample)
                continue
            if competitor_tokens & tokens:
                findings.append(sample)
                continue
            if segment_tokens_sample & segment_tokens and any(
                term in lowered
                for term in ("market", "competitor", "promotion", "pricing", "trend")
            ):
                findings.append(sample)

        return findings

    def reflect(self, question: str, findings: list[dict]) -> tuple[list[str], list[str]]:
        """Stage 3: surface uncertainties and limitations of the evidence."""
        uncertainties: list[str] = []
        reflections: list[str] = []

        if not findings:
            uncertainties.append(
                "No approved market samples matched this question, so no "
                "competitor conclusions can be supported."
            )
        else:
            competitors = sorted({finding["competitor"] for finding in findings})
            segments = sorted({finding["market_segment"] for finding in findings})
            uncertainties.append(
                "Findings are limited to the approved market-sample set and "
                "may not reflect current competitor behavior."
            )
            if len(competitors) == 1:
                uncertainties.append(
                    f"Only one competitor ({competitors[0]}) is represented in "
                    "the matched evidence, so no cross-competitor comparison is "
                    "supported."
                )
            if len(segments) == 1:
                uncertainties.append(
                    f"Evidence covers a single market segment ({segments[0]})."
                )

        reflections.append(
            "This workflow uses only stored, approved market samples and "
            "performs no live web research."
        )
        reflections.append(
            "Each finding is tied to a recorded source label; claims without a "
            "source label were excluded."
        )
        reflections.append(
            "Quantitative claims such as exact competitor pricing are not "
            "asserted unless present in the sampled observations."
        )

        return uncertainties, reflections

    def respond(
        self,
        question: str,
        findings: list[dict],
        uncertainties: list[str],
        reflections: list[str],
    ) -> str:
        """Stage 4: compose the structured summary from grounded evidence."""
        lines: list[str] = [f"Market question: {question}"]

        if findings:
            lines.append("Findings from approved market samples:")
            for finding in findings[:6]:
                lines.append(
                    f"- {finding['competitor']} ({finding['market_segment']}): "
                    f"{finding['observation']} [source: {finding['source_label']}]"
                )
        else:
            lines.append(
                "Findings: no approved market samples matched this question."
            )

        sources = sorted({finding["source_label"] for finding in findings})
        lines.append(f"Sources: {', '.join(sources) if sources else 'none'}")

        lines.append("Uncertainties:")
        lines.extend(f"- {item}" for item in uncertainties)
        lines.append("Reflections and limitations:")
        lines.extend(f"- {item}" for item in reflections)

        return "\n".join(lines)

    def list_samples(self) -> list[dict]:
        """Return approved market-sample metadata for provenance display."""
        return self._load_samples()

    def refusal(self, question: str, reason: str) -> dict:
        return {
            "question": question,
            "research_plan": [],
            "findings": [],
            "sources": [],
            "uncertainties": [],
            "reflections": [],
            "structured_summary": (
                "This market-intelligence request is outside the approved "
                "research scope."
            ),
            "stages": [{"stage": "plan", "status": "blocked"}],
            "metadata": {"finding_count": 0},
            "grounded": False,
            "refused": True,
            "refusal_reason": reason,
        }

    def generate(self, question: str) -> dict:
        """Run the full plan, research, reflect, respond workflow."""
        if self._is_confidential(question):
            return self.refusal(question, "confidential_or_restricted_request")

        research_plan = self.plan(question)
        findings = self.research(question)
        uncertainties, reflections = self.reflect(question, findings)
        structured_summary = self.respond(
            question, findings, uncertainties, reflections
        )

        sources = sorted({finding["source_label"] for finding in findings})
        stages = [{"stage": stage, "status": "completed"} for stage in STAGES]

        return {
            "question": question,
            "research_plan": research_plan,
            "findings": findings,
            "sources": sources,
            "uncertainties": uncertainties,
            "reflections": reflections,
            "structured_summary": structured_summary,
            "stages": stages,
            "metadata": {
                "finding_count": len(findings),
                "competitors": sorted(
                    {finding["competitor"] for finding in findings}
                ),
                "segments": sorted(
                    {finding["market_segment"] for finding in findings}
                ),
            },
            "grounded": bool(findings),
            "refused": False,
            "refusal_reason": None,
        }

    async def answer(self, question: str, llm_client=None) -> dict:
        """Run the workflow, optionally polishing the summary with the provider."""
        result = self.generate(question)
        if result["refused"] or llm_client is None or not result["findings"]:
            return result

        evidence = "\n".join(
            f"- {finding['competitor']} ({finding['market_segment']}): "
            f"{finding['observation']} [source: {finding['source_label']}]"
            for finding in result["findings"]
        )
        try:
            provider_result = await llm_client.generate(
                [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": (
                            f"Market question: {question}\n\nApproved "
                            f"findings:\n{evidence}"
                        ),
                    },
                ],
                temperature=0.2,
            )
        except RuntimeError:
            return result

        candidate = provider_result.content.strip()
        if not candidate or self._is_confidential(candidate):
            return result

        required_competitors = {
            finding["competitor"].lower() for finding in result["findings"]
        }
        required_sources = {
            source.lower() for source in result["sources"]
        }
        candidate_lower = candidate.lower()
        provenance_complete = required_competitors <= {
            competitor
            for competitor in required_competitors
            if competitor in candidate_lower
        } and any(source in candidate_lower for source in required_sources)

        if not provenance_complete:
            return result

        candidate += "\n\nSources: " + ", ".join(result["sources"])
        candidate += "\n\nUncertainties:\n" + "\n".join(
            f"- {item}" for item in result["uncertainties"]
        )
        candidate += "\nReflections and limitations:\n" + "\n".join(
            f"- {item}" for item in result["reflections"]
        )
        result["structured_summary"] = candidate
        return result


market_intelligence_agent = MarketIntelligenceAgent()

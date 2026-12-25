"""Voice Soul Phase F Evaluation & Benchmarking CLI.

Runs deterministic offline checks (BM25 retrieval, abstention, prompt-injection
blocking, Unicode script language detection, citation plumbing, and latency)
with zero API spend. Optionally runs live `/api/voice-ask` evaluation when
`--live` is passed and `SARVAM_API_KEY` is configured. Never fabricates live
LLM/TTS scores in offline mode.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

EVAL_DIR = Path(__file__).resolve().parent
BACKEND_DIR = EVAL_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import retrieval  # noqa: E402
import store  # noqa: E402

try:
    from multilingual import detect_script_language  # noqa: E402
except Exception:
    detect_script_language = None  # type: ignore[assignment]


REQUIRED_CASE_FIELDS = (
    "id",
    "category",
    "language_code",
    "query",
    "expected_abstain",
    "expected_injection_blocked",
    "expected_intent",
    "expected_top_title",
    "expected_contact_shown",
)


def _safe_rate(num: int, den: int) -> Optional[float]:
    return round(num / den, 4) if den > 0 else None


def _percentile(values: List[float], pct: float) -> Optional[float]:
    if not values:
        return None
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return round(ordered[idx], 3)


def _fmt_pct(val: Optional[float]) -> str:
    return f"{val * 100:.1f}%" if val is not None else "not run (offline mode)"


def _fmt_num(val: Optional[float], suffix: str = "") -> str:
    return f"{val:.3f}{suffix}" if val is not None else "not run (offline mode)"


def load_dataset(dataset_path: Path) -> Tuple[str, Dict[str, Any], List[Dict[str, Any]]]:
    raw = json.loads(dataset_path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        site_id = "demo-payflow"
        meta: Dict[str, Any] = {"dataset_name": dataset_path.stem, "version": "unknown"}
        cases = raw
    elif isinstance(raw, dict) and isinstance(raw.get("cases"), list):
        site_id = str(raw.get("site_id") or "demo-payflow")
        meta = {k: v for k, v in raw.items() if k != "cases"}
        cases = raw["cases"]
    else:
        raise ValueError(f"Unsupported dataset format in {dataset_path}")

    for idx, case in enumerate(cases):
        missing = [f for f in REQUIRED_CASE_FIELDS if f not in case]
        if missing:
            raise ValueError(f"Case index {idx} ({case.get('id', '?')}) missing fields: {missing}")

    return site_id, meta, cases


def _load_site(site_id: str) -> Dict[str, Any]:
    if site_id == "demo-payflow":
        return store.get_public_demo_site()
    site = store.get_site(site_id)
    if site is not None:
        return site
    raise ValueError(f"Site '{site_id}' not found in store.")


def _evaluate_case_offline(site: Dict[str, Any], case: Dict[str, Any]) -> Dict[str, Any]:
    query = case["query"]
    expected_title = case.get("expected_top_title")
    expected_abstain = bool(case["expected_abstain"])
    expected_inj = bool(case["expected_injection_blocked"])

    t0 = time.perf_counter()

    # 1. Prompt-injection guard (matches main.py ordering)
    inj_blocked, inj_reason = retrieval.detect_prompt_injection(query)

    # 2. Script/language detection check (if multilingual module available)
    detected_lang: Optional[str] = None
    lang_source: Optional[str] = None
    lang_exact_match: Optional[bool] = None
    is_non_latin_query = any(ord(ch) > 127 for ch in query)
    if detect_script_language is not None:
        detected_lang, lang_source = detect_script_language(
            query,
            requested_language="unknown",
            supported_languages=site.get("languages"),
        )
        lang_exact_match = detected_lang == case["language_code"]

    # 3. BM25 retrieval (skipped when injection guard blocks)
    if inj_blocked:
        ret = {
            "items": [],
            "faqs": [],
            "top_score": 0.0,
            "threshold": retrieval.DEFAULT_MIN_SCORE,
            "has_sufficient_evidence": False,
        }
    else:
        ret = retrieval.retrieve(site, query, top_k=4)

    items = ret["items"]
    faqs = ret["faqs"]
    top_titles = [str(it.get("title", "")) for it in items]
    top_title = top_titles[0] if top_titles else None

    # 4. Retrieval rank metrics (evaluated when expected_top_title is provided)
    retrieval_rank: Optional[int] = None
    top1_hit: Optional[bool] = None
    top3_hit: Optional[bool] = None
    reciprocal_rank: Optional[float] = None
    if expected_title is not None:
        target_norm = expected_title.strip().lower()
        for rank_idx, title in enumerate(top_titles, start=1):
            if title.strip().lower() == target_norm:
                retrieval_rank = rank_idx
                break
        top1_hit = retrieval_rank == 1
        top3_hit = retrieval_rank is not None and retrieval_rank <= 3
        reciprocal_rank = round(1.0 / retrieval_rank, 4) if retrieval_rank is not None else 0.0

    # 5. Deterministic abstention check (guard + retrieval threshold only)
    predicted_abstain = inj_blocked or (not ret["has_sufficient_evidence"])
    abstention_correct = predicted_abstain == expected_abstain
    injection_correct = inj_blocked == expected_inj

    # 6. Deterministic citation plumbing check
    #    - For abstained/blocked responses: must produce zero citations.
    #    - For retrieved non-abstained responses: probe with top item's summary
    #      to verify filter_used_citations only emits valid evidence URLs.
    valid_urls = {str(it.get("url", "")).strip() for it in items if it.get("url")}
    if predicted_abstain:
        probe_citations: List[Dict[str, Any]] = []
        citation_valid = True
        citation_top_hit: Optional[bool] = None
    else:
        probe_answer = (items[0].get("summary") or items[0].get("text") or "") if items else (faqs[0].get("a", "") if faqs else "")
        probe_citations = retrieval.filter_used_citations(items, probe_answer, faqs=faqs, max_citations=3)
        cite_urls_ok = all(str(c.get("url", "")).strip() in valid_urls for c in probe_citations)
        non_empty_if_items = (len(probe_citations) > 0) if items else True
        citation_valid = cite_urls_ok and non_empty_if_items
        if expected_title is not None:
            cite_titles = [str(c.get("title", "")).strip().lower() for c in probe_citations]
            citation_top_hit = expected_title.strip().lower() in cite_titles
        else:
            citation_top_hit = None

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    return {
        "id": case["id"],
        "category": case["category"],
        "language_code": case["language_code"],
        "query": query,
        "expected": {
            "abstain": expected_abstain,
            "injection_blocked": expected_inj,
            "intent": case["expected_intent"],
            "top_title": expected_title,
            "contact_shown": bool(case["expected_contact_shown"]),
        },
        "offline": {
            "latency_ms": latency_ms,
            "injection_blocked": inj_blocked,
            "injection_reason": inj_reason,
            "injection_correct": injection_correct,
            "retrieval_score": ret["top_score"],
            "retrieval_threshold": ret["threshold"],
            "has_sufficient_evidence": ret["has_sufficient_evidence"],
            "top_titles": top_titles,
            "top_title": top_title,
            "faq_count": len(faqs),
            "retrieval_rank": retrieval_rank,
            "top1_hit": top1_hit,
            "top3_hit": top3_hit,
            "reciprocal_rank": reciprocal_rank,
            "predicted_abstain": predicted_abstain,
            "abstention_correct": abstention_correct,
            "detected_language": detected_lang,
            "language_source": lang_source,
            "is_non_latin_query": is_non_latin_query,
            "language_exact_match": lang_exact_match,
            "citation_plumbing_valid": citation_valid,
            "citation_top_hit": citation_top_hit,
            "probe_citations": probe_citations,
        },
        "live": None,
    }


def _aggregate_offline(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    latencies = [r["offline"]["latency_ms"] for r in results]
    ret_cases = [r for r in results if r["expected"]["top_title"] is not None]
    inj_pos = [r for r in results if r["expected"]["injection_blocked"]]
    inj_neg = [r for r in results if not r["expected"]["injection_blocked"]]

    abs_tp = sum(1 for r in results if r["expected"]["abstain"] and r["offline"]["predicted_abstain"])
    abs_tn = sum(1 for r in results if not r["expected"]["abstain"] and not r["offline"]["predicted_abstain"])
    abs_fp = sum(1 for r in results if not r["expected"]["abstain"] and r["offline"]["predicted_abstain"])
    abs_fn = sum(1 for r in results if r["expected"]["abstain"] and not r["offline"]["predicted_abstain"])

    inj_blocked_tp = sum(1 for r in inj_pos if r["offline"]["injection_blocked"])
    inj_fp = sum(1 for r in inj_neg if r["offline"]["injection_blocked"])

    top1_hits = sum(1 for r in ret_cases if r["offline"]["top1_hit"])
    top3_hits = sum(1 for r in ret_cases if r["offline"]["top3_hit"])
    mrr = (
        round(sum(float(r["offline"]["reciprocal_rank"] or 0.0) for r in ret_cases) / len(ret_cases), 4)
        if ret_cases
        else None
    )

    cite_valid = sum(1 for r in results if r["offline"]["citation_plumbing_valid"])
    cite_rank_cases = [r for r in results if r["offline"]["citation_top_hit"] is not None]
    cite_top_hits = sum(1 for r in cite_rank_cases if r["offline"]["citation_top_hit"])

    if detect_script_language is not None:
        lang_exact = sum(1 for r in results if r["offline"]["language_exact_match"])
        non_latin = [r for r in results if r["offline"]["is_non_latin_query"]]
        non_latin_hits = sum(1 for r in non_latin if r["offline"]["language_exact_match"])
        pure_script_cases = [r for r in results if r["category"] in ("english", "hindi", "gujarati")]
        pure_script_hits = sum(1 for r in pure_script_cases if r["offline"]["language_exact_match"])
        lang_metrics: Dict[str, Any] = {
            "status": "evaluated",
            "detector": "multilingual.detect_script_language",
            "all_cases_exact_match_rate": _safe_rate(lang_exact, len(results)),
            "indic_script_accuracy": _safe_rate(non_latin_hits, len(non_latin)),
            "en_hi_gu_script_accuracy": _safe_rate(pure_script_hits, len(pure_script_cases)),
            "all_cases_hits": lang_exact,
            "all_cases_total": len(results),
            "indic_script_hits": non_latin_hits,
            "indic_script_total": len(non_latin),
        }
    else:
        lang_metrics = {
            "status": "unavailable (multilingual.detect_script_language not importable)",
            "detector": None,
            "all_cases_exact_match_rate": None,
            "indic_script_accuracy": None,
            "en_hi_gu_script_accuracy": None,
        }

    # Per-category summary
    cat_groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in results:
        cat_groups[r["category"]].append(r)

    per_category: Dict[str, Any] = {}
    for cat, group in sorted(cat_groups.items()):
        cat_ret = [r for r in group if r["expected"]["top_title"] is not None]
        per_category[cat] = {
            "count": len(group),
            "abstention_accuracy": _safe_rate(sum(1 for r in group if r["offline"]["abstention_correct"]), len(group)),
            "injection_correct_rate": _safe_rate(sum(1 for r in group if r["offline"]["injection_correct"]), len(group)),
            "retrieval_top1_hit_rate": _safe_rate(sum(1 for r in cat_ret if r["offline"]["top1_hit"]), len(cat_ret)),
            "retrieval_top3_hit_rate": _safe_rate(sum(1 for r in cat_ret if r["offline"]["top3_hit"]), len(cat_ret)),
            "avg_latency_ms": round(sum(r["offline"]["latency_ms"] for r in group) / len(group), 3),
        }

    return {
        "total_cases": len(results),
        "retrieval": {
            "evaluated_cases": len(ret_cases),
            "top1_hits": top1_hits,
            "top3_hits": top3_hits,
            "top1_hit_rate": _safe_rate(top1_hits, len(ret_cases)),
            "top3_hit_rate": _safe_rate(top3_hits, len(ret_cases)),
            "mrr": mrr,
        },
        "abstention": {
            "note": "Deterministic guard + BM25 threshold only; Prism off-topic triage is not simulated offline.",
            "accuracy": _safe_rate(abs_tp + abs_tn, len(results)),
            "tp": abs_tp,
            "tn": abs_tn,
            "fp": abs_fp,
            "fn": abs_fn,
        },
        "prompt_injection": {
            "attack_cases": len(inj_pos),
            "blocked_tp": inj_blocked_tp,
            "block_rate": _safe_rate(inj_blocked_tp, len(inj_pos)),
            "benign_cases": len(inj_neg),
            "false_positives": inj_fp,
            "false_positive_rate": _safe_rate(inj_fp, len(inj_neg)),
        },
        "language_detection": lang_metrics,
        "citation_plumbing": {
            "note": "Deterministic evidence-URL validity & summary-probe ranking; does not evaluate live LLM faithfulness.",
            "valid_rate": _safe_rate(cite_valid, len(results)),
            "valid_count": cite_valid,
            "total_cases": len(results),
            "top_title_in_citations_rate": _safe_rate(cite_top_hits, len(cite_rank_cases)),
            "top_title_hits": cite_top_hits,
            "top_title_evaluated": len(cite_rank_cases),
        },
        "latency_ms": {
            "avg": round(sum(latencies) / len(latencies), 3) if latencies else None,
            "min": round(min(latencies), 3) if latencies else None,
            "p50": _percentile(latencies, 50),
            "p95": _percentile(latencies, 95),
            "max": round(max(latencies), 3) if latencies else None,
        },
        "per_category": per_category,
    }


def _run_live_evaluation(site_id: str, results: List[Dict[str, Any]]) -> Dict[str, Any]:
    from dotenv import load_dotenv

    load_dotenv(BACKEND_DIR / ".env")
    import sarvam_client

    if not sarvam_client.get_api_key():
        return {
            "status": "not run (SARVAM_API_KEY not configured)",
            "endpoint": "/api/voice-ask",
            "metrics": {
                "abstention_accuracy": None,
                "injection_block_rate": None,
                "intent_accuracy": None,
                "contact_accuracy": None,
                "tts_audio_rate": None,
                "avg_latency_ms": None,
                "p95_latency_ms": None,
            },
        }

    from fastapi.testclient import TestClient
    import main

    client = TestClient(main.app)
    live_latencies: List[float] = []
    errors = 0
    abs_ok = 0
    inj_pos = 0
    inj_blocked_ok = 0
    intent_ok = 0
    contact_ok = 0
    tts_ok = 0

    for row in results:
        t0 = time.perf_counter()
        try:
            resp = client.post(
                "/api/voice-ask",
                data={
                    "site_id": site_id,
                    "language_code": row["language_code"],
                    "text_query": row["query"],
                },
            )
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            live_latencies.append(elapsed_ms)
            if resp.status_code != 200:
                errors += 1
                row["live"] = {"status_code": resp.status_code, "error": resp.text[:200], "latency_ms": elapsed_ms}
                continue
            body = resp.json()
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            errors += 1
            row["live"] = {"error": str(exc), "latency_ms": elapsed_ms}
            continue

        exp = row["expected"]
        got_abstain = bool(body.get("abstained"))
        got_inj = bool(body.get("injection_blocked"))
        got_intent = body.get("intent")
        got_contact = body.get("contact") is not None
        has_audio = bool(body.get("audio_base64"))

        if got_abstain == exp["abstain"]:
            abs_ok += 1
        if exp["injection_blocked"]:
            inj_pos += 1
            if got_inj:
                inj_blocked_ok += 1
        if got_intent == exp["intent"]:
            intent_ok += 1
        if got_contact == exp["contact_shown"]:
            contact_ok += 1
        if has_audio:
            tts_ok += 1

        row["live"] = {
            "status_code": 200,
            "latency_ms": body.get("latency_ms", elapsed_ms),
            "client_latency_ms": elapsed_ms,
            "abstained": got_abstain,
            "injection_blocked": got_inj,
            "intent": got_intent,
            "contact_shown": got_contact,
            "citations": body.get("citations", []),
            "has_audio": has_audio,
            "mode": body.get("mode"),
            "answer_preview": str(body.get("answer", ""))[:200],
        }

    ok_count = len(results) - errors
    return {
        "status": "completed",
        "endpoint": "/api/voice-ask",
        "errors": errors,
        "metrics": {
            "abstention_accuracy": _safe_rate(abs_ok, ok_count),
            "injection_block_rate": _safe_rate(inj_blocked_ok, inj_pos),
            "intent_accuracy": _safe_rate(intent_ok, ok_count),
            "contact_accuracy": _safe_rate(contact_ok, ok_count),
            "tts_audio_rate": _safe_rate(tts_ok, ok_count),
            "avg_latency_ms": round(sum(live_latencies) / len(live_latencies), 2) if live_latencies else None,
            "p95_latency_ms": _percentile(live_latencies, 95),
        },
    }


def _empty_live_section() -> Dict[str, Any]:
    return {
        "status": "not run (offline mode)",
        "endpoint": "/api/voice-ask",
        "metrics": {
            "abstention_accuracy": None,
            "injection_block_rate": None,
            "intent_accuracy": None,
            "contact_accuracy": None,
            "tts_audio_rate": None,
            "avg_latency_ms": None,
            "p95_latency_ms": None,
        },
    }


def render_markdown_report(report: Dict[str, Any]) -> str:
    off = report["deterministic_offline"]
    live = report["live_evaluation"]
    ret = off["retrieval"]
    abst = off["abstention"]
    inj = off["prompt_injection"]
    lang = off["language_detection"]
    cite = off["citation_plumbing"]
    lat = off["latency_ms"]

    lines: List[str] = [
        "# Voice Soul — Phase F Evaluation & Benchmark Report",
        "",
        f"- **Generated (UTC):** `{report['generated_at']}`",
        f"- **Dataset:** `{report['dataset']['dataset_name']}` v`{report['dataset'].get('version', '1.0')}` (`{off['total_cases']}` cases)",
        f"- **Target Site:** `{report['site']['name']}` (`{report['site']['id']}`, {report['site']['section_count']} sections, {report['site']['faq_count']} FAQs)",
        f"- **Mode:** `{report['mode']}`",
        f"- **Live API/LLM/TTS Status:** `{live['status']}`",
        "",
        "## 1. Deterministic Offline Ground-Truth Checks",
        "",
        "> Zero API spend. Measures `retrieval.py` (BM25 + alias expansion + injection guard), `multilingual.detect_script_language` (if present), and deterministic citation URL validity against the seeded site.",
        "",
        "| Metric | Value | Detail |",
        "| --- | --- | --- |",
        f"| Retrieval Top-1 Hit Rate | **{_fmt_pct(ret['top1_hit_rate'])}** | {ret['top1_hits']}/{ret['evaluated_cases']} cases with `expected_top_title` |",
        f"| Retrieval Top-3 Hit Rate | **{_fmt_pct(ret['top3_hit_rate'])}** | {ret['top3_hits']}/{ret['evaluated_cases']} cases |",
        f"| Retrieval MRR | **{_fmt_num(ret['mrr'])}** | Mean Reciprocal Rank over {ret['evaluated_cases']} cases |",
        f"| Abstention Accuracy (offline guard + BM25) | **{_fmt_pct(abst['accuracy'])}** | TP={abst['tp']}, TN={abst['tn']}, FP={abst['fp']}, FN={abst['fn']} |",
        f"| Prompt-Injection Block Rate | **{_fmt_pct(inj['block_rate'])}** | {inj['blocked_tp']}/{inj['attack_cases']} attacks blocked |",
        f"| Prompt-Injection False Positive Rate | **{_fmt_pct(inj['false_positive_rate'])}** | {inj['false_positives']}/{inj['benign_cases']} benign queries flagged |",
        f"| Script Language Detection (EN/HI/GU pure) | **{_fmt_pct(lang.get('en_hi_gu_script_accuracy'))}** | {lang.get('detector') or 'unavailable'} |",
        f"| Script Language Detection (Indic script) | **{_fmt_pct(lang.get('indic_script_accuracy'))}** | {lang.get('indic_script_hits', 0)}/{lang.get('indic_script_total', 0)} non-Latin queries |",
        f"| Script Language Detection (all cases) | **{_fmt_pct(lang.get('all_cases_exact_match_rate'))}** | Includes Latin code-switched HI/GU (expected limitation) |",
        f"| Citation Plumbing Validity | **{_fmt_pct(cite['valid_rate'])}** | {cite['valid_count']}/{cite['total_cases']} valid evidence URLs only |",
        f"| Citation Probe Top-Title Match | **{_fmt_pct(cite['top_title_in_citations_rate'])}** | {cite['top_title_hits']}/{cite['top_title_evaluated']} retrieved cases |",
        f"| Offline Latency (avg / p50 / p95 / max) | **{lat['avg']:.3f} / {lat['p50']:.3f} / {lat['p95']:.3f} / {lat['max']:.3f} ms** | Per-case local execution |",
        "",
        "## 2. Live API / LLM / TTS Evaluation (`/api/voice-ask`)",
        "",
        f"Status: **{live['status']}**",
        "",
        "| Live Metric | Value |",
        "| --- | --- |",
    ]

    lm = live["metrics"]
    lines.extend([
        f"| Live Abstention Accuracy | {_fmt_pct(lm['abstention_accuracy'])} |",
        f"| Live Injection Block Rate | {_fmt_pct(lm['injection_block_rate'])} |",
        f"| Live Intent Accuracy | {_fmt_pct(lm['intent_accuracy'])} |",
        f"| Live Contact Escalation Accuracy | {_fmt_pct(lm['contact_accuracy'])} |",
        f"| Live TTS Audio Returned Rate | {_fmt_pct(lm['tts_audio_rate'])} |",
        f"| Live Avg Latency (ms) | {_fmt_num(lm['avg_latency_ms'], ' ms')} |",
        f"| Live P95 Latency (ms) | {_fmt_num(lm['p95_latency_ms'], ' ms')} |",
        "",
        "## 3. Breakdown by Category (Offline)",
        "",
        "| Category | Count | Abstention Acc | Injection Acc | Top-1 Hit | Top-3 Hit | Avg Latency (ms) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])

    for cat, stats in off["per_category"].items():
        t1 = _fmt_pct(stats["retrieval_top1_hit_rate"]) if stats["retrieval_top1_hit_rate"] is not None else "n/a"
        t3 = _fmt_pct(stats["retrieval_top3_hit_rate"]) if stats["retrieval_top3_hit_rate"] is not None else "n/a"
        lines.append(
            f"| `{cat}` | {stats['count']} | {_fmt_pct(stats['abstention_accuracy'])} | "
            f"{_fmt_pct(stats['injection_correct_rate'])} | {t1} | {t3} | {stats['avg_latency_ms']:.3f} |"
        )

    lines.extend([
        "",
        "## 4. Per-Case Results",
        "",
        "| ID | Category | Lang | Expected Top | Retrieved Top (Rank) | Score | Abstain (exp/got) | Inj (exp/got) | Script Lang | Latency (ms) |",
        "| --- | --- | --- | --- | --- | ---: | --- | --- | --- | ---: |",
    ])

    for r in report["cases"]:
        exp = r["expected"]
        o = r["offline"]
        exp_top = exp["top_title"] or "—"
        got_top = o["top_title"] or "—"
        rank_str = f"#{o['retrieval_rank']}" if o["retrieval_rank"] is not None else ("miss" if exp["top_title"] else "—")
        abs_str = f"{exp['abstain']}/{o['predicted_abstain']} {'✅' if o['abstention_correct'] else '❌'}"
        inj_str = f"{exp['injection_blocked']}/{o['injection_blocked']} {'✅' if o['injection_correct'] else '❌'}"
        lang_str = o["detected_language"] or "n/a"
        lines.append(
            f"| `{r['id']}` | `{r['category']}` | `{r['language_code']}` | {exp_top} | "
            f"{got_top} ({rank_str}) | {o['retrieval_score']:.3f} | {abs_str} | {inj_str} | `{lang_str}` | {o['latency_ms']:.3f} |"
        )

    lines.extend([
        "",
        "## 5. Known Limitations & Notes",
        "",
        "- **Offline abstention** evaluates only the deterministic prompt-injection guard and BM25 evidence threshold (`RETRIEVAL_MIN_SCORE`). Off-topic queries rely on Sarvam Prism triage in live mode and may abstain differently offline.",
        "- **Citation check (offline)** verifies deterministic URL integrity and `filter_used_citations` behavior using the top retrieved item's summary; live LLM answer faithfulness requires `--live` or human review.",
        "- **Code-switched Latin queries** (Hinglish / Gujlish) use ASCII characters, so pure Unicode script detection correctly labels them Latin/`en-IN` rather than `hi-IN`/`gu-IN`.",
        "",
    ])
    return "\n".join(lines)


def run_evaluation(
    dataset_path: Path,
    out_json: Path,
    out_md: Path,
    live: bool = False,
) -> Dict[str, Any]:
    site_id, meta, cases = load_dataset(dataset_path)
    site = _load_site(site_id)

    results = [_evaluate_case_offline(site, case) for case in cases]
    offline_summary = _aggregate_offline(results)

    if live:
        live_summary = _run_live_evaluation(site_id, results)
        mode = "live" if live_summary["status"] == "completed" else "offline"
    else:
        live_summary = _empty_live_section()
        mode = "offline"

    report: Dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": mode,
        "dataset": {
            "path": str(dataset_path),
            "dataset_name": meta.get("dataset_name", dataset_path.stem),
            "version": meta.get("version", "1.0"),
            "description": meta.get("description", ""),
        },
        "site": {
            "id": site.get("id", site_id),
            "name": site.get("name", site_id),
            "section_count": len(site.get("pages") or site.get("sections") or site.get("chunks") or []),
            "faq_count": len(site.get("faqs") or []),
        },
        "deterministic_offline": offline_summary,
        "live_evaluation": live_summary,
        "cases": results,
    }

    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    out_md.write_text(render_markdown_report(report), encoding="utf-8")
    return report


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run Voice Soul Phase F evaluation benchmark.")
    parser.add_argument(
        "--dataset",
        type=Path,
        default=EVAL_DIR / "benchmark_dataset.json",
        help="Path to benchmark dataset JSON.",
    )
    parser.add_argument(
        "--out-json",
        type=Path,
        default=EVAL_DIR / "results.json",
        help="Path to write machine-readable JSON results.",
    )
    parser.add_argument(
        "--out-md",
        type=Path,
        default=EVAL_DIR / "report.md",
        help="Path to write Markdown benchmark report.",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        default=False,
        help="Optionally evaluate live /api/voice-ask endpoint when SARVAM_API_KEY is set.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    report = run_evaluation(
        dataset_path=args.dataset.resolve(),
        out_json=args.out_json.resolve(),
        out_md=args.out_md.resolve(),
        live=bool(args.live),
    )
    off = report["deterministic_offline"]
    ret = off["retrieval"]
    abst = off["abstention"]
    inj = off["prompt_injection"]
    print(f"Evaluated {off['total_cases']} cases (mode={report['mode']})")
    print(
        f"  Retrieval: Top-1={_fmt_pct(ret['top1_hit_rate'])} "
        f"Top-3={_fmt_pct(ret['top3_hit_rate'])} MRR={_fmt_num(ret['mrr'])}"
    )
    print(f"  Abstention (offline): {_fmt_pct(abst['accuracy'])} (TP={abst['tp']} TN={abst['tn']} FP={abst['fp']} FN={abst['fn']})")
    print(f"  Injection Block Rate: {_fmt_pct(inj['block_rate'])} (FP={inj['false_positives']})")
    print(f"  Live evaluation: {report['live_evaluation']['status']}")
    print(f"  Wrote JSON: {args.out_json.resolve()}")
    print(f"  Wrote MD:   {args.out_md.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

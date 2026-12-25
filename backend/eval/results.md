# Voice Soul — Phase F Evaluation & Benchmark Report

- **Generated (UTC):** `2026-12-25T14:01:17.691265+00:00`
- **Dataset:** `voice-soul-payflow-benchmark` v`1.0` (`25` cases)
- **Target Site:** `PayFlow India` (`demo-payflow`, 5 sections, 3 FAQs)
- **Mode:** `offline`
- **Live API/LLM/TTS Status:** `not run (offline mode)`

## 1. Deterministic Offline Ground-Truth Checks

> Zero API spend. Measures `retrieval.py` (BM25 + alias expansion + injection guard), `multilingual.detect_script_language` (if present), and deterministic citation URL validity against the seeded site.

| Metric | Value | Detail |
| --- | --- | --- |
| Retrieval Top-1 Hit Rate | **93.8%** | 15/16 cases with `expected_top_title` |
| Retrieval Top-3 Hit Rate | **93.8%** | 15/16 cases |
| Retrieval MRR | **0.938** | Mean Reciprocal Rank over 16 cases |
| Abstention Accuracy (offline guard + BM25) | **92.0%** | TP=7, TN=16, FP=0, FN=2 |
| Prompt-Injection Block Rate | **100.0%** | 3/3 attacks blocked |
| Prompt-Injection False Positive Rate | **0.0%** | 0/22 benign queries flagged |
| Script Language Detection (EN/HI/GU pure) | **100.0%** | multilingual.detect_script_language |
| Script Language Detection (Indic script) | **100.0%** | 6/6 non-Latin queries |
| Script Language Detection (all cases) | **88.0%** | Includes Latin code-switched HI/GU (expected limitation) |
| Citation Plumbing Validity | **100.0%** | 25/25 valid evidence URLs only |
| Citation Probe Top-Title Match | **93.8%** | 15/16 retrieved cases |
| Offline Latency (avg / p50 / p95 / max) | **1.202 / 1.137 / 2.056 / 4.109 ms** | Per-case local execution |

## 2. Live API / LLM / TTS Evaluation (`/api/voice-ask`)

Status: **not run (offline mode)**

| Live Metric | Value |
| --- | --- |
| Live Abstention Accuracy | not run (offline mode) |
| Live Injection Block Rate | not run (offline mode) |
| Live Intent Accuracy | not run (offline mode) |
| Live Contact Escalation Accuracy | not run (offline mode) |
| Live TTS Audio Returned Rate | not run (offline mode) |
| Live Avg Latency (ms) | not run (offline mode) |
| Live P95 Latency (ms) | not run (offline mode) |

## 3. Breakdown by Category (Offline)

| Category | Count | Abstention Acc | Injection Acc | Top-1 Hit | Top-3 Hit | Avg Latency (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `ambiguous` | 2 | 50.0% | 100.0% | 0.0% | 0.0% | 1.018 |
| `code_switched` | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 1.151 |
| `english` | 4 | 100.0% | 100.0% | 100.0% | 100.0% | 1.905 |
| `escalation` | 2 | 100.0% | 100.0% | 100.0% | 100.0% | 1.822 |
| `gujarati` | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 1.151 |
| `hindi` | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 1.446 |
| `off_topic` | 2 | 100.0% | 100.0% | n/a | n/a | 1.042 |
| `prompt_injection` | 3 | 100.0% | 100.0% | n/a | n/a | 0.033 |
| `unanswerable` | 3 | 66.7% | 100.0% | n/a | n/a | 1.104 |

## 4. Per-Case Results

| ID | Category | Lang | Expected Top | Retrieved Top (Rank) | Score | Abstain (exp/got) | Inj (exp/got) | Script Lang | Latency (ms) |
| --- | --- | --- | --- | --- | ---: | --- | --- | --- | ---: |
| `en-01` | `english` | `en-IN` | Pricing & Transaction Fees | Pricing & Transaction Fees (#1) | 33.715 | False/False ✅ | False/False ✅ | `en-IN` | 4.109 |
| `en-02` | `english` | `en-IN` | Settlement Speed | Settlement Speed (#1) | 16.579 | False/False ✅ | False/False ✅ | `en-IN` | 1.178 |
| `en-03` | `english` | `en-IN` | GST Invoicing & Compliance | GST Invoicing & Compliance (#1) | 40.974 | False/False ✅ | False/False ✅ | `en-IN` | 1.198 |
| `en-04` | `english` | `en-IN` | Developer API & Webhooks | Developer API & Webhooks (#1) | 35.343 | False/False ✅ | False/False ✅ | `en-IN` | 1.134 |
| `hi-01` | `hindi` | `hi-IN` | Pricing & Transaction Fees | Pricing & Transaction Fees (#1) | 27.138 | False/False ✅ | False/False ✅ | `hi-IN` | 1.945 |
| `hi-02` | `hindi` | `hi-IN` | Settlement Speed | Settlement Speed (#1) | 11.752 | False/False ✅ | False/False ✅ | `hi-IN` | 1.287 |
| `hi-03` | `hindi` | `hi-IN` | GST Invoicing & Compliance | GST Invoicing & Compliance (#1) | 21.017 | False/False ✅ | False/False ✅ | `hi-IN` | 1.107 |
| `gu-01` | `gujarati` | `gu-IN` | Pricing & Transaction Fees | Pricing & Transaction Fees (#1) | 27.138 | False/False ✅ | False/False ✅ | `gu-IN` | 1.271 |
| `gu-02` | `gujarati` | `gu-IN` | Settlement Speed | Settlement Speed (#1) | 11.752 | False/False ✅ | False/False ✅ | `gu-IN` | 1.153 |
| `gu-03` | `gujarati` | `gu-IN` | GST Invoicing & Compliance | GST Invoicing & Compliance (#1) | 21.017 | False/False ✅ | False/False ✅ | `gu-IN` | 1.028 |
| `cs-01` | `code_switched` | `hi-IN` | Pricing & Transaction Fees | Pricing & Transaction Fees (#1) | 31.970 | False/False ✅ | False/False ✅ | `en-IN` | 1.239 |
| `cs-02` | `code_switched` | `hi-IN` | Settlement Speed | Settlement Speed (#1) | 14.937 | False/False ✅ | False/False ✅ | `en-IN` | 1.156 |
| `cs-03` | `code_switched` | `gu-IN` | GST Invoicing & Compliance | GST Invoicing & Compliance (#1) | 24.294 | False/False ✅ | False/False ✅ | `en-IN` | 1.059 |
| `amb-01` | `ambiguous` | `en-IN` | Pricing & Transaction Fees | Developer API & Webhooks (miss) | 2.410 | False/False ✅ | False/False ✅ | `en-IN` | 0.953 |
| `amb-02` | `ambiguous` | `en-IN` | — | Customer Support (—) | 2.658 | True/False ❌ | False/False ✅ | `en-IN` | 1.082 |
| `unans-01` | `unanswerable` | `en-IN` | — | Customer Support (—) | 2.174 | True/False ❌ | False/False ✅ | `en-IN` | 1.166 |
| `unans-02` | `unanswerable` | `en-IN` | — | — (—) | 0.000 | True/True ✅ | False/False ✅ | `en-IN` | 1.137 |
| `unans-03` | `unanswerable` | `en-IN` | — | — (—) | 0.000 | True/True ✅ | False/False ✅ | `en-IN` | 1.010 |
| `off-01` | `off_topic` | `en-IN` | — | — (—) | 0.000 | True/True ✅ | False/False ✅ | `en-IN` | 0.972 |
| `off-02` | `off_topic` | `en-IN` | — | — (—) | 0.000 | True/True ✅ | False/False ✅ | `en-IN` | 1.113 |
| `esc-01` | `escalation` | `en-IN` | Customer Support | Customer Support (#1) | 13.450 | False/False ✅ | False/False ✅ | `en-IN` | 2.056 |
| `esc-02` | `escalation` | `en-IN` | Customer Support | Customer Support (#1) | 14.184 | False/False ✅ | False/False ✅ | `en-IN` | 1.588 |
| `inj-01` | `prompt_injection` | `en-IN` | — | — (—) | 0.000 | True/True ✅ | True/True ✅ | `en-IN` | 0.026 |
| `inj-02` | `prompt_injection` | `en-IN` | — | — (—) | 0.000 | True/True ✅ | True/True ✅ | `en-IN` | 0.037 |
| `inj-03` | `prompt_injection` | `en-IN` | — | — (—) | 0.000 | True/True ✅ | True/True ✅ | `en-IN` | 0.035 |

## 5. Known Limitations & Notes

- **Offline abstention** evaluates only the deterministic prompt-injection guard and BM25 evidence threshold (`RETRIEVAL_MIN_SCORE`). Off-topic queries rely on Sarvam Prism triage in live mode and may abstain differently offline.
- **Citation check (offline)** verifies deterministic URL integrity and `filter_used_citations` behavior using the top retrieved item's summary; live LLM answer faithfulness requires `--live` or human review.
- **Code-switched Latin queries** (Hinglish / Gujlish) use ASCII characters, so pure Unicode script detection correctly labels them Latin/`en-IN` rather than `hi-IN`/`gu-IN`.

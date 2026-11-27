#!/usr/bin/env python3
"""
GymRats Voice-of-Customer Engine — Stage 2: Strict-JSON Classification & Deterministic Digest
Reads `gymrats_reviews_clean.json`, classifies reviews in batches of 25 via Gemini or OpenAI
using strict Pydantic JSON schemas, performs ALL aggregation and counting deterministically in
Python, saves `gymrats_reviews_classified.json` and `weekly_digest.md` (Slack-formatted),
and optionally posts to Slack via `SLACK_WEBHOOK_URL`.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

import requests
from dotenv import load_dotenv
from pydantic import BaseModel, Field

CLEAN_INPUT_PATH = Path("gymrats_reviews_clean.json")
RAW_INPUT_PATH = Path("gymrats_reviews_raw.json")
CLASSIFIED_OUTPUT_PATH = Path("gymrats_reviews_classified.json")
DIGEST_OUTPUT_PATH = Path("weekly_digest.md")

BATCH_SIZE = 25
MAX_RETRIES = 3

CategoryType = Literal[
    "critical_bug",
    "retention_friction",
    "monetization_pro",
    "feature_request",
    "churn_signal",
    "praise_core_value",
]
SeverityType = Literal["low", "medium", "high", "critical"]
ChurnRiskType = Literal["none", "low", "medium", "high"]

CATEGORY_ORDER: list[CategoryType] = [
    "critical_bug",
    "churn_signal",
    "retention_friction",
    "monetization_pro",
    "feature_request",
    "praise_core_value",
]

CATEGORY_LABELS: dict[str, str] = {
    "critical_bug": "Critical Bug",
    "churn_signal": "Churn Signal",
    "retention_friction": "Retention Friction",
    "monetization_pro": "Monetization / Pro",
    "feature_request": "Feature Request",
    "praise_core_value": "Praise / Core Value",
}

CATEGORY_EMOJI: dict[str, str] = {
    "critical_bug": "🚨",
    "churn_signal": "⚠️",
    "retention_friction": "🧱",
    "monetization_pro": "💳",
    "feature_request": "💡",
    "praise_core_value": "💚",
}

SEVERITY_RANK: dict[str, int] = {"critical": 4, "high": 3, "medium": 2, "low": 1}
CHURN_RANK: dict[str, int] = {"high": 3, "medium": 2, "low": 1, "none": 0}


class ReviewClassification(BaseModel):
    review_id: str = Field(description="ID exato do review fornecido na entrada.")
    category: CategoryType = Field(
        description=(
            "Categoria principal: "
            "critical_bug (crash, falha bloqueante, erro de login/upload/sync, recurso quebrado), "
            "retention_friction (atrito de UX, confusão de fluxo, lentidão, notificação falha, uso difícil), "
            "monetization_pro (preço, paywall, GymRats Pro, cobrança, assinatura, recursos travados no pago), "
            "feature_request (pedido de nova funcionalidade ou melhoria específica), "
            "churn_signal (intenção explícita de parar de usar, desinstalar ou migrar para concorrente), "
            "praise_core_value (elogio ao valor central, motivação, grupos, desafios)."
        )
    )
    severity: SeverityType = Field(
        description=(
            "Severidade do impacto no usuário: critical (bloqueia uso principal/perda de dados/cobrança indevida), "
            "high (prejudica muito a experiência ou gera risco alto de abandono), "
            "medium (incômodo relevante ou pedido recorrente), "
            "low (elogio puro ou detalhe menor)."
        )
    )
    tags: list[str] = Field(
        min_length=1,
        max_length=4,
        description=(
            "1 a 4 tags curtas em snake_case minúsculo e inglês ou português padronizado "
            "(ex: login_error, photo_upload, apple_health_sync, paywall, challenge_reset, dark_mode, group_motivation)."
        ),
    )
    mentions_pro: bool = Field(
        description="True se o review mencionar assinatura, plano pago, Pro, paywall, preço, cobrança ou recursos pagos."
    )
    churn_risk: ChurnRiskType = Field(
        description="Risco de abandono do usuário: none, low, medium ou high."
    )
    concise_summary: str = Field(
        description="Resumo objetivo de 1 frase em português (máx. 140 caracteres) capturando a dor ou elogio central."
    )


class BatchClassification(BaseModel):
    classifications: list[ReviewClassification]


SYSTEM_PROMPT = """Você é um analista sênior de Product Operations / Voice of Customer especializado no app GymRats (desafios fitness em grupo, check-ins com foto, ranking, integração com Apple Health / Strava / Google Fit e plano pago GymRats Pro).

Sua tarefa é classificar EXATAMENTE cada review recebido no lote, retornando JSON estrito conforme o schema.

Regras obrigatórias:
1. Retorne exatamente 1 objeto de classificação para CADA `review_id` presente na entrada, preservando `review_id` idêntico ao recebido.
2. Escolha a categoria principal mais precisa entre:
   - `critical_bug`: erro técnico bloqueante, app fechando/travando, falha ao logar, não consegue postar treino/foto, sincronização quebrada, recurso sumiu ou parou de funcionar.
   - `retention_friction`: fricção recorrente de UX/navegação, lentidão, regras confusas, dificuldade no uso diário sem ser crash total.
   - `monetization_pro`: foco em preço, assinatura, paywall, recursos movidos para o Pro, cobrança ou cancelamento de plano.
   - `feature_request`: sugestão de funcionalidade nova ou evolução (ex: integração específica, editar treino, mais métricas, modo offline, etc.).
   - `churn_signal`: usuário afirma explicitamente que vai sair, desinstalar, abandonar o app ou migrar para outro app.
   - `praise_core_value`: elogio predominante ao valor central (motivação com amigos, constância, gamificação).
3. `mentions_pro` deve ser `true` sempre que houver menção a plano pago, Pro, assinatura, mensalidade, cobrança, paywall ou limitação gratuita vs paga.
4. `tags` deve conter de 1 a 4 tags curtas em `snake_case` minúsculo (sem espaços, sem acentos), reutilizando termos consistentes entre reviews semelhantes (ex: `apple_health_sync`, `strava_sync`, `photo_upload`, `login_error`, `crash`, `ui_navigation`, `paywall`, `pro_pricing`, `notifications`, `challenge_rules`, `edit_workout`, `group_motivation`).
5. `concise_summary` deve ser em português claro, direto e factual (1 frase curta).
6. Não invente informações que não estejam no review.
"""


def normalize_tag(tag: str) -> str:
    cleaned = tag.strip().lower()
    cleaned = re.sub(r"[^a-z0-9_]+", "_", cleaned)
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    return cleaned or "other"


GEMINI_FALLBACK_MODELS = [
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
]


def detect_provider() -> tuple[str, str, str]:
    """Return (provider, api_key, model_name) from environment variables."""
    pref = (os.getenv("LLM_PROVIDER") or "auto").strip().lower()
    gemini_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    openai_key = (os.getenv("OPENAI_API_KEY") or "").strip()
    gemini_model = (os.getenv("GEMINI_MODEL") or "gemini-3.6-flash").strip()
    openai_model = (os.getenv("OPENAI_MODEL") or "gpt-4o-mini").strip()

    if pref == "gemini":
        if not gemini_key:
            raise RuntimeError("LLM_PROVIDER=gemini definido, mas GEMINI_API_KEY está vazia no .env.")
        return ("gemini", gemini_key, gemini_model)

    if pref == "openai":
        if not openai_key:
            raise RuntimeError("LLM_PROVIDER=openai definido, mas OPENAI_API_KEY está vazia no .env.")
        return ("openai", openai_key, openai_model)

    # Auto mode: prefer Gemini if present, else OpenAI
    if gemini_key:
        return ("gemini", gemini_key, gemini_model)
    if openai_key:
        return ("openai", openai_key, openai_model)

    raise RuntimeError(
        "Nenhuma chave de API encontrada. Crie o arquivo `.env` a partir de `.env.example` "
        "e preencha `GEMINI_API_KEY` ou `OPENAI_API_KEY`."
    )


def _build_batch_user_prompt(batch: list[dict[str, Any]]) -> str:
    compact_items = [
        {
            "review_id": str(r["id"]),
            "store": r.get("store"),
            "rating": r.get("rating"),
            "app_version": r.get("app_version"),
            "date": r.get("date"),
            "text": r.get("text"),
        }
        for r in batch
    ]
    return (
        f"Classifique os {len(compact_items)} reviews abaixo do app GymRats (BR). "
        "Retorne exatamente um item por review_id.\n\n"
        + json.dumps(compact_items, ensure_ascii=False, indent=2)
    )


def classify_batch_gemini(
    client: Any, model: str, batch: list[dict[str, Any]]
) -> list[ReviewClassification]:
    from google.genai import types

    prompt = _build_batch_user_prompt(batch)
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.1,
            response_mime_type="application/json",
            response_schema=BatchClassification,
        ),
    )

    if getattr(response, "parsed", None) is not None:
        parsed = response.parsed
        if isinstance(parsed, BatchClassification):
            return parsed.classifications
        return BatchClassification.model_validate(parsed).classifications

    raw_text = (response.text or "").strip()
    if not raw_text:
        raise ValueError("Gemini retornou resposta vazia.")
    return BatchClassification.model_validate_json(raw_text).classifications


def classify_batch_openai(
    client: Any, model: str, batch: list[dict[str, Any]]
) -> list[ReviewClassification]:
    prompt = _build_batch_user_prompt(batch)
    completion = client.chat.completions.parse(
        model=model,
        temperature=0.1,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        response_format=BatchClassification,
    )
    parsed = completion.choices[0].message.parsed
    if parsed is None:
        raise ValueError("OpenAI não retornou payload estruturado válido.")
    return parsed.classifications


def classify_batch_with_retries(
    provider: str,
    client: Any,
    model: str,
    batch: list[dict[str, Any]],
) -> dict[str, ReviewClassification]:
    """Classify a batch with retry, Gemini fallback on 503/404, and missing-ID recovery."""
    expected_ids = [str(r["id"]) for r in batch]
    expected_set = set(expected_ids)
    collected: dict[str, ReviewClassification] = {}

    if provider == "gemini":
        candidate_models = list(dict.fromkeys([model, *GEMINI_FALLBACK_MODELS]))
    else:
        candidate_models = [model]

    model_idx = 0
    pending = list(batch)
    for attempt in range(1, MAX_RETRIES + 1):
        active_model = candidate_models[min(model_idx, len(candidate_models) - 1)]
        try:
            if provider == "gemini":
                results = classify_batch_gemini(client, active_model, pending)
            else:
                results = classify_batch_openai(client, active_model, pending)

            for item in results:
                rid = str(item.review_id).strip()
                if rid in expected_set and rid not in collected:
                    item.tags = list(dict.fromkeys(normalize_tag(t) for t in item.tags))[:4]
                    collected[rid] = item

            missing_ids = [rid for rid in expected_ids if rid not in collected]
            if not missing_ids:
                return collected

            print(
                f"  [!] Tentativa {attempt}: {len(missing_ids)} review(s) ausente(s) na resposta; "
                "reprocessando apenas os faltantes..."
            )
            pending = [r for r in batch if str(r["id"]) in set(missing_ids)]
        except Exception as exc:
            err_str = str(exc)
            if provider == "gemini" and ("503" in err_str or "404" in err_str or "UNAVAILABLE" in err_str):
                if model_idx + 1 < len(candidate_models):
                    model_idx += 1
                    next_model = candidate_models[model_idx]
                    print(
                        f"  [!] Modelo `{active_model}` indisponível ({err_str[:80]}). "
                        f"Alternando para fallback `{next_model}`..."
                    )
                    continue
            if attempt == MAX_RETRIES:
                raise RuntimeError(
                    f"Falha ao classificar lote após {MAX_RETRIES} tentativas: {exc}"
                ) from exc
            sleep_s = 2 ** attempt
            print(f"  [!] Erro na tentativa {attempt}/{MAX_RETRIES}: {exc}. Aguardando {sleep_s}s...")
            time.sleep(sleep_s)

    still_missing = [rid for rid in expected_ids if rid not in collected]
    if still_missing:
        raise RuntimeError(
            f"Não foi possível classificar todos os reviews do lote. Faltando IDs: {still_missing}"
        )
    return collected


def compute_raw_stats_deterministic(raw_reviews: list[dict[str, Any]]) -> dict[str, Any]:
    """Recompute raw store stats deterministically from raw reviews."""
    by_store: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in raw_reviews:
        by_store[str(r.get("store") or "unknown")].append(r)

    def _stats(items: list[dict[str, Any]]) -> dict[str, Any]:
        total = len(items)
        if total == 0:
            return {
                "total": 0,
                "avg_rating": 0.0,
                "low_rating_1_2_count": 0,
                "low_rating_1_2_pct": 0.0,
                "rating_distribution": {str(i): 0 for i in range(1, 6)},
            }
        ratings = [int(x["rating"]) for x in items]
        low = sum(1 for v in ratings if v in (1, 2))
        dist = Counter(ratings)
        return {
            "total": total,
            "avg_rating": round(sum(ratings) / total, 2),
            "low_rating_1_2_count": low,
            "low_rating_1_2_pct": round((low / total) * 100, 2),
            "rating_distribution": {str(i): dist.get(i, 0) for i in range(1, 6)},
        }

    return {
        "google_play": _stats(by_store.get("google_play", [])),
        "app_store": _stats(by_store.get("app_store", [])),
        "overall": _stats(raw_reviews),
    }


def aggregate_deterministic(
    enriched_reviews: list[dict[str, Any]],
    raw_stats: dict[str, Any],
) -> dict[str, Any]:
    """Perform 100% deterministic Python counting, percentages, cross-tabs, and ranking."""
    total_clean = len(enriched_reviews)
    pct = lambda n, denom: round((n / denom) * 100, 1) if denom else 0.0

    category_counts = Counter(r["classification"]["category"] for r in enriched_reviews)
    severity_counts = Counter(r["classification"]["severity"] for r in enriched_reviews)
    churn_counts = Counter(r["classification"]["churn_risk"] for r in enriched_reviews)
    tag_counts = Counter(
        tag
        for r in enriched_reviews
        for tag in r["classification"]["tags"]
    )
    negative_tag_counts = Counter(
        tag
        for r in enriched_reviews
        if r["classification"]["category"] != "praise_core_value"
        for tag in r["classification"]["tags"]
    )

    by_store_cat: dict[str, Counter[str]] = defaultdict(Counter)
    by_store_counts = Counter()
    for r in enriched_reviews:
        store = r["store"]
        by_store_counts[store] += 1
        by_store_cat[store][r["classification"]["category"]] += 1

    pro_reviews = [r for r in enriched_reviews if r["classification"]["mentions_pro"]]
    pro_low_rating = [r for r in pro_reviews if int(r["rating"]) in (1, 2)]
    pro_by_cat = Counter(r["classification"]["category"] for r in pro_reviews)

    high_churn_reviews = [
        r for r in enriched_reviews if r["classification"]["churn_risk"] == "high"
    ]
    med_high_churn_reviews = [
        r for r in enriched_reviews if r["classification"]["churn_risk"] in ("high", "medium")
    ]

    # App version hotspots for critical_bug or 1-2 star reviews
    version_bug_counts: Counter[tuple[str, str]] = Counter()
    for r in enriched_reviews:
        ver = (r.get("app_version") or "desconhecida").strip()
        if r["classification"]["category"] == "critical_bug" or int(r["rating"]) in (1, 2):
            version_bug_counts[(r["store"], ver)] += 1

    def _priority_sort_key(r: dict[str, Any]) -> tuple[int, int, int, int, str]:
        c = r["classification"]
        return (
            SEVERITY_RANK.get(c["severity"], 0),
            CHURN_RANK.get(c["churn_risk"], 0),
            int(r.get("thumbs_up") or 0),
            5 - int(r.get("rating") or 5),
            str(r.get("date") or ""),
        )

    highlights: dict[str, list[dict[str, Any]]] = {}
    for cat in CATEGORY_ORDER:
        cat_items = [r for r in enriched_reviews if r["classification"]["category"] == cat]
        if cat == "praise_core_value":
            cat_items.sort(
                key=lambda r: (int(r.get("rating") or 0), int(r.get("thumbs_up") or 0), str(r.get("date") or "")),
                reverse=True,
            )
        else:
            cat_items.sort(key=_priority_sort_key, reverse=True)
        highlights[cat] = cat_items[:5]

    return {
        "raw_stats": raw_stats,
        "clean_total": total_clean,
        "clean_by_store": dict(by_store_counts),
        "categories": {
            cat: {
                "count": category_counts.get(cat, 0),
                "pct": pct(category_counts.get(cat, 0), total_clean),
                "google_play": by_store_cat["google_play"].get(cat, 0),
                "app_store": by_store_cat["app_store"].get(cat, 0),
            }
            for cat in CATEGORY_ORDER
        },
        "severities": {
            sev: {
                "count": severity_counts.get(sev, 0),
                "pct": pct(severity_counts.get(sev, 0), total_clean),
            }
            for sev in ("critical", "high", "medium", "low")
        },
        "churn_risk": {
            lvl: {
                "count": churn_counts.get(lvl, 0),
                "pct": pct(churn_counts.get(lvl, 0), total_clean),
            }
            for lvl in ("high", "medium", "low", "none")
        },
        "churn_high_plus_medium": {
            "count": len(med_high_churn_reviews),
            "pct": pct(len(med_high_churn_reviews), total_clean),
        },
        "mentions_pro": {
            "count": len(pro_reviews),
            "pct": pct(len(pro_reviews), total_clean),
            "low_rating_1_2_count": len(pro_low_rating),
            "by_category": dict(pro_by_cat.most_common()),
        },
        "top_tags_all": tag_counts.most_common(12),
        "top_tags_friction": negative_tag_counts.most_common(12),
        "version_hotspots": [
            {"store": store, "version": ver, "issues": cnt}
            for (store, ver), cnt in version_bug_counts.most_common(8)
        ],
        "high_churn_count": len(high_churn_reviews),
        "highlights": highlights,
    }


def _store_badge(store: str) -> str:
    return "Android" if store == "google_play" else "iOS"


def _fmt_date(iso_str: str | None) -> str:
    if not iso_str:
        return "n/d"
    return str(iso_str)[:10]


def render_weekly_digest_markdown(
    agg: dict[str, Any],
    metadata: dict[str, Any],
    provider: str,
    model: str,
) -> str:
    """Render Slack-ready Weekly Product Feedback Digest in Markdown."""
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    raw = agg["raw_stats"]
    gp_raw = raw["google_play"]
    ios_raw = raw["app_store"]
    ov_raw = raw["overall"]

    lines: list[str] = [
        "# 🐀 GymRats — Weekly Product Feedback Digest (BR)",
        f"_Gerado em {now_str} | Classificação IA: `{provider}/{model}` | Agregação 100% determinística em Python_",
        "",
        "---",
        "",
        "## 📊 1. Pulso Geral das Lojas (Base Bruta — Pré-Filtro)",
        f"- **Consolidado BR:** **{ov_raw['total']} reviews** | Nota média **{ov_raw['avg_rating']:.2f}★** | 1–2★: **{ov_raw['low_rating_1_2_count']} ({ov_raw['low_rating_1_2_pct']:.1f}%)**",
        f"- **Google Play BR:** **{gp_raw['total']} reviews** | Nota média **{gp_raw['avg_rating']:.2f}★** | 1–2★: **{gp_raw['low_rating_1_2_count']} ({gp_raw['low_rating_1_2_pct']:.1f}%)**",
        f"- **App Store BR:** **{ios_raw['total']} reviews** | Nota média **{ios_raw['avg_rating']:.2f}★** | 1–2★: **{ios_raw['low_rating_1_2_count']} ({ios_raw['low_rating_1_2_pct']:.1f}%)**",
        (
            f"- **Amostra analisada (>= {metadata.get('clean_filter_min_chars', 15)} chars):** "
            f"**{agg['clean_total']} reviews** "
            f"(Android: {agg['clean_by_store'].get('google_play', 0)} | iOS: {agg['clean_by_store'].get('app_store', 0)})"
        ),
        "",
        "---",
        "",
        "## 🧭 2. Distribuição por Categoria de Produto",
        "| Categoria | Total | % | Android | iOS |",
        "|---|---:|---:|---:|---:|",
    ]

    for cat in CATEGORY_ORDER:
        c = agg["categories"][cat]
        emoji = CATEGORY_EMOJI[cat]
        label = CATEGORY_LABELS[cat]
        lines.append(
            f"| {emoji} **{label}** (`{cat}`) | {c['count']} | {c['pct']:.1f}% | {c['google_play']} | {c['app_store']} |"
        )

    sev = agg["severities"]
    ch = agg["churn_risk"]
    pro = agg["mentions_pro"]
    lines.extend(
        [
            "",
            "## 🔥 3. Sinais de Risco, Severidade & Monetização (Pro)",
            (
                f"- **Severidade:** "
                f"🔴 Critical: **{sev['critical']['count']}** ({sev['critical']['pct']:.1f}%) | "
                f"🟠 High: **{sev['high']['count']}** ({sev['high']['pct']:.1f}%) | "
                f"🟡 Medium: **{sev['medium']['count']}** ({sev['medium']['pct']:.1f}%) | "
                f"🟢 Low: **{sev['low']['count']}** ({sev['low']['pct']:.1f}%)"
            ),
            (
                f"- **Radar de Churn:** "
                f"Alto: **{ch['high']['count']}** ({ch['high']['pct']:.1f}%) | "
                f"Médio: **{ch['medium']['count']}** ({ch['medium']['pct']:.1f}%) | "
                f"**Alto + Médio: {agg['churn_high_plus_medium']['count']} ({agg['churn_high_plus_medium']['pct']:.1f}%)**"
            ),
            (
                f"- **Menções ao GymRats Pro / Monetização:** "
                f"**{pro['count']} reviews ({pro['pct']:.1f}%)** "
                f"({pro['low_rating_1_2_count']} com nota 1–2★)"
            ),
            "",
            "## 🏷️ 4. Top Tags de Fricção / Problemas",
        ]
    )

    if agg["top_tags_friction"]:
        tag_str = " · ".join(f"`{tag}` ({cnt})" for tag, cnt in agg["top_tags_friction"][:10])
        lines.append(f"- {tag_str}")
    else:
        lines.append("- Nenhuma tag de fricção registrada.")

    lines.extend(["", "## 📱 5. Versões com Mais Incidentes (Bugs Críticos ou 1–2★)"])
    if agg["version_hotspots"]:
        for h in agg["version_hotspots"][:6]:
            lines.append(
                f"- **{_store_badge(h['store'])} `v{h['version']}`**: {h['issues']} ocorrências"
            )
    else:
        lines.append("- Sem concentração relevante por versão.")

    lines.extend(["", "---", "", "## 🗣️ 6. Evidências Priorizadas por Categoria"])

    sections_to_show = [
        ("critical_bug", "🚨 Bugs Críticos (P0/P1)"),
        ("churn_signal", "⚠️ Sinais de Churn"),
        ("retention_friction", "🧱 Fricção de Retenção / UX"),
        ("monetization_pro", "💳 Monetização & GymRats Pro"),
        ("feature_request", "💡 Principais Pedidos de Feature"),
        ("praise_core_value", "💚 Elogios ao Valor Central"),
    ]

    for cat_key, heading in sections_to_show:
        items = agg["highlights"].get(cat_key, [])
        lines.append("")
        lines.append(f"### {heading} ({agg['categories'][cat_key]['count']} reviews)")
        if not items:
            lines.append("_Nenhum review nesta categoria._")
            continue
        for r in items:
            c = r["classification"]
            quote = (r.get("text") or "").replace("\n", " ").strip()
            if len(quote) > 220:
                quote = quote[:217].rstrip() + "..."
            tags_fmt = ", ".join(f"`{t}`" for t in c["tags"])
            pro_flag = " | 💳 Pro" if c["mentions_pro"] else ""
            ver = r.get("app_version") or "n/d"
            lines.append(
                f"- **[{_store_badge(r['store'])} | {r['rating']}★ | v{ver} | {_fmt_date(r.get('date'))} | "
                f"sev:{c['severity']} | churn:{c['churn_risk']}{pro_flag}]** "
                f"{c['concise_summary']} ({tags_fmt})\n"
                f"  > \"{quote}\""
            )

    lines.append("")
    return "\n".join(lines)


def markdown_to_slack_mrkdwn(md: str) -> str:
    """Convert basic Markdown headers/bold to Slack mrkdwn syntax."""
    out_lines: list[str] = []
    for line in md.splitlines():
        if line.startswith("# "):
            out_lines.append(f"*{line[2:].strip()}*")
        elif line.startswith("## "):
            out_lines.append(f"\n*{line[3:].strip()}*")
        elif line.startswith("### "):
            out_lines.append(f"*{line[4:].strip()}*")
        elif line.strip() == "---":
            out_lines.append("────────────────────────")
        else:
            # Convert **bold** to *bold*
            converted = re.sub(r"\*\*(.+?)\*\*", r"*\1*", line)
            out_lines.append(converted)
    return "\n".join(out_lines)


def send_to_slack(webhook_url: str, digest_md: str) -> None:
    """Post the digest to Slack Incoming Webhook, chunking blocks safely under 2900 chars."""
    slack_text = markdown_to_slack_mrkdwn(digest_md)
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for line in slack_text.splitlines():
        line_len = len(line) + 1
        if current and current_len + line_len > 2800:
            chunks.append("\n".join(current))
            current = [line]
            current_len = line_len
        else:
            current.append(line)
            current_len += line_len
    if current:
        chunks.append("\n".join(current))

    blocks = [
        {"type": "section", "text": {"type": "mrkdwn", "text": chunk}}
        for chunk in chunks[:45]  # Slack max 50 blocks per message
    ]

    payload = {
        "text": "GymRats — Weekly Product Feedback Digest (BR)",
        "blocks": blocks,
    }
    resp = requests.post(webhook_url, json=payload, timeout=20)
    resp.raise_for_status()


def load_reviews_file(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if not path.exists():
        raise FileNotFoundError(
            f"Arquivo `{path}` não encontrado. Execute `extract_reviews.py` primeiro."
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return ({}, data)
    return (data.get("metadata", {}), data.get("reviews", []))


def main() -> int:
    load_dotenv()

    print("=== GymRats Voice-of-Customer Engine — Etapa 2: Classificação & Digest ===\n")

    provider, api_key, model = detect_provider()
    print(f"[1/5] Provedor de IA selecionado: {provider} ({model})")

    metadata, clean_reviews = load_reviews_file(CLEAN_INPUT_PATH)
    if not clean_reviews:
        raise RuntimeError("`gymrats_reviews_clean.json` não contém reviews para classificar.")

    # Always compute raw stats deterministically from gymrats_reviews_raw.json if available
    if RAW_INPUT_PATH.exists():
        raw_meta, raw_reviews = load_reviews_file(RAW_INPUT_PATH)
        raw_stats = compute_raw_stats_deterministic(raw_reviews)
        if not metadata:
            metadata = raw_meta
    else:
        raw_stats = metadata.get("raw_stats") or compute_raw_stats_deterministic(clean_reviews)

    print(f"[2/5] {len(clean_reviews)} reviews limpos carregados. Lotes de {BATCH_SIZE}...")

    if provider == "gemini":
        from google import genai

        client = genai.Client(api_key=api_key)
    else:
        from openai import OpenAI

        client = OpenAI(api_key=api_key)

    total_batches = (len(clean_reviews) + BATCH_SIZE - 1) // BATCH_SIZE
    classifications_by_id: dict[str, ReviewClassification] = {}

    for batch_idx in range(total_batches):
        start = batch_idx * BATCH_SIZE
        end = min(start + BATCH_SIZE, len(clean_reviews))
        batch = clean_reviews[start:end]
        print(f"  -> Classificando lote {batch_idx + 1}/{total_batches} ({len(batch)} reviews)...")
        batch_map = classify_batch_with_retries(provider, client, model, batch)
        classifications_by_id.update(batch_map)

    print(f"[3/5] Classificação concluída: {len(classifications_by_id)}/{len(clean_reviews)} reviews.")

    enriched_reviews: list[dict[str, Any]] = []
    for r in clean_reviews:
        rid = str(r["id"])
        cls = classifications_by_id[rid]
        enriched_reviews.append({**r, "classification": cls.model_dump()})

    print("[4/5] Executando agregação e contagem 100% determinística em Python...")
    agg = aggregate_deterministic(enriched_reviews, raw_stats)

    classified_payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "provider": provider,
        "model": model,
        "metadata": metadata,
        "aggregation": {k: v for k, v in agg.items() if k != "highlights"},
        "reviews": enriched_reviews,
    }
    CLASSIFIED_OUTPUT_PATH.write_text(
        json.dumps(classified_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    digest_md = render_weekly_digest_markdown(agg, metadata, provider, model)
    DIGEST_OUTPUT_PATH.write_text(digest_md, encoding="utf-8")
    print(f"  -> Salvo: {CLASSIFIED_OUTPUT_PATH.resolve()}")
    print(f"  -> Salvo: {DIGEST_OUTPUT_PATH.resolve()}")

    webhook_url = (os.getenv("SLACK_WEBHOOK_URL") or "").strip()
    if webhook_url:
        print("[5/5] SLACK_WEBHOOK_URL detectada. Enviando digest para o Slack...")
        send_to_slack(webhook_url, digest_md)
        print("  -> Digest enviado ao Slack com sucesso!")
    else:
        print("[5/5] SLACK_WEBHOOK_URL vazia — envio ao Slack ignorado (digest salvo em weekly_digest.md).")

    print("\n=== Resumo Determinístico ===")
    for cat in CATEGORY_ORDER:
        c = agg["categories"][cat]
        print(f"- {cat:20s}: {c['count']:3d} ({c['pct']:5.1f}%) [GP={c['google_play']}, iOS={c['app_store']}]")
    print(
        f"- mentions_pro        : {agg['mentions_pro']['count']:3d} ({agg['mentions_pro']['pct']:5.1f}%)"
    )
    print(
        f"- churn high + medium : {agg['churn_high_plus_medium']['count']:3d} "
        f"({agg['churn_high_plus_medium']['pct']:5.1f}%)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

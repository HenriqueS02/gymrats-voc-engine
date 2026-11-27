#!/usr/bin/env python3
"""
GymRats Voice-of-Customer Engine — Stage 1: Real Review Extraction
Extracts recent PT-BR / Brazil reviews from Google Play and Apple App Store,
computes raw store-level statistics before filtering, and outputs:
  - gymrats_reviews_raw.json   (all extracted reviews + metadata & raw stats)
  - gymrats_reviews_clean.json (reviews with >= 15 characters for product analysis)
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
from google_play_scraper import Sort, app as gp_app_details, reviews as gp_reviews, search as gp_search

APP_QUERY = "GymRats"
GOOGLE_PLAY_COUNT = 120
APP_STORE_PAGES = (1, 2)
MIN_CLEAN_CHARS = 15

RAW_OUTPUT_PATH = Path("gymrats_reviews_raw.json")
CLEAN_OUTPUT_PATH = Path("gymrats_reviews_clean.json")

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
}
ITUNES_HEADERS = {
    "Accept": "application/json",
}


def _score_candidate(title: str, developer: str, app_id: str) -> int:
    title_l = title.lower()
    dev_l = developer.lower()
    id_l = app_id.lower()

    score = 0
    if title_l == "gymrats" or title_l.startswith("gymrats:") or title_l.startswith("gymrats ") or title_l.startswith("gymrats ·"):
        score += 100
    elif "gymrats" in title_l:
        score += 60
    if "gymrats" in dev_l or "avocado apps" in dev_l:
        score += 40
    if "gymrats" in id_l:
        score += 30
    return score


def _resolve_gp_app_id_fallback(query: str, title: str, developer: str) -> str | None:
    """Resolve appId when google-play-scraper returns appId=None on featured hero cards."""
    # Strategy 1: refine query using developer + query so Google Play returns standard list items
    if developer:
        refined = gp_search(f"{developer} {query}", lang="pt", country="br", n_hits=10)
        for item in refined:
            app_id = (item.get("appId") or "").strip()
            item_title = (item.get("title") or "").strip()
            item_dev = (item.get("developer") or "").strip()
            if app_id and _score_candidate(item_title, item_dev, app_id) >= 100:
                return app_id

    # Strategy 2: inspect Google Play web search HTML for /store/apps/details?id=...
    resp = requests.get(
        "https://play.google.com/store/search",
        params={"q": query, "c": "apps", "hl": "pt", "gl": "br"},
        headers=BROWSER_HEADERS,
        timeout=20,
    )
    resp.raise_for_status()
    candidate_ids = list(dict.fromkeys(re.findall(r"/store/apps/details\?id=([a-zA-Z0-9_.]+)", resp.text)))
    for cid in candidate_ids[:8]:
        try:
            details = gp_app_details(cid, lang="pt", country="br")
        except Exception:
            continue
        if _score_candidate(
            (details.get("title") or "").strip(),
            (details.get("developer") or "").strip(),
            cid,
        ) >= 100:
            return cid
    return None


def find_google_play_app(query: str = APP_QUERY) -> dict[str, Any]:
    """Search Google Play BR for GymRats and validate the matched app."""
    results = gp_search(query, lang="pt", country="br", n_hits=10)
    if not results:
        raise RuntimeError(f"Nenhum app encontrado na Google Play BR para '{query}'.")

    scored: list[tuple[int, dict[str, Any]]] = []
    for item in results:
        title = (item.get("title") or "").strip()
        developer = (item.get("developer") or "").strip()
        app_id = (item.get("appId") or "").strip()
        score = _score_candidate(title, developer, app_id)
        scored.append((score, item))

    scored.sort(key=lambda x: x[0], reverse=True)
    best_score, best = scored[0]

    if best_score == 0:
        candidates = [(r.get("appId"), r.get("title"), r.get("developer")) for r in results[:5]]
        raise RuntimeError(
            f"Nenhum resultado da Google Play BR validado como GymRats. Candidatos: {candidates}"
        )

    app_id = (best.get("appId") or "").strip() or None
    title = (best.get("title") or "").strip()
    developer = (best.get("developer") or "").strip()

    if not app_id:
        print(
            f"  [!] Resultado destacado veio com appId=None para '{title}' ({developer}). "
            "Resolvendo appId automaticamente..."
        )
        app_id = _resolve_gp_app_id_fallback(query, title, developer)
        if not app_id:
            raise RuntimeError(
                f"Não foi possível resolver o appId da Google Play BR para '{title}' ({developer})."
            )

    # Validate final appId against Google Play app details endpoint
    details = gp_app_details(app_id, lang="pt", country="br")
    return {
        "app_id": app_id,
        "title": details.get("title") or title,
        "developer": details.get("developer") or developer,
        "score": details.get("score") or best.get("score"),
        "ratings": details.get("ratings"),
    }


def extract_google_play_reviews(app_id: str, count: int = GOOGLE_PLAY_COUNT) -> list[dict[str, Any]]:
    """Fetch the most recent Google Play BR reviews and normalize fields."""
    raw_items, _ = gp_reviews(
        app_id,
        lang="pt",
        country="br",
        sort=Sort.NEWEST,
        count=count,
    )

    normalized: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for item in raw_items:
        review_id = str(item.get("reviewId") or "").strip()
        if not review_id or review_id in seen_ids:
            continue
        seen_ids.add(review_id)

        dt = item.get("at")
        if isinstance(dt, datetime):
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            date_iso = dt.isoformat()
        else:
            date_iso = str(dt) if dt else None

        app_version = item.get("appVersion") or item.get("reviewCreatedVersion") or None
        text = (item.get("content") or "").strip()
        rating = int(item.get("score") or 0)
        thumbs_up = int(item.get("thumbsUpCount") or 0)

        normalized.append(
            {
                "id": review_id,
                "store": "google_play",
                "rating": rating,
                "date": date_iso,
                "app_version": app_version,
                "thumbs_up": thumbs_up,
                "text": text,
            }
        )

    return normalized


def find_app_store_app(query: str = APP_QUERY) -> dict[str, Any]:
    """Search iTunes Search API (BR, software) for GymRats and validate match."""
    url = "https://itunes.apple.com/search"
    params = {
        "term": query,
        "country": "br",
        "entity": "software",
        "limit": 10,
    }
    resp = requests.get(url, params=params, headers=ITUNES_HEADERS, timeout=20)
    resp.raise_for_status()
    payload = resp.json()
    results = payload.get("results", [])
    if not results:
        raise RuntimeError(f"Nenhum app encontrado na iTunes Search API BR para '{query}'.")

    scored: list[tuple[int, dict[str, Any]]] = []
    for item in results:
        track_name = (item.get("trackName") or "").strip()
        seller_name = (item.get("sellerName") or item.get("artistName") or "").strip()
        bundle_id = (item.get("bundleId") or "").strip()
        score = _score_candidate(track_name, seller_name, bundle_id)
        scored.append((score, item))

    scored.sort(key=lambda x: x[0], reverse=True)
    best_score, best = scored[0]

    if best_score == 0:
        candidates = [
            (r.get("trackId"), r.get("trackName"), r.get("sellerName")) for r in results[:5]
        ]
        raise RuntimeError(
            f"Nenhum resultado da App Store BR validado como GymRats. Candidatos: {candidates}"
        )

    return {
        "track_id": str(best["trackId"]),
        "track_name": best.get("trackName"),
        "seller_name": best.get("sellerName") or best.get("artistName"),
        "bundle_id": best.get("bundleId"),
        "average_user_rating": best.get("averageUserRating"),
        "user_rating_count": best.get("userRatingCount"),
    }


def _extract_label(obj: Any) -> str | None:
    if isinstance(obj, dict):
        val = obj.get("label")
        return str(val).strip() if val is not None else None
    if obj is not None:
        return str(obj).strip()
    return None


def extract_app_store_reviews(
    track_id: str, pages: tuple[int, ...] = APP_STORE_PAGES
) -> list[dict[str, Any]]:
    """Fetch public RSS reviews from App Store BR for the given pages and normalize."""
    normalized: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for page in pages:
        # Apple BR RSS can return empty stubs with spoofed browser UAs or lowercase sortby
        candidate_urls = [
            f"https://itunes.apple.com/br/rss/customerreviews/page={page}/id={track_id}/sortBy=mostRecent/json?l=pt",
            f"https://itunes.apple.com/br/rss/customerreviews/page={page}/id={track_id}/sortby=mostrecent/json?l=pt",
            f"https://itunes.apple.com/br/rss/customerreviews/page={page}/id={track_id}/sortBy=mostRecent/json",
            f"https://itunes.apple.com/br/rss/customerreviews/page={page}/id={track_id}/sortby=mostrecent/json",
        ]
        entries: list[dict[str, Any]] = []
        for url in candidate_urls:
            resp = requests.get(url, headers=ITUNES_HEADERS, timeout=20)
            resp.raise_for_status()
            data = resp.json()
            feed = data.get("feed", {})
            raw_entries = feed.get("entry", [])
            if isinstance(raw_entries, dict):
                raw_entries = [raw_entries]
            if raw_entries:
                entries = raw_entries
                break

        if not entries:
            print(f"[App Store] Página {page} não retornou reviews.")
            continue

        page_count = 0
        for entry in entries:
            # Skip non-review metadata entry if present (lacks im:rating)
            rating_str = _extract_label(entry.get("im:rating"))
            if not rating_str:
                continue

            review_id = _extract_label(entry.get("id")) or ""
            if not review_id or review_id in seen_ids:
                continue
            seen_ids.add(review_id)

            title = _extract_label(entry.get("title")) or ""
            content = _extract_label(entry.get("content")) or ""
            if title and content:
                if title.lower() in content.lower():
                    text = content
                else:
                    text = f"{title} — {content}"
            else:
                text = content or title

            rating = int(rating_str)
            date_iso = _extract_label(entry.get("updated"))
            app_version = _extract_label(entry.get("im:version"))
            vote_sum_str = _extract_label(entry.get("im:voteSum")) or "0"
            try:
                thumbs_up = int(vote_sum_str)
            except ValueError:
                thumbs_up = 0

            normalized.append(
                {
                    "id": review_id,
                    "store": "app_store",
                    "rating": rating,
                    "date": date_iso,
                    "app_version": app_version,
                    "thumbs_up": thumbs_up,
                    "text": text.strip(),
                }
            )
            page_count += 1

        print(f"[App Store] Página {page}: {page_count} reviews extraídos.")

    return normalized


def compute_store_stats(items: list[dict[str, Any]]) -> dict[str, Any]:
    """Deterministically compute raw stats (total, avg rating, % 1-2 stars, distribution)."""
    total = len(items)
    if total == 0:
        return {
            "total": 0,
            "avg_rating": 0.0,
            "low_rating_1_2_count": 0,
            "low_rating_1_2_pct": 0.0,
            "rating_distribution": {str(i): 0 for i in range(1, 6)},
        }

    ratings = [int(r["rating"]) for r in items]
    avg_rating = round(sum(ratings) / total, 2)
    low_count = sum(1 for r in ratings if r in (1, 2))
    low_pct = round((low_count / total) * 100, 2)
    dist = Counter(ratings)

    return {
        "total": total,
        "avg_rating": avg_rating,
        "low_rating_1_2_count": low_count,
        "low_rating_1_2_pct": low_pct,
        "rating_distribution": {str(i): dist.get(i, 0) for i in range(1, 6)},
    }


def main() -> int:
    print("=== GymRats Voice-of-Customer Engine — Etapa 1: Extração Real ===\n")

    # 1. Google Play BR
    print("[1/4] Buscando GymRats na Google Play BR...")
    gp_app = find_google_play_app(APP_QUERY)
    print(
        f"  -> Encontrado: appId={gp_app['app_id']} | "
        f"title='{gp_app['title']}' | developer='{gp_app['developer']}'"
    )

    print(f"[2/4] Extraindo últimos {GOOGLE_PLAY_COUNT} reviews da Google Play BR (Sort.NEWEST)...")
    gp_items = extract_google_play_reviews(gp_app["app_id"], count=GOOGLE_PLAY_COUNT)
    print(f"  -> {len(gp_items)} reviews coletados da Google Play BR.")

    # 2. App Store BR
    print("\n[3/4] Buscando GymRats na iTunes Search API BR...")
    as_app = find_app_store_app(APP_QUERY)
    print(
        f"  -> Encontrado: trackId={as_app['track_id']} | "
        f"trackName='{as_app['track_name']}' | seller='{as_app['seller_name']}'"
    )

    print(f"[4/4] Extraindo páginas {list(APP_STORE_PAGES)} do RSS da App Store BR...")
    as_items = extract_app_store_reviews(as_app["track_id"], pages=APP_STORE_PAGES)
    print(f"  -> {len(as_items)} reviews coletados da App Store BR.")

    all_raw = gp_items + as_items
    all_raw.sort(key=lambda r: r.get("date") or "", reverse=True)

    # Raw stats BEFORE any filter
    raw_stats = {
        "google_play": compute_store_stats(gp_items),
        "app_store": compute_store_stats(as_items),
        "overall": compute_store_stats(all_raw),
    }

    # Filter for product analysis (>= 15 characters)
    clean_reviews = [r for r in all_raw if len((r.get("text") or "").strip()) >= MIN_CLEAN_CHARS]
    clean_by_store = {
        "google_play": sum(1 for r in clean_reviews if r["store"] == "google_play"),
        "app_store": sum(1 for r in clean_reviews if r["store"] == "app_store"),
        "overall": len(clean_reviews),
    }

    extracted_at = datetime.now(timezone.utc).isoformat()
    metadata = {
        "extracted_at": extracted_at,
        "apps": {
            "google_play": gp_app,
            "app_store": as_app,
        },
        "raw_stats": raw_stats,
        "clean_filter_min_chars": MIN_CLEAN_CHARS,
        "clean_counts": clean_by_store,
    }

    raw_payload = {"metadata": metadata, "reviews": all_raw}
    clean_payload = {"metadata": metadata, "reviews": clean_reviews}

    RAW_OUTPUT_PATH.write_text(json.dumps(raw_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    CLEAN_OUTPUT_PATH.write_text(json.dumps(clean_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n=== Resumo das Estatísticas Brutas (antes de qualquer filtro) ===")
    for store_key, label in [
        ("google_play", "Google Play BR"),
        ("app_store", "App Store BR"),
        ("overall", "TOTAL CONSOLIDADO"),
    ]:
        s = raw_stats[store_key]
        print(
            f"- {label}: {s['total']} reviews | "
            f"Nota média: {s['avg_rating']:.2f} | "
            f"1-2★: {s['low_rating_1_2_count']} ({s['low_rating_1_2_pct']:.1f}%) | "
            f"Dist: {s['rating_distribution']}"
        )

    print(
        f"\n=== Filtro de Análise (>= {MIN_CLEAN_CHARS} caracteres) ===\n"
        f"- Google Play BR: {clean_by_store['google_play']} / {raw_stats['google_play']['total']}\n"
        f"- App Store BR:   {clean_by_store['app_store']} / {raw_stats['app_store']['total']}\n"
        f"- Total limpo:    {clean_by_store['overall']} / {raw_stats['overall']['total']}"
    )
    print(f"\nArquivos salvos:\n- {RAW_OUTPUT_PATH.resolve()}\n- {CLEAN_OUTPUT_PATH.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

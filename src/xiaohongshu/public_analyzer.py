"""
Public page analyzer for Xiaohongshu search/profile pages.

This module focuses on publicly visible data from:
- Search result pages
- User profile pages
- Hot-topic snapshots from search results
"""

from __future__ import annotations

import json
import os
import re
import time
from html import unescape
from datetime import datetime
from collections import Counter
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import parse_qs, quote, unquote, urlparse

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from ..auth.cookie_manager import CookieManager
from ..core.browser import ChromeDriverManager
from ..core.config import XHSConfig
from .models import CRITICAL_CREATOR_COOKIES
from ..utils.logger import get_logger

logger = get_logger(__name__)


_NUMBER_RE = re.compile(r"(\d+(?:\.\d+)?(?:[千万亿wWkKmM])?)")
_HASH_TAG_RE = re.compile(r"#([^\s#]{2,24})")
_CJK_TOKEN_RE = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]{2,24}")


class XHSPublicAnalyzer:
    """Analyze public search/profile content via Selenium."""

    def __init__(self, config: XHSConfig):
        self.config = config
        self._self_user_ids: Set[str] = set()
        # Persist best-known access URL for each note id across MCP calls.
        self._note_access_url_cache: Dict[str, str] = {}

    @staticmethod
    def _has_xsec_query(url: str) -> bool:
        try:
            parsed = urlparse(str(url or ""))
            query = parse_qs(parsed.query or "")
            return "xsec_token" in query or "xsec_source" in query
        except Exception:
            return False

    def _cache_note_access_url(self, note_id: str, note_url: str) -> None:
        note_id = str(note_id or "").strip()
        note_url = str(note_url or "").strip()
        if not note_id or not note_url:
            return

        extracted_note_id = self._extract_note_id_from_explore_url(note_url)
        if extracted_note_id != note_id:
            return

        existing = self._note_access_url_cache.get(note_id)
        if not existing:
            self._note_access_url_cache[note_id] = note_url
            return

        # Prefer URL variants with xsec query because they are usually more reusable.
        if self._has_xsec_query(note_url) and not self._has_xsec_query(existing):
            self._note_access_url_cache[note_id] = note_url

    def _get_cached_note_access_url(self, note_id: str) -> Optional[str]:
        note_id = str(note_id or "").strip()
        if not note_id:
            return None
        return self._note_access_url_cache.get(note_id)

    def _extract_access_url_from_page_source(self, note_id: str, page_source: str) -> Optional[str]:
        note_id = str(note_id or "").strip()
        text = str(page_source or "")
        if not note_id or not text:
            return None
        normalized_text = (
            unescape(text)
            .replace("\\/", "/")
            .replace("\\u002F", "/")
            .replace("\\u0026", "&")
        )

        patterns = [
            rf"https://www\.xiaohongshu\.com/explore/{re.escape(note_id)}\?[^\"'\s<>]+",
            rf"/explore/{re.escape(note_id)}\?[^\"'\s<>]+",
            rf"/user/profile/[^/]+/{re.escape(note_id)}\?[^\"'\s<>]+",
        ]
        for pattern in patterns:
            match = re.search(pattern, normalized_text)
            if not match:
                continue

            raw = match.group(0)
            decoded = unescape(raw).replace("\\/", "/").replace("\\u002F", "/")
            decoded = decoded.rstrip(".,;:!?)]}>\"'")
            if decoded.startswith("/"):
                decoded = f"https://www.xiaohongshu.com{decoded}"

            if "/user/profile/" in decoded:
                parsed = urlparse(decoded)
                query = parsed.query or ""
                converted = f"https://www.xiaohongshu.com/explore/{note_id}"
                if query:
                    converted = f"{converted}?{query}"
                decoded = converted

            if decoded.startswith("https://www.xiaohongshu.com/explore/"):
                return decoded

        return None

    @staticmethod
    def _extract_self_user_ids_from_cookies(cookies: List[Dict[str, Any]]) -> Set[str]:
        """
        Best-effort extraction of current logged-in user ids from cookie values.
        This helps avoid accidentally selecting "my profile" from top-nav links.
        """
        user_ids: Set[str] = set()
        id_pattern = re.compile(r"[0-9a-f]{24}", re.IGNORECASE)

        for cookie in cookies or []:
            name = str(cookie.get("name") or "").strip().lower()
            value = str(cookie.get("value") or "").strip()
            if not value:
                continue
            if "x-user-id" not in name and "user_id" not in name and name not in {
                "userid",
                "user-id",
            }:
                continue

            match = id_pattern.search(value)
            if match:
                user_ids.add(match.group(0).lower())

        return user_ids

    @staticmethod
    def _is_public_cookie(cookie: Dict[str, Any]) -> bool:
        """
        Keep only cookies suitable for public web pages.
        Exclude creator-center cookies to avoid unwanted redirects to creator/profile pages.
        """
        name = (cookie.get("name") or "").strip().lower()
        domain = (cookie.get("domain") or "").strip().lower()

        if not name:
            return False
        if "xiaohongshu.com" not in domain:
            return False
        if "creator.xiaohongshu.com" in domain:
            return False

        creator_markers = (
            "creator",
            "galaxy_creator",
            "x-user-id-creator",
            "access-token-creator",
        )
        if any(marker in name for marker in creator_markers):
            return False

        return True

    def _filter_public_cookies(self, cookies: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [cookie for cookie in (cookies or []) if self._is_public_cookie(cookie)]

    def _inject_cookies_without_refresh(
        self, driver: Any, cookies: List[Dict[str, Any]]
    ) -> Tuple[int, int]:
        """
        Inject cookies into current domain without an automatic refresh.
        This avoids repeatedly reloading login walls before actual search navigation.
        """
        success = 0
        failed = 0
        current_ts = int(time.time())

        for cookie in cookies or []:
            try:
                cookie_data = {
                    "name": cookie["name"],
                    "value": cookie["value"],
                    "domain": cookie.get("domain", ".xiaohongshu.com"),
                    "path": cookie.get("path", "/"),
                    "secure": cookie.get("secure", False),
                }

                # Skip expired cookies to reduce add_cookie failures/noise.
                expiry = cookie.get("expiry")
                if expiry:
                    expiry_int = int(expiry)
                    if expiry_int <= current_ts:
                        failed += 1
                        continue
                    cookie_data["expiry"] = expiry_int

                driver.add_cookie(cookie_data)
                success += 1
            except Exception:
                failed += 1

        return success, failed

    def _prepare_driver(self) -> Tuple[Any, ChromeDriverManager, int]:
        browser_manager = ChromeDriverManager(self.config)
        cookie_manager = CookieManager(self.config)
        driver = browser_manager.create_driver()

        # Land on same-site domain before cookie injection (Selenium requirement).
        # Use a lightweight endpoint to avoid showing/refreshing login UI repeatedly.
        driver.get("https://www.xiaohongshu.com/favicon.ico")
        time.sleep(1)

        cookies = cookie_manager.load_cookies() or []
        self._self_user_ids = self._extract_self_user_ids_from_cookies(cookies)
        public_cookies = self._filter_public_cookies(cookies)
        if public_cookies:
            injected_ok, injected_failed = self._inject_cookies_without_refresh(
                driver, public_cookies
            )
            logger.info(
                "Public analyzer cookies injected: "
                f"total {len(cookies)}, public {len(public_cookies)}, "
                f"success {injected_ok}, failed {injected_failed}"
            )
        else:
            logger.info(
                f"No usable public cookies found for analyzer (total {len(cookies)})."
            )
        if self._self_user_ids:
            logger.info(f"Detected self user ids from cookies: {sorted(self._self_user_ids)}")

        return driver, browser_manager, len(public_cookies)

    @staticmethod
    def _normalize_count(value: str) -> Optional[int]:
        text = (value or "").strip().replace(",", "")
        if not text:
            return None

        m = re.match(r"^(\d+(?:\.\d+)?)([千万亿wWkKmM]?)$", text)
        if not m:
            return None

        num = float(m.group(1))
        unit = m.group(2)
        scale = {
            "": 1,
            "k": 1_000,
            "K": 1_000,
            "千": 1_000,
            "w": 10_000,
            "W": 10_000,
            "万": 10_000,
            "m": 1_000_000,
            "M": 1_000_000,
            "亿": 100_000_000,
        }
        return int(num * scale.get(unit, 1))

    @staticmethod
    def _extract_user_id_from_url(url: str) -> Optional[str]:
        if not url or "/user/profile/" not in url:
            return None
        tail = url.split("/user/profile/", 1)[1]
        base = tail.split("?", 1)[0].strip("/")
        if not base:
            return None
        return base.split("/", 1)[0]

    @staticmethod
    def _first_non_empty(values: List[str]) -> str:
        for value in values:
            text = (value or "").strip()
            if text:
                return text
        return ""

    def _first_visible_text(self, driver: Any, selectors: List[str], max_len: int = 60) -> str:
        for selector in selectors:
            try:
                elements = driver.find_elements(By.CSS_SELECTOR, selector)
            except Exception:
                continue

            for element in elements:
                try:
                    if not element.is_displayed():
                        continue
                    text = (element.text or "").strip()
                    if 1 <= len(text) <= max_len:
                        return text
                except Exception:
                    continue
        return ""

    def _extract_metric(self, page_lines: List[str], keywords: List[str]) -> Optional[int]:
        # Prefer line-level extraction.
        for line in page_lines:
            if not any(keyword in line for keyword in keywords):
                continue
            match = _NUMBER_RE.search(line.replace(",", ""))
            if match:
                parsed = self._normalize_count(match.group(1))
                if parsed is not None:
                    return parsed

        # Fallback with regex around keyword.
        joined = " ".join(page_lines)
        for keyword in keywords:
            around = re.search(
                rf"(?:{re.escape(keyword)}\s*[:：]?\s*|)(\d+(?:\.\d+)?(?:[千万亿wWkKmM])?)(?:\s*{re.escape(keyword)}|)",
                joined,
            )
            if not around:
                continue
            parsed = self._normalize_count(around.group(1))
            if parsed is not None:
                return parsed

        return None

    def _extract_note_titles(self, driver: Any, limit: int = 12) -> List[str]:
        selectors = [
            "section a[href*='/explore/'] [class*='title']",
            "a[href*='/explore/'] [class*='title']",
            "a[href*='/explore/']",
            "[class*='note-item'] [class*='title']",
            "[class*='note'] [class*='title']",
        ]
        titles: List[str] = []
        seen = set()

        for selector in selectors:
            try:
                elements = driver.find_elements(By.CSS_SELECTOR, selector)
            except Exception:
                continue

            for element in elements:
                try:
                    if not element.is_displayed():
                        continue
                    text = (element.text or "").strip()
                except Exception:
                    continue

                if not text:
                    continue
                text = text.splitlines()[0].strip()
                if not (4 <= len(text) <= 80):
                    continue
                if text in seen:
                    continue
                seen.add(text)
                titles.append(text)
                if len(titles) >= limit:
                    return titles

        return titles

    @staticmethod
    def _extract_note_id_from_explore_url(url: str) -> Optional[str]:
        if not url:
            return None

        if "/explore/" in url:
            tail = url.split("/explore/", 1)[1]
            return tail.split("?", 1)[0].strip("/") or None

        # Profile note card URL pattern:
        # /user/profile/{user_id}/{note_id}?xsec_token=...
        m = re.search(r"/user/profile/[^/]+/([0-9a-z]{16,40})(?:\?|$)", url)
        if m:
            return m.group(1)

        return None

    @staticmethod
    def _decode_json_escaped_text(raw: str) -> str:
        if raw is None:
            return ""
        try:
            return json.loads(f"\"{raw}\"")
        except Exception:
            return raw.encode("utf-8", errors="ignore").decode("utf-8", errors="ignore")

    @staticmethod
    def _nearest_match(matches: List[re.Match], anchor_idx: int) -> Optional[re.Match]:
        if not matches:
            return None
        return min(matches, key=lambda m: abs(m.start() - anchor_idx))

    @staticmethod
    def _extract_balanced_json_object(text: str, start_idx: int) -> str:
        if start_idx < 0 or start_idx >= len(text) or text[start_idx] != "{":
            return ""

        depth = 0
        in_string = False
        escaped = False
        for idx in range(start_idx, len(text)):
            ch = text[idx]
            if in_string:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == "\"":
                    in_string = False
                continue

            if ch == "\"":
                in_string = True
                continue

            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[start_idx : idx + 1]
                if depth < 0:
                    return ""
        return ""

    def _extract_note_context_window(
        self, text: str, note_id: str, anchor_idx: int
    ) -> Tuple[str, int]:
        """
        Extract the smallest JSON object around note anchor to avoid picking unrelated metrics.
        Returns (window_text, local_anchor_idx).
        """
        if not text:
            return "", 0

        safe_anchor = max(0, min(anchor_idx, len(text) - 1))
        scan_radius = 180_000
        scan_start = max(0, safe_anchor - scan_radius)
        scan_end = min(len(text), safe_anchor + scan_radius)
        window = text[scan_start:scan_end]
        local_anchor = safe_anchor - scan_start

        # Parse braces once and collect enclosing objects around anchor.
        stack: List[int] = []
        candidates: List[Tuple[int, int, int]] = []
        in_string = False
        escaped = False

        for idx, ch in enumerate(window):
            if in_string:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == "\"":
                    in_string = False
                continue

            if ch == "\"":
                in_string = True
                continue

            if ch == "{":
                stack.append(idx)
                continue

            if ch != "}":
                continue

            if not stack:
                continue

            start = stack.pop()
            if start <= local_anchor <= idx:
                length = idx - start + 1
                candidates.append((length, start, idx))

        # Smallest enclosing object first, but require note id string presence.
        id_token = f"\"{note_id}\"" if note_id else ""
        for _, start, end in sorted(candidates, key=lambda item: item[0]):
            obj = window[start : end + 1]
            if not note_id:
                return obj, max(0, local_anchor - start)
            has_note = id_token in obj or f"\"noteId\":\"{note_id}\"" in obj
            has_detail_fields = ("\"interactInfo\"" in obj) or ("\"title\"" in obj)
            if has_note and has_detail_fields:
                return obj, max(0, local_anchor - start)

        # Fallback: local snippet around anchor.
        start = max(0, local_anchor - 12_000)
        end = min(len(window), local_anchor + 26_000)
        snippet = window[start:end]
        return snippet, max(0, local_anchor - start)

    def _extract_nearest_string_field(self, text: str, field_name: str, anchor_idx: int) -> str:
        pattern = re.compile(rf'"{re.escape(field_name)}"\s*:\s*"((?:\\.|[^"\\])*)"')
        matches = list(pattern.finditer(text))
        match = self._nearest_match(matches, anchor_idx)
        if not match:
            return ""
        return self._decode_json_escaped_text(match.group(1))

    def _extract_nearest_number_field(
        self, text: str, field_name: str, anchor_idx: int
    ) -> Optional[int]:
        pattern = re.compile(rf'"{re.escape(field_name)}"\s*:\s*(-?\d+)')
        matches = list(pattern.finditer(text))
        match = self._nearest_match(matches, anchor_idx)
        if not match:
            return None
        try:
            return int(match.group(1))
        except Exception:
            return None

    def _extract_nearest_metric_field(
        self, text: str, field_names: List[str], anchor_idx: int
    ) -> Optional[int]:
        for field_name in field_names:
            value = self._extract_nearest_number_field(text, field_name, anchor_idx)
            if value is not None:
                return value
        return None

    def _extract_nearest_object_field(
        self, text: str, field_name: str, anchor_idx: int
    ) -> Dict[str, Any]:
        pattern = re.compile(rf'"{re.escape(field_name)}"\s*:\s*\{{')
        matches = list(pattern.finditer(text))
        if not matches:
            return {}

        # Match index points to "...:{", so object starts at right-most "{"
        nearest = min(matches, key=lambda m: abs(m.start() - anchor_idx))
        brace_idx = text.rfind("{", nearest.start(), nearest.end())
        if brace_idx < 0:
            return {}

        obj_text = self._extract_balanced_json_object(text, brace_idx)
        if not obj_text:
            return {}
        try:
            parsed = json.loads(obj_text)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}

    def _to_int_metric(self, value: Any) -> Optional[int]:
        if value is None:
            return None
        if isinstance(value, (int, float)):
            return int(value)
        text = str(value).strip().replace(",", "")
        if not text:
            return None
        normalized = self._normalize_count(text)
        if normalized is not None:
            return normalized
        digits = re.sub(r"[^\d\.\-]", "", text)
        if not digits:
            return None
        try:
            return int(float(digits))
        except Exception:
            return None

    def _collect_note_candidates(
        self, driver: Any, max_candidates: int = 40
    ) -> List[Dict[str, Any]]:
        candidates_map: Dict[str, Dict[str, Any]] = {}

        try:
            anchors = driver.find_elements(
                By.XPATH,
                "//a[contains(@href, '/explore/') or (contains(@href, '/user/profile/') and contains(@href, 'xsec_token='))]",
            )
        except Exception:
            anchors = []

        for dom_index, anchor in enumerate(anchors):
            try:
                href = (anchor.get_attribute("href") or "").strip()
                note_id = self._extract_note_id_from_explore_url(href)
                if not href or not note_id:
                    continue

                title_lines = (anchor.text or "").splitlines()
                title = title_lines[0].strip() if title_lines else ""
                y_pos = int((anchor.location or {}).get("y", -1))
                parsed = urlparse(href)
                query = parse_qs(parsed.query)
                has_xsec = ("xsec_token" in query) or ("xsec_source" in query)
                source_user_id = (
                    self._extract_user_id_from_url(href).lower()
                    if "/user/profile/" in href
                    else ""
                )

                note_url = href
                # Convert profile-card URL to explore URL for a stable note-detail route.
                if "/user/profile/" in href and note_id:
                    note_url = f"https://www.xiaohongshu.com/explore/{note_id}"
                    if parsed.query:
                        note_url = f"{note_url}?{parsed.query}"

                candidate = {
                    "note_id": note_id,
                    "note_url": note_url,
                    "title_hint": title,
                    "y_pos": y_pos,
                    "dom_index": dom_index,
                    "has_xsec": has_xsec,
                    "source_user_id": source_user_id,
                }
                self._cache_note_access_url(note_id, note_url)

                existed = candidates_map.get(note_id)
                # Prefer links with xsec token, then prefer non-empty title hint.
                if not existed:
                    candidates_map[note_id] = candidate
                    continue
                if candidate["has_xsec"] and not existed.get("has_xsec"):
                    candidates_map[note_id] = candidate
                    continue
                if candidate.get("title_hint") and not existed.get("title_hint"):
                    candidates_map[note_id] = candidate
                    continue

                # Keep original otherwise.
                candidates_map.setdefault(note_id, candidate)
            except Exception:
                continue

        candidates = list(candidates_map.values())

        # Fallback: extract note links from page source when DOM visibility/structure changes.
        if not candidates:
            source = driver.page_source or ""
            source_ids = re.findall(r"/explore/([0-9a-z]{16,40})", source)
            seen_note_ids = set()
            for dom_index, note_id in enumerate(source_ids):
                if note_id in seen_note_ids:
                    continue
                seen_note_ids.add(note_id)
                candidates.append(
                    {
                        "note_id": note_id,
                        "note_url": f"https://www.xiaohongshu.com/explore/{note_id}",
                        "title_hint": "",
                        "y_pos": 999999,
                        "dom_index": dom_index,
                        "has_xsec": False,
                        "source_user_id": "",
                    }
                )
                self._cache_note_access_url(
                    note_id, f"https://www.xiaohongshu.com/explore/{note_id}"
                )
                if len(candidates) >= max_candidates:
                    break

        candidates.sort(
            key=lambda item: (
                -int(bool(item.get("has_xsec"))),
                int(item.get("y_pos", 999999)) if int(item.get("y_pos", -1)) >= 0 else 999999,
                int(item.get("dom_index", 999999)),
            )
        )
        return candidates[:max_candidates]

    def _parse_note_detail_from_page(
        self, page_source: str, current_url: str, body_text: str = ""
    ) -> Dict[str, Any]:
        note_id = self._extract_note_id_from_explore_url(current_url)
        if not note_id:
            # Fallback from source if URL was rewritten.
            note_id = self._extract_nearest_string_field(page_source, "noteId", 0)

        anchor_token = f'"noteId":"{note_id}"' if note_id else ""
        anchor_idx = page_source.find(anchor_token) if anchor_token else -1
        if anchor_idx < 0 and note_id:
            anchor_idx = page_source.find(f'"note_id":"{note_id}"')
        if anchor_idx < 0 and note_id:
            anchor_idx = page_source.find(note_id)
        if anchor_idx < 0:
            anchor_idx = 0

        window, local_anchor = self._extract_note_context_window(
            page_source or "", note_id or "", anchor_idx
        )

        title = self._extract_nearest_string_field(window, "title", local_anchor)
        desc = self._extract_nearest_string_field(window, "desc", local_anchor)
        note_type = self._extract_nearest_string_field(window, "type", local_anchor)
        if not note_type:
            note_type = self._extract_nearest_string_field(window, "noteType", local_anchor)
        author_nickname = self._extract_nearest_string_field(window, "nickname", local_anchor)
        if not author_nickname:
            author_nickname = self._extract_nearest_string_field(window, "userName", local_anchor)
        ip_location = self._extract_nearest_string_field(window, "ipLocation", local_anchor)
        publish_ts = self._extract_nearest_number_field(window, "time", local_anchor)
        if publish_ts is None:
            publish_ts = self._extract_nearest_metric_field(
                window, ["publishTime", "createTime", "lastUpdateTime"], local_anchor
            )
        interact_info = self._extract_nearest_object_field(window, "interactInfo", local_anchor)
        has_interact_info = isinstance(interact_info, dict) and bool(interact_info)

        likes = self._to_int_metric(
            interact_info.get("likedCount")
            if isinstance(interact_info, dict)
            else None
        )
        comments = self._to_int_metric(
            interact_info.get("commentCount")
            if isinstance(interact_info, dict)
            else None
        )
        collects = self._to_int_metric(
            interact_info.get("collectedCount")
            if isinstance(interact_info, dict)
            else None
        )
        shares = self._to_int_metric(
            interact_info.get("shareCount")
            if isinstance(interact_info, dict)
            else None
        )

        # Fallback to nearby numeric fields only when interactInfo is missing.
        if not has_interact_info:
            likes = likes if likes is not None else self._extract_nearest_metric_field(
                window, ["likedCount", "likeCount"], local_anchor
            )
            comments = comments if comments is not None else self._extract_nearest_metric_field(
                window, ["commentCount"], local_anchor
            )
            collects = collects if collects is not None else self._extract_nearest_metric_field(
                window, ["collectedCount", "collectCount", "favoriteCount"], local_anchor
            )
            shares = shares if shares is not None else self._extract_nearest_metric_field(
                window, ["shareCount"], local_anchor
            )

        # Body fallback is noisy on profile/note pages; use it only when no interactInfo block.
        if body_text and not has_interact_info and (likes is None or comments is None):
            lines = [line.strip() for line in body_text.splitlines() if line.strip()]
            likes = likes if likes is not None else self._extract_metric(lines, ["点赞", "赞"])
            comments = comments if comments is not None else self._extract_metric(lines, ["评论"])

        publish_time = None
        if publish_ts:
            ts = int(publish_ts)
            if ts > 10_000_000_000:  # ms
                ts = ts // 1000
            try:
                publish_time = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
            except Exception:
                publish_time = None

        topics = sorted(set(_HASH_TAG_RE.findall(f"{title}\n{desc}")))
        metric_values = {
            "likes": likes,
            "comments": comments,
            "collects": collects,
            "shares": shares,
        }
        interaction_total = sum(v for v in [likes, comments, collects, shares] if isinstance(v, int))
        engagement = {
            "interaction_total": interaction_total,
            "like_comment_ratio": round((likes or 0) / max(comments or 1, 1), 2)
            if likes is not None and comments is not None
            else None,
            "collect_like_ratio": round((collects or 0) / max(likes or 1, 1), 2)
            if collects is not None and likes is not None
            else None,
            "share_like_ratio": round((shares or 0) / max(likes or 1, 1), 2)
            if shares is not None and likes is not None
            else None,
            "metrics_coverage": f"{sum(1 for value in metric_values.values() if value is not None)}/4",
            "missing_metrics": [name for name, value in metric_values.items() if value is None],
        }

        return {
            "note_id": note_id,
            "note_url": current_url,
            "title": title,
            "content": desc,
            "author_nickname": author_nickname,
            "note_type": note_type,
            "is_video": "video" in (note_type or "").lower(),
            "publish_time": publish_time,
            "ip_location": ip_location,
            "topics": topics,
            "metric_source": "interactInfo" if has_interact_info else "nearby_fields_or_dom",
            "metrics": metric_values,
            "engagement": engagement,
        }

    def _analyze_note_detail_with_driver(
        self, driver: Any, note_url: str, allow_login_wait: bool = True
    ) -> Dict[str, Any]:
        note_id = self._extract_note_id_from_explore_url(note_url or "")
        if not note_url or not note_id:
            return {
                "success": False,
                "message": "note_url must contain a valid note id",
                "note_url": note_url,
            }

        normalized_note_url = note_url
        if "/explore/" not in normalized_note_url:
            parsed = urlparse(note_url)
            normalized_note_url = f"https://www.xiaohongshu.com/explore/{note_id}"
            if parsed.query:
                normalized_note_url = f"{normalized_note_url}?{parsed.query}"

        # Cache and prefer a known accessible URL (usually includes xsec query).
        self._cache_note_access_url(note_id, normalized_note_url)
        cached_note_url = self._get_cached_note_access_url(note_id)
        if (
            cached_note_url
            and cached_note_url != normalized_note_url
            and not self._has_xsec_query(normalized_note_url)
        ):
            normalized_note_url = cached_note_url

        driver.get(normalized_note_url)
        time.sleep(4)

        current_url = driver.current_url or ""
        try:
            body_text = driver.find_element(By.TAG_NAME, "body").text or ""
        except Exception:
            body_text = ""
        self._cache_note_access_url(note_id, current_url)

        # If bare explore URL hits 300031, try to recover a richer URL with xsec query
        # from page source and retry once.
        if (
            "/404" in current_url
            and "error_code=300031" in current_url
            and not self._has_xsec_query(normalized_note_url)
        ):
            recovered_url = self._extract_access_url_from_page_source(
                note_id, driver.page_source or ""
            )
            if recovered_url:
                self._cache_note_access_url(note_id, recovered_url)
                driver.get(recovered_url)
                time.sleep(3)
                current_url = driver.current_url or current_url
                try:
                    body_text = driver.find_element(By.TAG_NAME, "body").text or body_text
                except Exception:
                    pass
                self._cache_note_access_url(note_id, current_url)
                normalized_note_url = recovered_url

        if "/404" in current_url and "error_code=300031" in current_url:
            cached_note_url = self._get_cached_note_access_url(note_id)
            return {
                "success": False,
                "message": "当前笔记暂时无法访问（可能已删除、隐藏或权限受限）。",
                "error_type": "note_unavailable",
                "note_url": note_url,
                "current_url": current_url,
                "interaction_note_url": cached_note_url or normalized_note_url,
                "suggestion": "Try passing a full note URL with xsec_token, or reuse interaction_note_url from previous analysis.",
            }

        if self._is_web_login_required(driver):
            if not allow_login_wait:
                return {
                    "success": False,
                    "message": "当前页面仍处于登录墙，需要先完成网页登录。",
                    "error_type": "login_required",
                    "note_url": normalized_note_url,
                    "current_url": current_url,
                }
            login_wait_seconds = int(os.getenv("WEB_LOGIN_WAIT_SECONDS", "30"))
            if not self._wait_for_web_login(driver, timeout_seconds=login_wait_seconds):
                return {
                    "success": False,
                    "message": "笔记详情页需要登录且等待超时，请完成网页登录后重试。",
                    "error_type": "login_required",
                    "note_url": normalized_note_url,
                }
            current_url = driver.current_url or current_url
            try:
                body_text = driver.find_element(By.TAG_NAME, "body").text or body_text
            except Exception:
                pass

        parsed = self._parse_note_detail_from_page(
            page_source=driver.page_source or "",
            current_url=current_url,
            body_text=body_text,
        )
        if not parsed.get("note_id"):
            return {
                "success": False,
                "message": "未能从页面解析到笔记详情，可能触发反爬或页面结构变更。",
                "error_type": "parse_failed",
                "note_url": normalized_note_url,
                "current_url": current_url,
            }

        self._cache_note_access_url(note_id, normalized_note_url)
        self._cache_note_access_url(note_id, current_url)
        interaction_note_url = (
            self._get_cached_note_access_url(note_id)
            or normalized_note_url
            or parsed.get("note_url")
            or note_url
        )
        parsed["resolved_note_url"] = parsed.get("note_url") or current_url
        parsed["requested_note_url"] = note_url
        parsed["interaction_note_url"] = interaction_note_url
        parsed["note_url"] = interaction_note_url

        return {
            "success": True,
            "message": "ok",
            **parsed,
        }

    def analyze_note_detail(self, note_url: str) -> Dict[str, Any]:
        driver = None
        browser_manager = None
        try:
            driver, browser_manager, cookies_loaded = self._prepare_driver()
            detail = self._analyze_note_detail_with_driver(driver, note_url)
            detail["cookies_loaded"] = cookies_loaded
            detail["analyzed_at"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            return detail
        except Exception as exc:
            logger.error(f"analyze_note_detail failed: {exc}")
            return {
                "success": False,
                "message": f"analyze_note_detail failed: {exc}",
                "note_url": note_url,
            }
        finally:
            if browser_manager:
                browser_manager.close_driver()

    @staticmethod
    def _clean_text(value: Any) -> str:
        return re.sub(r"\s+", " ", str(value or "")).strip()

    def _safe_click_element(self, driver: Any, element: Any) -> bool:
        try:
            driver.execute_script(
                "arguments[0].scrollIntoView({block: 'center', inline: 'center'});",
                element,
            )
        except Exception:
            pass

        try:
            element.click()
            return True
        except Exception:
            pass

        try:
            driver.execute_script("arguments[0].click();", element)
            return True
        except Exception:
            return False

    def _is_element_visible_and_usable(self, element: Any) -> bool:
        try:
            if not element.is_displayed():
                return False
            if hasattr(element, "is_enabled") and not element.is_enabled():
                return False
            rect = element.rect or {}
            width = float(rect.get("width", 0))
            height = float(rect.get("height", 0))
            return width >= 10 and height >= 10
        except Exception:
            return False

    def _collect_visible_elements(
        self,
        driver: Any,
        css_selectors: Optional[List[str]] = None,
        xpath_selectors: Optional[List[str]] = None,
        max_elements: int = 60,
    ) -> List[Any]:
        css_selectors = css_selectors or []
        xpath_selectors = xpath_selectors or []
        results: List[Any] = []
        seen = set()

        for selector in css_selectors:
            try:
                elements = driver.find_elements(By.CSS_SELECTOR, selector)
            except Exception:
                continue
            for element in elements:
                if not self._is_element_visible_and_usable(element):
                    continue
                try:
                    rect = element.rect or {}
                    signature = (
                        (element.tag_name or "").lower(),
                        int(rect.get("x", -1)),
                        int(rect.get("y", -1)),
                        int(rect.get("width", -1)),
                        int(rect.get("height", -1)),
                        self._clean_text(element.text)[:30],
                    )
                except Exception:
                    signature = ("unknown", len(results), 0, 0, 0, "")
                if signature in seen:
                    continue
                seen.add(signature)
                results.append(element)
                if len(results) >= max_elements:
                    return results

        for selector in xpath_selectors:
            try:
                elements = driver.find_elements(By.XPATH, selector)
            except Exception:
                continue
            for element in elements:
                if not self._is_element_visible_and_usable(element):
                    continue
                try:
                    rect = element.rect or {}
                    signature = (
                        (element.tag_name or "").lower(),
                        int(rect.get("x", -1)),
                        int(rect.get("y", -1)),
                        int(rect.get("width", -1)),
                        int(rect.get("height", -1)),
                        self._clean_text(element.text)[:30],
                    )
                except Exception:
                    signature = ("unknown", len(results), 0, 0, 0, "")
                if signature in seen:
                    continue
                seen.add(signature)
                results.append(element)
                if len(results) >= max_elements:
                    return results

        return results

    def _score_like_element(self, driver: Any, element: Any) -> float:
        try:
            text = self._clean_text(element.text).lower()
            class_name = str(element.get_attribute("class") or "").lower()
            aria_label = str(element.get_attribute("aria-label") or "").lower()
            data_testid = str(element.get_attribute("data-testid") or "").lower()
            attrs = f"{text} {class_name} {aria_label} {data_testid}"

            score = 0.0
            if "like" in attrs:
                score += 8.0
            if "点赞" in attrs or "赞" in attrs:
                score += 6.0
            if "interact" in attrs:
                score += 3.0
            if "comment" in attrs or "鏀惰棌" in attrs:
                score -= 3.0

            rect = element.rect or {}
            y = float(rect.get("y", 0))
            w = float(rect.get("width", 0))
            h = float(rect.get("height", 0))
            viewport_h = float(
                driver.execute_script(
                    "return window.innerHeight || document.documentElement.clientHeight || 0;"
                )
                or 0
            )
            if w >= 18 and h >= 18:
                score += 2.0
            if viewport_h > 0 and y >= viewport_h * 0.45:
                score += 1.5
            score += min(y / 1000.0, 2.0)
            return score
        except Exception:
            return 0.0

    def _is_like_element_active(self, element: Any) -> bool:
        try:
            class_name = str(element.get_attribute("class") or "").lower()
            aria_pressed = str(element.get_attribute("aria-pressed") or "").lower()
            data_state = str(element.get_attribute("data-state") or "").lower()
            html = str(element.get_attribute("outerHTML") or "").lower()[:600]
            attrs = f"{class_name} {aria_pressed} {data_state} {html}"

            if aria_pressed == "true":
                return True
            active_markers = [
                "liked",
                "is-liked",
                "active",
                "selected",
                "pressed",
                "on",
            ]
            return any(marker in attrs for marker in active_markers)
        except Exception:
            return False

    def _find_like_button(self, driver: Any) -> Optional[Any]:
        css_selectors = [
            "button[class*='like']",
            "[class*='like'][role='button']",
            "div[class*='like'][role='button']",
            "[data-testid*='like']",
            "[aria-label*='点赞']",
            "[aria-label*='赞']",
            "[class*='interact'] [class*='like']",
        ]
        xpath_selectors = [
            "//*[self::button or self::div or self::span][contains(@class,'like')]",
            "//*[self::button or self::div or self::span][contains(@aria-label,'点赞') or contains(@aria-label,'赞')]",
            "//*[self::button or self::div or self::span][contains(normalize-space(),'鐐硅禐')]",
        ]
        candidates = self._collect_visible_elements(driver, css_selectors, xpath_selectors)
        if not candidates:
            return None
        scored = sorted(
            ((self._score_like_element(driver, el), el) for el in candidates),
            key=lambda item: item[0],
            reverse=True,
        )
        return scored[0][1] if scored else None

    def _like_current_note(self, driver: Any) -> Dict[str, Any]:
        like_button = self._find_like_button(driver)
        if not like_button:
            return {
                "success": False,
                "message": "unable to locate like button",
            }

        if self._is_like_element_active(like_button):
            return {
                "success": True,
                "message": "already liked",
                "already_liked": True,
            }

        if not self._safe_click_element(driver, like_button):
            return {
                "success": False,
                "message": "failed to click like button",
            }
        time.sleep(1.2)

        refreshed_like_button = self._find_like_button(driver)
        if refreshed_like_button and self._is_like_element_active(refreshed_like_button):
            return {
                "success": True,
                "message": "liked",
                "already_liked": False,
            }

        return {
            "success": True,
            "message": "like clicked (state not fully confirmed)",
            "already_liked": False,
            "state_confirmed": False,
        }

    def _score_comment_trigger(self, driver: Any, element: Any) -> float:
        try:
            text = self._clean_text(element.text).lower()
            class_name = str(element.get_attribute("class") or "").lower()
            aria_label = str(element.get_attribute("aria-label") or "").lower()
            placeholder = str(element.get_attribute("placeholder") or "").lower()
            attrs = f"{text} {class_name} {aria_label} {placeholder}"

            score = 0.0
            if "comment" in attrs:
                score += 8.0
            if "评论" in attrs or "说点什么" in attrs:
                score += 7.0
            if "send" in attrs or "submit" in attrs or "发布" in attrs:
                score -= 2.0

            rect = element.rect or {}
            y = float(rect.get("y", 0))
            viewport_h = float(
                driver.execute_script(
                    "return window.innerHeight || document.documentElement.clientHeight || 0;"
                )
                or 0
            )
            if viewport_h > 0 and y >= viewport_h * 0.45:
                score += 1.5
            return score
        except Exception:
            return 0.0

    def _find_comment_trigger(self, driver: Any) -> Optional[Any]:
        css_selectors = [
            "button[class*='comment']",
            "[class*='comment'][role='button']",
            "div[class*='comment'][role='button']",
            "[aria-label*='评论']",
            "[placeholder*='说点什么']",
            "[placeholder*='评论']",
            "[class*='interact'] [class*='comment']",
        ]
        xpath_selectors = [
            "//*[self::button or self::div or self::span][contains(@class,'comment')]",
            "//*[self::button or self::div or self::span][contains(@aria-label,'评论')]",
            "//*[self::button or self::div or self::span][contains(normalize-space(),'评论')]",
            "//*[self::button or self::div or self::span][contains(normalize-space(),'说点什么')]",
        ]
        candidates = self._collect_visible_elements(driver, css_selectors, xpath_selectors)
        if not candidates:
            return None
        scored = sorted(
            ((self._score_comment_trigger(driver, el), el) for el in candidates),
            key=lambda item: item[0],
            reverse=True,
        )
        return scored[0][1] if scored else None

    def _find_comment_input(self, driver: Any) -> Optional[Any]:
        css_selectors = [
            "textarea",
            "input[placeholder*='评论']",
            "input[placeholder*='说点什么']",
            "[contenteditable='true']",
            "div[role='textbox']",
            "[class*='comment'] textarea",
            "[class*='comment'] [contenteditable='true']",
        ]
        xpath_selectors = [
            "//textarea",
            "//input[contains(@placeholder,'评论') or contains(@placeholder,'说点什么')]",
            "//*[@contenteditable='true']",
            "//*[contains(@class,'comment') and @contenteditable='true']",
        ]
        candidates = self._collect_visible_elements(driver, css_selectors, xpath_selectors)
        if not candidates:
            return None

        def _score(element: Any) -> float:
            try:
                tag = (element.tag_name or "").lower()
                class_name = str(element.get_attribute("class") or "").lower()
                placeholder = str(element.get_attribute("placeholder") or "").lower()
                role = str(element.get_attribute("role") or "").lower()
                attrs = f"{tag} {class_name} {placeholder} {role}"
                rect = element.rect or {}
                y = float(rect.get("y", 0))
                h = float(rect.get("height", 0))
                score = 0.0
                if tag in {"textarea", "input"}:
                    score += 4.0
                if "contenteditable" in attrs or role == "textbox":
                    score += 2.0
                if "评论" in attrs or "说点什么" in attrs or "comment" in attrs:
                    score += 5.0
                if h >= 24:
                    score += 1.0
                score += min(y / 1000.0, 2.0)
                return score
            except Exception:
                return 0.0

        scored = sorted(((_score(el), el) for el in candidates), key=lambda item: item[0], reverse=True)
        return scored[0][1] if scored else None

    def _set_comment_text(self, driver: Any, element: Any, comment: str) -> bool:
        clean_comment = self._clean_text(comment)
        if not clean_comment:
            return False
        try:
            element.click()
        except Exception:
            pass

        try:
            tag = (element.tag_name or "").lower()
        except Exception:
            tag = ""

        if tag in {"textarea", "input"}:
            try:
                element.clear()
            except Exception:
                pass
            try:
                element.send_keys(clean_comment)
                return True
            except Exception:
                pass

        try:
            element.send_keys(Keys.CONTROL, "a")
            element.send_keys(Keys.BACKSPACE)
            element.send_keys(clean_comment)
            return True
        except Exception:
            pass

        try:
            element.send_keys(Keys.COMMAND, "a")
            element.send_keys(Keys.BACKSPACE)
            element.send_keys(clean_comment)
            return True
        except Exception:
            pass

        try:
            driver.execute_script(
                """
                const el = arguments[0];
                const text = arguments[1];
                if (!el) return false;
                const tag = (el.tagName || '').toLowerCase();
                if (tag === 'textarea' || tag === 'input') {
                    el.focus();
                    el.value = text;
                    el.dispatchEvent(new Event('input', { bubbles: true }));
                    el.dispatchEvent(new Event('change', { bubbles: true }));
                    return true;
                }
                el.focus();
                if (el.isContentEditable || (el.getAttribute('contenteditable') || '').toLowerCase() !== 'false') {
                    el.innerText = text;
                    el.dispatchEvent(new InputEvent('input', { bubbles: true, data: text, inputType: 'insertText' }));
                    el.dispatchEvent(new Event('change', { bubbles: true }));
                    return true;
                }
                return false;
                """,
                element,
                clean_comment,
            )
            return True
        except Exception:
            return False

    def _find_comment_submit_button(self, driver: Any) -> Optional[Any]:
        css_selectors = [
            "button[class*='submit']",
            "button[class*='send']",
            "button[class*='publish']",
            "[class*='comment'] button",
            "[class*='comment-submit']",
            "[class*='send-btn']",
        ]
        xpath_selectors = [
            "//button[normalize-space()='发布']",
            "//button[normalize-space()='发送']",
            "//button[normalize-space()='提交']",
            "//button[contains(normalize-space(),'发布')]",
            "//button[contains(normalize-space(),'发送')]",
        ]
        candidates = self._collect_visible_elements(driver, css_selectors, xpath_selectors)
        if not candidates:
            return None

        def _score(element: Any) -> float:
            try:
                text = self._clean_text(element.text).lower()
                class_name = str(element.get_attribute("class") or "").lower()
                attrs = f"{text} {class_name}"
                score = 0.0
                if "发布" in attrs or "发送" in attrs or "submit" in attrs or "send" in attrs:
                    score += 8.0
                if "发布" in attrs:
                    score += 5.0
                if "评论" in attrs:
                    score += 2.0
                rect = element.rect or {}
                score += min(float(rect.get("y", 0)) / 1200.0, 2.0)
                return score
            except Exception:
                return 0.0

        scored = sorted(((_score(el), el) for el in candidates), key=lambda item: item[0], reverse=True)
        return scored[0][1] if scored else None

    def _submit_comment_on_current_note(self, driver: Any, comment: str) -> Dict[str, Any]:
        comment = self._clean_text(comment)
        if not comment:
            return {"success": False, "message": "comment is empty"}

        input_box = self._find_comment_input(driver)
        if not input_box:
            trigger = self._find_comment_trigger(driver)
            if trigger and self._safe_click_element(driver, trigger):
                time.sleep(0.8)
            input_box = self._find_comment_input(driver)

        if not input_box:
            return {
                "success": False,
                "message": "unable to locate comment input",
            }

        if not self._set_comment_text(driver, input_box, comment):
            return {
                "success": False,
                "message": "failed to fill comment input",
            }
        time.sleep(0.5)

        submit_button = self._find_comment_submit_button(driver)
        submitted = False
        if submit_button:
            submitted = self._safe_click_element(driver, submit_button)
            time.sleep(1.0)

        if not submitted:
            try:
                input_box.send_keys(Keys.ENTER)
                submitted = True
                time.sleep(1.0)
            except Exception:
                submitted = False

        if not submitted:
            return {
                "success": False,
                "message": "unable to submit comment",
            }

        posted = False
        try:
            body_text = driver.find_element(By.TAG_NAME, "body").text or ""
            snippet = comment[:10]
            if snippet and snippet in body_text:
                posted = True
        except Exception:
            posted = False

        return {
            "success": True,
            "message": "comment submitted",
            "state_confirmed": posted,
        }

    @staticmethod
    def _pick_note_focus_phrase(text: str, max_len: int = 16) -> str:
        clean = re.sub(r"#\S+", "", str(text or ""))
        segments = re.split(r"[。！？\n]", clean)
        for seg in segments:
            s = re.sub(r"\s+", "", seg)
            if 4 <= len(s) <= max_len:
                return s
        s = re.sub(r"\s+", "", clean)
        if not s:
            return ""
        return s[:max_len]

    @staticmethod
    def _pick_topic_keyword(title: str, content: str, topics: List[str]) -> str:
        for topic in topics or []:
            token = re.sub(r"[#\s]", "", str(topic or ""))
            if 2 <= len(token) <= 14:
                return token

        stopwords = {
            "今天",
            "这个",
            "真的",
            "一个",
            "我们",
            "你们",
            "自己",
            "就是",
            "因为",
            "然后",
            "可以",
            "已经",
            "感觉",
            "分享",
            "笔记",
            "小红书",
        }
        token_pool = _CJK_TOKEN_RE.findall(f"{title} {content}")
        for token in token_pool:
            if token in stopwords:
                continue
            if 2 <= len(token) <= 12:
                return token
        return ""

    def _build_comment_from_note_detail(
        self,
        note_detail: Dict[str, Any],
        style: str = "friendly",
        max_length: int = 60,
    ) -> str:
        """
        Build a personalized comment from note detail payload.
        """
        style = (style or "friendly").strip().lower()
        max_length = max(16, min(int(max_length or 60), 120))

        title = self._clean_text(note_detail.get("title"))
        content = self._clean_text(note_detail.get("content"))
        topics = note_detail.get("topics") or []

        analysis = self._analyze_note_content(title, content, topics)
        comment = self._generate_personalized_comment(analysis, style)
        comment = self._clean_text(comment)
        if len(comment) > max_length:
            comment = comment[:max_length].rstrip("，。,.!！~ ") + "。"
        return comment

    def _analyze_note_content(self, title: str, content: str, topics: List[str]) -> Dict[str, Any]:
        """
        Analyze note text to extract high-signal attributes for comment generation.
        """
        full_text = f"{title} {content} {' '.join(str(t) for t in topics)}".lower()

        content_type = "general"
        if any(kw in full_text for kw in ["教程", "教学", "保姆级", "手把手", "拆解", "干货"]):
            content_type = "tutorial"
        elif any(kw in full_text for kw in ["音效", "素材", "资源", "模板", "插件", "工具"]):
            content_type = "resource"
        elif any(kw in full_text for kw in ["分享", "心得", "经验", "总结", "笔记"]):
            content_type = "sharing"
        elif any(kw in full_text for kw in ["作品", "剪辑", "设计", "排版", "字幕"]):
            content_type = "portfolio"

        key_points: List[str] = []
        if "vlog" in full_text:
            key_points.append("vlog剪辑技巧")
        if "音效" in full_text:
            key_points.append("音效资源分享")
        if "字幕" in full_text or "排版" in full_text:
            key_points.append("视觉呈现技巧")
        if "网感" in full_text or "抽象" in full_text:
            key_points.append("网感剪辑风格")
        if "口播" in full_text:
            key_points.append("口播剪辑技巧")
        if "新手" in full_text or "入门" in full_text:
            key_points.append("新手友好")

        value_prop = ""
        if content_type == "tutorial":
            value_prop = "步骤清晰，容易上手"
        elif content_type == "resource":
            value_prop = "资源实用，能直接套用"
        elif content_type == "portfolio":
            value_prop = "完成度高，细节到位"
        elif content_type == "sharing":
            value_prop = "经验真实，信息密度高"

        specific_detail = ""
        version_match = re.search(r"(\d+\.\d+)", title)
        if version_match:
            specific_detail = f"{version_match.group(1)}版本"
        if "必备" in title or "必看" in title:
            specific_detail = f"{specific_detail} 必备推荐".strip()

        return {
            "content_type": content_type,
            "key_points": key_points[:3],
            "value_proposition": value_prop,
            "specific_detail": specific_detail,
            "title_snippet": title[:20] if title else "",
        }

    def _generate_personalized_comment(self, analysis: Dict[str, Any], style: str) -> str:
        content_type = analysis.get("content_type", "general")
        key_points = analysis.get("key_points", [])
        value_prop = analysis.get("value_proposition", "")
        detail = analysis.get("specific_detail", "")

        if style == "professional":
            if content_type == "tutorial":
                templates = [
                    f"这个教程拆解得很系统，{value_prop}，学习成本很低。",
                    f"关于{key_points[0] if key_points else '这个技巧'}的讲解很到位，实操性很强。",
                    f"{detail if detail else '内容结构'}清晰，从思路到步骤都讲明白了。",
                ]
            elif content_type == "resource":
                templates = [
                    f"{key_points[0] if key_points else '这组资源'}很实用，{value_prop}。",
                    f"{detail if detail else '素材整理'}很细致，检索和复用都很方便。",
                    "资源质量不错，感谢你的整理和分享。",
                ]
            elif content_type == "portfolio":
                templates = [
                    f"作品质量在线，{key_points[0] if key_points else '细节处理'}很加分。",
                    f"整体质感很好，{value_prop}，有参考价值。",
                    f"{detail if detail else '完成度'}很高，能看出专业积累。",
                ]
            else:
                templates = [
                    f"{value_prop if value_prop else '这篇内容'}很有启发，感谢分享。",
                    f"{key_points[0] if key_points else '观点'}表达清楚，信息量很足。",
                    f"{detail if detail else '内容'}很扎实，读完收获不少。",
                ]
        elif style == "concise":
            templates = [
                f"{key_points[0] if key_points else '内容'}很实用，收藏了。",
                f"{detail if detail else value_prop if value_prop else '讲得很好'}，感谢分享。",
                "这个很有用，记下了。",
                "说得清楚，学到了。",
            ]
        else:
            if content_type == "tutorial":
                templates = [
                    f"讲得好清楚，{value_prop}，对新手太友好了。",
                    f"{detail if detail else '这个教程'}来得很及时，正好在找相关方法。",
                    f"{key_points[0] if key_points else '这个点'}解释得很透彻，已收藏。",
                ]
            elif content_type == "resource":
                templates = [
                    f"{key_points[0] if key_points else '这份资源'}太实用了，{value_prop}。",
                    f"{detail if detail else '这波整理'}很省时间，感谢分享。",
                    "资源质量很好，直接能用，帮大忙了。",
                ]
            elif content_type == "portfolio":
                templates = [
                    f"这组作品很有感觉，{value_prop}。",
                    f"{key_points[0] if key_points else '细节'}处理得很棒，审美在线。",
                    f"{detail if detail else '完成度'}很高，期待你后续作品。",
                ]
            else:
                templates = [
                    f"{key_points[0] if key_points else '这个观点'}很有启发，感谢分享。",
                    f"{detail if detail else '这篇内容'}很走心，看完很有共鸣。",
                    f"{value_prop if value_prop else '内容很实在'}，对我很有帮助。",
                ]

        import random

        comment = random.choice(templates)
        if not comment or len(comment.strip()) < 8:
            comment = "内容很有启发，感谢分享。"
        return self._clean_text(comment)

    def like_note(self, note_url: str) -> Dict[str, Any]:
        driver = None
        browser_manager = None
        try:
            driver, browser_manager, cookies_loaded = self._prepare_driver()
            detail = self._analyze_note_detail_with_driver(driver, note_url)
            detail["cookies_loaded"] = cookies_loaded
            detail["analyzed_at"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            if not detail.get("success"):
                return detail

            like_result = self._like_current_note(driver)
            return {
                "success": bool(like_result.get("success")),
                "message": like_result.get("message", "like failed"),
                "note_url": detail.get("note_url") or note_url,
                "note_id": detail.get("note_id"),
                "title": detail.get("title"),
                "like_result": like_result,
                "analyzed_at": detail.get("analyzed_at"),
                "cookies_loaded": cookies_loaded,
            }
        except Exception as exc:
            logger.error(f"like_note failed: {exc}")
            return {
                "success": False,
                "note_url": note_url,
                "message": f"like_note failed: {exc}",
            }
        finally:
            if browser_manager:
                browser_manager.close_driver()

    def comment_note(
        self,
        note_url: str,
        comment: str,
        auto_like: bool = False,
    ) -> Dict[str, Any]:
        clean_comment = self._clean_text(comment)
        if not clean_comment:
            return {"success": False, "note_url": note_url, "message": "comment is required"}

        if len(clean_comment) > 120:
            clean_comment = clean_comment[:120].rstrip()

        driver = None
        browser_manager = None
        try:
            driver, browser_manager, cookies_loaded = self._prepare_driver()
            detail = self._analyze_note_detail_with_driver(driver, note_url)
            detail["cookies_loaded"] = cookies_loaded
            detail["analyzed_at"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            if not detail.get("success"):
                return detail

            like_result: Dict[str, Any] = {"success": True, "skipped": True}
            if auto_like:
                like_result = self._like_current_note(driver)

            comment_result = self._submit_comment_on_current_note(driver, clean_comment)
            success = bool(comment_result.get("success")) and bool(like_result.get("success"))
            return {
                "success": success,
                "message": "ok" if success else comment_result.get("message", "comment failed"),
                "note_url": detail.get("note_url") or note_url,
                "note_id": detail.get("note_id"),
                "title": detail.get("title"),
                "comment_text": clean_comment,
                "auto_like": auto_like,
                "like_result": like_result,
                "comment_result": comment_result,
                "analyzed_at": detail.get("analyzed_at"),
                "cookies_loaded": cookies_loaded,
            }
        except Exception as exc:
            logger.error(f"comment_note failed: {exc}")
            return {
                "success": False,
                "note_url": note_url,
                "message": f"comment_note failed: {exc}",
            }
        finally:
            if browser_manager:
                browser_manager.close_driver()

    def analyze_and_comment_note(
        self,
        note_url: str,
        auto_like: bool = True,
        comment_style: str = "friendly",
        custom_comment: str = "",
        max_comment_length: int = 60,
    ) -> Dict[str, Any]:
        driver = None
        browser_manager = None
        try:
            driver, browser_manager, cookies_loaded = self._prepare_driver()
            detail = self._analyze_note_detail_with_driver(driver, note_url)
            detail["cookies_loaded"] = cookies_loaded
            detail["analyzed_at"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            if not detail.get("success"):
                return detail

            if custom_comment and custom_comment.strip():
                comment_text = self._clean_text(custom_comment)[:120]
            else:
                comment_text = self._build_comment_from_note_detail(
                    detail,
                    style=comment_style,
                    max_length=max_comment_length,
                )

            like_result: Dict[str, Any] = {"success": True, "skipped": True}
            if auto_like:
                like_result = self._like_current_note(driver)

            comment_result = self._submit_comment_on_current_note(driver, comment_text)
            success = bool(comment_result.get("success")) and bool(like_result.get("success"))

            return {
                "success": success,
                "message": "ok" if success else comment_result.get("message", "interaction failed"),
                "note_url": detail.get("note_url") or note_url,
                "note_id": detail.get("note_id"),
                "title": detail.get("title"),
                "content": detail.get("content"),
                "topics": detail.get("topics") or [],
                "generated_comment": comment_text,
                "comment_style": comment_style,
                "custom_comment_used": bool(custom_comment and custom_comment.strip()),
                "auto_like": auto_like,
                "like_result": like_result,
                "comment_result": comment_result,
                "note_detail": detail,
                "analyzed_at": detail.get("analyzed_at"),
                "cookies_loaded": cookies_loaded,
            }
        except Exception as exc:
            logger.error(f"analyze_and_comment_note failed: {exc}")
            return {
                "success": False,
                "note_url": note_url,
                "message": f"analyze_and_comment_note failed: {exc}",
            }
        finally:
            if browser_manager:
                browser_manager.close_driver()

    def analyze_account_note_detail(
        self,
        keyword: str,
        account_rank: int = 1,
        note_index: int = 1,
        prefer_note_type: str = "",
        max_scan: int = 8,
    ) -> Dict[str, Any]:
        """
        Search account by keyword, then analyze one specific note in detail.
        """
        if not keyword or not keyword.strip():
            return {"success": False, "message": "keyword is required"}

        account_rank = max(1, int(account_rank or 1))
        note_index = max(1, int(note_index or 1))
        max_scan = max(1, min(int(max_scan or 8), 20))

        driver = None
        browser_manager = None

        try:
            driver, browser_manager, cookies_loaded = self._prepare_driver()
            search_url = f"https://www.xiaohongshu.com/search_result?keyword={quote(keyword)}&type=51"
            logger.info(
                "Analyze account note detail: "
                f"keyword={keyword}, account_rank={account_rank}, note_index={note_index}, prefer_note_type={prefer_note_type}"
            )
            driver.get(search_url)
            time.sleep(5)

            if self._is_web_login_required(driver):
                login_wait_seconds = int(os.getenv("WEB_LOGIN_WAIT_SECONDS", "30"))
                if not self._wait_for_web_login(driver, timeout_seconds=login_wait_seconds):
                    return {
                        "success": False,
                        "keyword": keyword,
                        "message": "检测到主页未登录，等待手动登录超时。",
                        "login_required": True,
                    }
                self._persist_runtime_cookies(driver)
                driver.get(search_url)
                time.sleep(4)

            self._switch_to_user_tab_if_possible(driver)
            time.sleep(1)
            candidates = self._collect_profile_links(
                driver,
                max_candidates=max(20, account_rank * 3),
                exclude_user_ids=self._self_user_ids,
            )
            if not candidates:
                try:
                    driver.execute_script("window.scrollTo(0, document.body.scrollHeight * 0.6);")
                except Exception:
                    pass
                time.sleep(2)
                candidates = self._collect_profile_links(
                    driver,
                    max_candidates=max(20, account_rank * 3),
                    exclude_user_ids=self._self_user_ids,
                )
            candidates = self._sort_profile_candidates_by_keyword(keyword, candidates)
            if len(candidates) < account_rank:
                return {
                    "success": False,
                    "keyword": keyword,
                    "message": f"账号候选不足，期望第{account_rank}个，仅找到{len(candidates)}个。",
                    "candidates_found": len(candidates),
                }

            account = candidates[account_rank - 1]
            driver.get(account["profile_url"])
            time.sleep(4)
            if self._is_web_login_required(driver):
                return {
                    "success": False,
                    "keyword": keyword,
                    "message": "进入目标账号主页后仍检测到登录墙，请先完成网页登录。",
                    "error_type": "login_required",
                    "account": account,
                }
            expected_uid = (account.get("user_id") or "").strip().lower()
            actual_uid = (self._extract_user_id_from_url(driver.current_url) or "").strip().lower()
            if expected_uid and actual_uid and expected_uid != actual_uid:
                return {
                    "success": False,
                    "keyword": keyword,
                    "message": "账号主页发生重定向，疑似命中导航里的“我的主页”，已中止本次分析。",
                    "error_type": "profile_redirect_mismatch",
                    "account_expected": account,
                    "actual_profile_url": driver.current_url,
                }
            account_summary = self._analyze_profile_page(driver)

            notes = self._collect_note_candidates(driver, max_candidates=80)
            if not notes:
                return {
                    "success": False,
                    "keyword": keyword,
                    "account": account,
                    "message": "该账号主页未抓到可分析笔记链接。",
                }
            account_uid = (account.get("user_id") or "").strip().lower()
            if account_uid:
                scoped_notes = [
                    note
                    for note in notes
                    if not note.get("source_user_id")
                    or str(note.get("source_user_id")).strip().lower() == account_uid
                ]
                if scoped_notes:
                    notes = scoped_notes

            start_idx = note_index - 1
            if start_idx >= len(notes):
                return {
                    "success": False,
                    "keyword": keyword,
                    "account": account,
                    "message": f"该账号仅抓到{len(notes)}条笔记，note_index={note_index}超出范围。",
                    "notes_found": len(notes),
                }

            skipped: List[Dict[str, Any]] = []
            picked = None
            for idx in range(start_idx, min(len(notes), start_idx + max_scan)):
                note_candidate = notes[idx]
                detail = self._analyze_note_detail_with_driver(
                    driver,
                    note_candidate["note_url"],
                    allow_login_wait=False,
                )
                if not detail.get("success"):
                    skipped.append(
                        {
                            "note_id": note_candidate.get("note_id"),
                            "note_url": note_candidate.get("note_url"),
                            "reason": detail.get("message"),
                            "error_type": detail.get("error_type"),
                        }
                    )
                    if detail.get("error_type") == "login_required":
                        return {
                            "success": False,
                            "keyword": keyword,
                            "message": "分析笔记时触发登录墙，已停止继续跳转，避免反复刷新登录页。",
                            "error_type": "login_required",
                            "account": account,
                            "account_summary": account_summary,
                            "notes_found": len(notes),
                            "skipped_notes": skipped,
                        }
                    continue

                if prefer_note_type:
                    prefer = prefer_note_type.strip().lower()
                    candidate_type = (detail.get("note_type") or "").lower()
                    is_video = bool(detail.get("is_video"))
                    if prefer == "video" and not (is_video or "video" in candidate_type):
                        skipped.append(
                            {
                                "note_id": detail.get("note_id"),
                                "note_url": detail.get("note_url"),
                                "reason": "not_video",
                                "error_type": "type_mismatch",
                            }
                        )
                        continue
                    if prefer == "image" and (is_video or "video" in candidate_type):
                        skipped.append(
                            {
                                "note_id": detail.get("note_id"),
                                "note_url": detail.get("note_url"),
                                "reason": "not_image",
                                "error_type": "type_mismatch",
                            }
                        )
                        continue

                picked = {
                    "candidate_index": idx + 1,
                    "candidate": note_candidate,
                    "detail": detail,
                }
                break

            if not picked:
                return {
                    "success": False,
                    "keyword": keyword,
                    "message": "未找到符合条件的可分析笔记（可能都不可访问或类型不匹配）。",
                    "account": account,
                    "account_summary": account_summary,
                    "notes_found": len(notes),
                    "skipped_notes": skipped,
                }

            return {
                "success": True,
                "keyword": keyword,
                "cookies_loaded": cookies_loaded,
                "account_rank": account_rank,
                "requested_note_index": note_index,
                "matched_note_index": picked["candidate_index"],
                "prefer_note_type": prefer_note_type,
                "account": account,
                "account_summary": account_summary,
                "interaction_note_url": picked["detail"].get("interaction_note_url")
                or picked["candidate"].get("note_url"),
                "note_detail": picked["detail"],
                "skipped_notes": skipped,
                "analyzed_at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
            }
        except Exception as exc:
            logger.error(f"analyze_account_note_detail failed: {exc}")
            return {
                "success": False,
                "keyword": keyword,
                "message": f"analyze_account_note_detail failed: {exc}",
            }
        finally:
            if browser_manager:
                browser_manager.close_driver()

    @staticmethod
    def _derive_account_tags(page_text: str) -> Dict[str, List[str]]:
        categories = {
            "education": ["课程", "教程", "教学", "培训", "学习", "实战"],
            "ecommerce": ["开店", "电商", "店铺", "变现", "副业", "带货"],
            "video_editing": ["剪辑", "视频", "pr", "ae", "后期", "拍摄"],
            "growth": ["运营", "涨粉", "流量", "爆款", "推广", "引流"],
        }

        lowered = page_text.lower()
        found: Dict[str, List[str]] = {}
        for label, words in categories.items():
            hits = [word for word in words if word.lower() in lowered]
            if hits:
                found[label] = hits
        return found

    def _analyze_profile_page(self, driver: Any) -> Dict[str, Any]:
        url = driver.current_url
        body_text = ""
        try:
            body_text = driver.find_element(By.TAG_NAME, "body").text or ""
        except Exception:
            pass

        page_lines = [line.strip() for line in body_text.splitlines() if line.strip()]

        nickname = self._first_non_empty(
            [
                self._first_visible_text(
                    driver,
                    [
                        "h1",
                        "[class*='user-name']",
                        "[class*='nickname']",
                        "[class*='name']",
                    ],
                    max_len=40,
                ),
                page_lines[0] if page_lines else "",
            ]
        )

        bio = self._first_visible_text(
            driver,
            [
                "[class*='desc']",
                "[class*='bio']",
                "[class*='introduction']",
                "[class*='profile'] [class*='text']",
            ],
            max_len=160,
        )

        followers = self._extract_metric(page_lines, ["粉丝"])
        following = self._extract_metric(page_lines, ["关注"])
        likes = self._extract_metric(page_lines, ["获赞与收藏", "获赞", "点赞"])
        notes_count = self._extract_metric(page_lines, ["笔记"])

        note_titles = self._extract_note_titles(driver, limit=12)
        account_tags = self._derive_account_tags(body_text)

        return {
            "profile_url": url,
            "user_id": self._extract_user_id_from_url(url),
            "nickname": nickname,
            "bio": bio,
            "stats": {
                "followers": followers,
                "following": following,
                "likes": likes,
                "notes_count": notes_count,
            },
            "recent_note_titles": note_titles,
            "account_tags": account_tags,
        }

    def _switch_to_user_tab_if_possible(self, driver: Any) -> None:
        # Best effort only.
        user_tab_xpaths = [
            "//*[text()='鐢ㄦ埛']",
            "//*[contains(text(),'鐢ㄦ埛')]",
            "//*[text()='Users']",
            "//*[contains(text(),'Users')]",
        ]
        for xpath in user_tab_xpaths:
            try:
                elements = driver.find_elements(By.XPATH, xpath)
            except Exception:
                continue
            for element in elements:
                try:
                    if not element.is_displayed():
                        continue
                    element.click()
                    time.sleep(1)
                    return
                except Exception:
                    continue

    def _sort_profile_candidates_by_keyword(
        self, keyword: str, candidates: List[Dict[str, str]]
    ) -> List[Dict[str, str]]:
        kw = (keyword or "").strip().lower()
        if not kw or not candidates:
            return candidates

        def _score(item: Dict[str, str]) -> int:
            name = str(item.get("display_name") or "").strip().lower()
            if not name:
                return 0
            if name == kw:
                return 120
            if kw in name:
                return 80

            score = 0
            for token in re.findall(r"[\u4e00-\u9fffA-Za-z0-9]{2,24}", kw):
                if token and token in name:
                    score += 10
            return score

        if not any(_score(candidate) > 0 for candidate in candidates):
            return candidates

        indexed = list(enumerate(candidates))
        indexed.sort(key=lambda item: (-_score(item[1]), item[0]))
        return [item[1] for item in indexed]

    def _collect_profile_links(
        self,
        driver: Any,
        max_candidates: int = 20,
        exclude_user_ids: Optional[Set[str]] = None,
    ) -> List[Dict[str, str]]:
        candidates: List[Dict[str, Any]] = []
        seen_user_ids = set()
        exclude_user_ids = {str(uid).lower() for uid in (exclude_user_ids or set())}

        try:
            anchors = driver.find_elements(By.XPATH, "//a[contains(@href, '/user/profile/')]")
        except Exception:
            anchors = []

        for anchor in anchors:
            try:
                if not anchor.is_displayed():
                    continue
                href = (anchor.get_attribute("href") or "").strip()
                if "/user/profile/" not in href:
                    continue
                user_id = self._extract_user_id_from_url(href)
                if not user_id:
                    continue
                user_id = user_id.lower()
                if user_id in seen_user_ids:
                    continue
                if user_id.lower() in exclude_user_ids:
                    continue

                display_name = (anchor.text or "").splitlines()
                display_name = display_name[0].strip() if display_name else ""
                y_pos = int((anchor.location or {}).get("y", -1))

                parsed = urlparse(href)
                query = parse_qs(parsed.query)
                xsec_source = ",".join(query.get("xsec_source", []))
                has_search_marker = (
                    "xsec_token" in query
                    or "pc_search" in xsec_source
                    or "search" in xsec_source
                )

                seen_user_ids.add(user_id)
                candidates.append(
                    {
                        "user_id": user_id,
                        "profile_url": href,
                        "display_name": display_name,
                        "y_pos": y_pos,
                        "has_search_marker": has_search_marker,
                    }
                )
                if len(candidates) >= max_candidates:
                    break
            except Exception:
                continue

        # Remove obvious self/nav entries (e.g., top-right "鎴? link).
        self_name_markers = {"我", "我的", "我自己", "me", "my"}
        self_ids = {
            c["user_id"]
            for c in candidates
            if (c.get("display_name") or "").strip().lower() in self_name_markers
        }
        if self_ids:
            candidates = [c for c in candidates if c.get("user_id") not in self_ids]
        if exclude_user_ids:
            candidates = [
                c for c in candidates if str(c.get("user_id") or "").lower() not in exclude_user_ids
            ]

        # Prefer real search-result cards if markers exist.
        if any(c.get("has_search_marker") for c in candidates):
            candidates = [c for c in candidates if c.get("has_search_marker")]

        # Final guard: drop top-area links that are likely nav/profile shortcuts.
        candidates = [
            c
            for c in candidates
            if not (
                int(c.get("y_pos", -1)) >= 0
                and int(c.get("y_pos", -1)) < 360
                and not c.get("has_search_marker")
            )
        ]

        # Keep deterministic order by vertical position.
        candidates.sort(key=lambda item: int(item.get("y_pos", 999999)))

        return [
            {
                "user_id": c.get("user_id", ""),
                "profile_url": c.get("profile_url", ""),
                "display_name": c.get("display_name", ""),
            }
            for c in candidates
            if c.get("user_id") and c.get("profile_url")
        ]

    def _is_web_login_required(self, driver: Any) -> bool:
        """Detect whether current public page is blocked by the web login wall."""
        try:
            body = driver.find_element(By.TAG_NAME, "body").text or ""
        except Exception:
            return False

        # If profile links already exist, treat as logged/accessible.
        try:
            profile_links = driver.find_elements(By.XPATH, "//a[contains(@href, '/user/profile/')]")
            if profile_links:
                return False
        except Exception:
            pass

        markers = [
            "验证码登录",
            "手机号",
            "获取验证码",
            "登录后查看更多",
            "我已阅读并同意",
            "服务协议",
            "+86",
        ]
        hit_count = sum(1 for marker in markers if marker in body)
        if hit_count >= 2:
            return True

        # Fallback: login-like form fields.
        try:
            login_inputs = driver.find_elements(
                By.XPATH,
                "//input[@type='tel' or @type='password' or contains(@placeholder, '手机号') or contains(@placeholder, '验证码')]",
            )
            if login_inputs and hit_count >= 1:
                return True
        except Exception:
            pass

        return False

    def _wait_for_web_login(self, driver: Any, timeout_seconds: int = 90) -> bool:
        """
        Wait for user to complete web login in the opened browser window.
        """
        timeout_seconds = max(10, int(timeout_seconds))
        start_time = time.time()
        logger.info(
            f"Public page requires login. Waiting up to {timeout_seconds}s for manual web login..."
        )

        while time.time() - start_time < timeout_seconds:
            if not self._is_web_login_required(driver):
                logger.info("Web login wall cleared.")
                return True
            time.sleep(2)

        logger.warning("Timed out waiting for manual web login.")
        return False

    @staticmethod
    def _merge_cookies(existing: List[Dict[str, Any]], incoming: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        merged_map: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
        for cookie in existing or []:
            key = (
                cookie.get("name", ""),
                cookie.get("domain", ""),
                cookie.get("path", "/"),
            )
            merged_map[key] = cookie
        for cookie in incoming or []:
            key = (
                cookie.get("name", ""),
                cookie.get("domain", ""),
                cookie.get("path", "/"),
            )
            merged_map[key] = cookie
        return list(merged_map.values())

    def _persist_runtime_cookies(self, driver: Any) -> int:
        """Save current browser cookies back to local cookie file (merge mode)."""
        cookie_manager = CookieManager(self.config)
        existing = cookie_manager.load_cookies() or []
        current = driver.get_cookies() or []
        merged = self._merge_cookies(existing, current)
        self._self_user_ids = self._extract_self_user_ids_from_cookies(merged)
        validation_result = {
            "found_critical": [
                c.get("name")
                for c in merged
                if c.get("name") in CRITICAL_CREATOR_COOKIES
            ],
            "missing_critical": [],
            "total_cookies": len(merged),
        }
        # Reuse existing persistence format.
        cookie_manager._save_cookies_to_file(merged, validation_result)
        return len(merged)

    def search_and_analyze_accounts(self, keyword: str, limit: int = 3) -> Dict[str, Any]:
        if not keyword or not keyword.strip():
            return {
                "success": False,
                "message": "keyword is required",
            }

        limit = max(1, min(int(limit or 3), 10))
        driver = None
        browser_manager = None

        try:
            driver, browser_manager, cookies_loaded = self._prepare_driver()
            search_url = f"https://www.xiaohongshu.com/search_result?keyword={quote(keyword)}&type=51"
            logger.info(f"Search accounts: {keyword}, url={search_url}")
            driver.get(search_url)
            time.sleep(5)

            # If homepage is not logged in, wait for manual login once and persist cookies.
            if self._is_web_login_required(driver):
                login_wait_seconds = int(os.getenv("WEB_LOGIN_WAIT_SECONDS", "30"))
                if not self._wait_for_web_login(driver, timeout_seconds=login_wait_seconds):
                    return {
                        "success": False,
                        "keyword": keyword,
                        "login_required": True,
                        "message": (
                            "检测到小红书主页未登录，等待手动登录超时。"
                            "请在浏览器完成主页登录后重试。"
                        ),
                    }

                saved_count = self._persist_runtime_cookies(driver)
                logger.info(f"Persisted cookies after web login: {saved_count}")
                # Reopen search page using fresh authenticated cookies.
                driver.get(search_url)
                time.sleep(4)

            self._switch_to_user_tab_if_possible(driver)
            time.sleep(1)

            candidates = self._collect_profile_links(
                driver,
                max_candidates=max(12, limit * 4),
                exclude_user_ids=self._self_user_ids,
            )
            if not candidates:
                # Retry after one scroll to trigger lazy-loaded cards.
                try:
                    driver.execute_script("window.scrollTo(0, document.body.scrollHeight * 0.6);")
                except Exception:
                    pass
                time.sleep(2)
                candidates = self._collect_profile_links(
                    driver,
                    max_candidates=max(12, limit * 4),
                    exclude_user_ids=self._self_user_ids,
                )
            candidates = self._sort_profile_candidates_by_keyword(keyword, candidates)
            if not candidates and keyword.strip().isdigit():
                candidates = [
                    {
                        "user_id": keyword.strip(),
                        "profile_url": f"https://www.xiaohongshu.com/user/profile/{keyword.strip()}",
                        "display_name": "",
                    }
                ]

            analyzed_accounts: List[Dict[str, Any]] = []
            for index, candidate in enumerate(candidates[:limit], start=1):
                driver.get(candidate["profile_url"])
                time.sleep(4)

                expected_uid = candidate.get("user_id")
                actual_uid = self._extract_user_id_from_url(driver.current_url)
                if expected_uid and actual_uid and expected_uid != actual_uid:
                    logger.warning(
                        "Profile redirect mismatch: "
                        f"expected={expected_uid}, actual={actual_uid}, "
                        f"url={driver.current_url}"
                    )
                    continue

                account_data = self._analyze_profile_page(driver)
                if not account_data.get("nickname") and candidate.get("display_name"):
                    account_data["nickname"] = candidate["display_name"]
                account_data["search_rank"] = index
                analyzed_accounts.append(account_data)

            return {
                "success": True,
                "keyword": keyword,
                "searched_at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
                "cookies_loaded": cookies_loaded,
                "candidates_found": len(candidates),
                "accounts_analyzed": len(analyzed_accounts),
                "message": "ok" if analyzed_accounts else "未抓取到账号结果，请确认关键词或登录状态。",
                "accounts": analyzed_accounts,
            }
        except Exception as exc:
            logger.error(f"search_and_analyze_accounts failed: {exc}")
            return {
                "success": False,
                "keyword": keyword,
                "message": f"search_and_analyze_accounts failed: {exc}",
            }
        finally:
            if browser_manager:
                browser_manager.close_driver()

    def get_hot_topics_snapshot(self, keyword: str = "鐑偣", limit: int = 15) -> Dict[str, Any]:
        keyword = (keyword or "鐑偣").strip()
        limit = max(1, min(int(limit or 15), 50))
        driver = None
        browser_manager = None

        try:
            driver, browser_manager, cookies_loaded = self._prepare_driver()
            search_url = f"https://www.xiaohongshu.com/search_result?keyword={quote(keyword)}&type=0"
            logger.info(f"Hot-topic snapshot: {keyword}, url={search_url}")
            driver.get(search_url)
            time.sleep(5)

            text_pool: List[str] = []

            # 1) Keywords from search links
            try:
                links = driver.find_elements(By.CSS_SELECTOR, "a[href*='search_result?keyword=']")
            except Exception:
                links = []
            for link in links:
                try:
                    href = link.get_attribute("href") or ""
                    if "keyword=" not in href:
                        continue
                    query = parse_qs(urlparse(href).query)
                    words = query.get("keyword", [])
                    for word in words:
                        text_pool.append(unquote(word).strip())
                except Exception:
                    continue

            # 2) Hashtags from full text
            try:
                body_text = driver.find_element(By.TAG_NAME, "body").text or ""
            except Exception:
                body_text = ""
            text_pool.extend(_HASH_TAG_RE.findall(body_text))

            # 3) Potential note/topic titles
            selectors = [
                "[class*='title']",
                "[class*='topic']",
                "[class*='tag']",
                "a[href*='/explore/']",
            ]
            for selector in selectors:
                try:
                    elements = driver.find_elements(By.CSS_SELECTOR, selector)
                except Exception:
                    continue
                for element in elements:
                    try:
                        if not element.is_displayed():
                            continue
                        text = (element.text or "").strip()
                    except Exception:
                        continue
                    if not text:
                        continue
                    text_pool.extend(_CJK_TOKEN_RE.findall(text))

            # Normalize and score
            normalized: List[str] = []
            for item in text_pool:
                token = (item or "").strip().strip("#").strip()
                if not token:
                    continue
                if token.startswith("http"):
                    continue
                if not (2 <= len(token) <= 24):
                    continue
                normalized.append(token)

            counter = Counter(normalized)
            hot_topics = [
                {"topic": topic, "score": score}
                for topic, score in counter.most_common(limit)
            ]

            return {
                "success": True,
                "keyword": keyword,
                "snapshot_at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
                "cookies_loaded": cookies_loaded,
                "topic_count": len(hot_topics),
                "hot_topics": hot_topics,
                "note": "This is a real-time page snapshot, not an official full ranking API.",
            }
        except Exception as exc:
            logger.error(f"get_hot_topics_snapshot failed: {exc}")
            return {
                "success": False,
                "keyword": keyword,
                "message": f"get_hot_topics_snapshot failed: {exc}",
            }
        finally:
            if browser_manager:
                browser_manager.close_driver()

"""
M2: AI Tạo Sinh & Tối Ưu Hóa Bài Đăng Mạng Xã Hội (Facebook & Threads) tích hợp Gemini 4 Hydrogen API.
"""

import ast
import json
import logging
import os
import re
import socket
import unicodedata
import urllib.parse
from typing import Any, Dict, List, Optional, Tuple

from src.eval.scorer import VIETNAMESE_STOPWORDS

import requests
from dotenv import load_dotenv

load_dotenv(override=False)

logger = logging.getLogger("ai.generator")
_CACHED_ROUTER_BASE_URL: Optional[str] = None

PROMPTS = {
    "trend": "Phong cách bắt trend sôi động (Theanh28, Beatvn): giọng văn cuốn hút, dùng icon tinh tế (🔥, 👀), gần gũi và dễ lan tỏa.",
    "deep": "Phong cách phân tích chuyên sâu: chuyên nghiệp, góc nhìn đa chiều, lập luận logic, văn phong sắc sảo.",
    "brief": "Phong cách tin vắn cô đọng: trực diện vào thông tin và dữ liệu cốt lõi, súc tích, dễ quét mắt.",
}

FACEBOOK_SYSTEM_PROMPT = """Bạn là Biên tập viên Nội dung Mạng Xã Hội.
Nhiệm vụ: Chuyển thể tin tức thời sự thành bản nháp bài đăng Facebook (v1) tự nhiên, mạch lạc và dễ đọc.
YÊU CẦU CƠ BẢN:
1. HOOK: Câu mở đầu dạng trần thuật giới thiệu trực tiếp tâm điểm sự kiện.
2. BODY: Tóm lược diễn biến chính thành 2-3 đoạn rõ ràng, bám sát thông tin từ tin gốc.
3. CTA: Câu kết đúc rút nhận định hoặc lời nhắn ngắn gọn khép lại bài viết.
4. HASHTAGS: 3-4 hashtag liên quan.
ĐẦU RA BẮT BUỘC DUY NHẤT 1 KHỐI JSON:
{"hook":"...", "body":"Đoạn 1\\n\\nĐoạn 2\\n\\nĐoạn 3", "cta":"...", "hashtags":["#tintuc","#xuhuong"], "full_post":"..."}"""

THREADS_SYSTEM_PROMPT = """Bạn là Biên tập viên Nội dung Threads.
Nhiệm vụ: Chuyển thể tin tức thành bản nháp bài viết ngắn (v1) tự nhiên, súc tích.
YÊU CẦU CƠ BẢN:
1. HOOK: Câu mở đầu dạng trần thuật ngắn gọn nêu thẳng chủ đề chính của tin tức.
2. BODY: 1 đoạn ngắn tóm tắt điểm đáng chú ý nhất từ tin gốc.
3. CTA: Một câu nhận xét ngắn khép lại bài viết.
4. HASHTAGS: 1-2 hashtag liên quan.
ĐẦU RA BẮT BUỘC DUY NHẤT 1 KHỐI JSON:
{"hook":"...", "body":"...", "cta":"...", "hashtags":["#threads","#xuhuong"], "full_post":"..."}"""


def is_port_reachable(host: str, port: int, timeout: float = 0.3) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _probe_url(url: str, timeout: float = 0.25) -> bool:
    parsed = urllib.parse.urlparse(url)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    return is_port_reachable(host, port, timeout=timeout)


def detect_router_base_url() -> str:
    """Phát hiện endpoint API hoạt động (.env ưu tiên tuyệt đối, fallback localhost hoặc cloud)."""
    global _CACHED_ROUTER_BASE_URL
    env_url = os.getenv("ROUTER_BASE_URL", "").strip()
    if env_url:
        _CACHED_ROUTER_BASE_URL = env_url.rstrip("/")
        return _CACHED_ROUTER_BASE_URL
    if _CACHED_ROUTER_BASE_URL and _probe_url(_CACHED_ROUTER_BASE_URL, timeout=0.5):
        return _CACHED_ROUTER_BASE_URL

    candidates = [
        "http://127.0.0.1:20128/v1",
        "http://localhost:20128/v1",
        "https://ai-api.rynne.indevs.in/v1",
    ]
    seen = set()
    for raw in candidates:
        clean = raw.rstrip("/")
        if clean in seen:
            continue
        seen.add(clean)
        if _probe_url(clean, timeout=0.8):
            _CACHED_ROUTER_BASE_URL = clean
            return clean

    _CACHED_ROUTER_BASE_URL = "https://ai-api.rynne.indevs.in/v1"
    return _CACHED_ROUTER_BASE_URL


def resolve_model_candidates() -> List[str]:
    """Danh sách model Gemini 4 Hydrogen ưu tiên, kèm dự phòng tự động khi hết quota."""
    env_model = os.getenv("ROUTER_MODEL", "ag/gemini-4-hydrogen-medium").strip()
    raw: List[str] = []
    if env_model:
        raw.append(env_model if "/" in env_model else f"ag/{env_model}")
    raw.extend([
        "ag/gemini-4-hydrogen-medium",
        "ag/gemini-4-hydrogen-high",
        "ag/gemini-4-hydrogen-low",
        "ag/gemini-4-hydrogen-extra",
        "ag/gemini-4-hydrogen",
        "ag/gemini-3.5-flash-lite",
        "ag/gemini-3.8-flash-high",
    ])
    return list(dict.fromkeys(m for m in raw if m))


def _clean_str_field(val: object) -> str:
    if not val:
        return ""
    text = str(val).strip()
    if "\\u" in text:
        try:
            text = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), text)
        except Exception:
            pass
    return text.replace('\\"', '"').replace("\\'", "'").strip()


def _normalize_tags(raw_tags: Any) -> List[str]:
    if isinstance(raw_tags, list):
        items = [str(t) for t in raw_tags]
    elif isinstance(raw_tags, str):
        items = re.split(r"[, ]+", raw_tags)
    else:
        return []
    return [f"#{t.lstrip('#').strip()}" for t in items if t.strip()]


def _assemble_post(result: Dict[str, Any], raw_text: str, platform: str) -> Dict[str, Any]:
    """Hoàn thiện trường full_post từ các phần AI đã trả về (không chèn văn bản mẫu giả)."""
    plat = _norm_platform(platform)
    parts = [result[k].strip() for k in ("hook", "body", "cta") if result.get(k, "").strip()]
    tags_str = " ".join(result.get("hashtags", []))
    if not result.get("full_post"):
        if parts:
            result["full_post"] = "\n\n".join(parts + ([tags_str] if tags_str else []))
        elif raw_text.strip():
            result["full_post"] = raw_text.strip()
            result["body"] = raw_text.strip()
    result["platform"] = plat
    return result


def _regex_extract_field(text: str, key_pattern: str, next_keys: str) -> str:
    match = re.search(rf'"(?:{key_pattern})"\s*:\s*"((?:[^"\\]|\\.)*)"', text, re.DOTALL)
    if not match and next_keys:
        match = re.search(rf'"(?:{key_pattern})"\s*:\s*"(.*?)"\s*,\s*"(?:{next_keys})', text, re.DOTALL)
    return _clean_str_field(match.group(1)) if match else ""


def self_healing_json_parser(raw_text: str, platform: str = "facebook") -> Dict[str, Any]:
    """Bộ phân tích JSON tự phục hồi cho phản hồi từ Gemini (loại bỏ code fence, sửa trailing comma, tách regex)."""
    result: Dict[str, Any] = {"hook": "", "body": "", "cta": "", "hashtags": [], "full_post": "", "platform": platform}
    parsed = raw_text if isinstance(raw_text, dict) else None
    text = "" if parsed is not None else str(raw_text or "").strip()

    if parsed is None and not text:
        return result

    if parsed is None:
        if "```" in text:
            text = re.sub(r"^```(?:json|json5)?\s*|\s*```$", "", text, flags=re.IGNORECASE | re.MULTILINE).strip()
        start, end = text.find("{"), text.rfind("}")
        candidate = text[start : end + 1] if 0 <= start < end else text

        repaired = re.sub(r",\s*([\}\]])", r"\1", candidate)
        for attempt in (candidate, repaired):
            try:
                loaded = json.loads(attempt)
                if isinstance(loaded, dict):
                    parsed = loaded
                    break
            except Exception:
                pass
        if not isinstance(parsed, dict):
            try:
                loaded = ast.literal_eval(candidate)
                if isinstance(loaded, dict):
                    parsed = loaded
            except Exception:
                pass

    if isinstance(parsed, dict):
        result["hook"] = _clean_str_field(parsed.get("hook", ""))
        result["body"] = _clean_str_field(parsed.get("body", ""))
        result["cta"] = _clean_str_field(parsed.get("cta") or parsed.get("call_to_action", ""))
        result["hashtags"] = _normalize_tags(parsed.get("hashtags") or parsed.get("tags", []))
        result["full_post"] = _clean_str_field(parsed.get("full_post", ""))
    else:
        result["hook"] = _regex_extract_field(text, "hook", "body|cta|call_to_action|hashtags|full_post")
        result["body"] = _regex_extract_field(text, "body", "cta|call_to_action|hashtags|full_post")
        result["cta"] = _regex_extract_field(text, "cta|call_to_action", "hashtags|full_post")
        result["full_post"] = _regex_extract_field(text, "full_post", "")

        tags_m = re.search(r'"(?:hashtags|tags)"\s*:\s*\[(.*?)\]', text, re.DOTALL)
        if tags_m:
            result["hashtags"] = _normalize_tags(re.findall(r'["\']([^"\']+)["\']', tags_m.group(1)))
        else:
            tags_s = re.search(r'"(?:hashtags|tags)"\s*:\s*"([^"]+)"', text, re.DOTALL)
            if tags_s:
                result["hashtags"] = _normalize_tags(tags_s.group(1))

        for key, pat, nxt in (
            ("hook", "Hook|Tiêu đề", "Body|Thân bài|CTA|Hashtag|$"),
            ("body", "Body|Thân bài", "CTA|Hashtag|$"),
            ("cta", "CTA|Kêu gọi", "Hashtags?|$"),
        ):
            if not result[key]:
                m = re.search(rf"(?:^|\n)\s*(?:{pat})[:\s-]+(.*?)(?=\n\s*(?:{nxt}))", text, re.IGNORECASE | re.DOTALL)
                if m:
                    result[key] = m.group(1).strip()

    return _assemble_post(result, text, platform=platform)


def execute_chat_completion(
    base_url: str,
    api_key: str,
    models: List[str],
    messages: List[Dict[str, str]],
    timeout: float = 35.0,
) -> Tuple[str, str]:
    """Thực thi HTTP POST /chat/completions với cơ chế thử lại trên danh sách model Gemini."""
    headers = {
        "Authorization": f"Bearer {api_key}" if api_key else "",
        "Content-Type": "application/json",
        "Connection": "close",
    }
    last_err: Optional[str] = None
    last_status: Optional[int] = None
    last_exc: Optional[Exception] = None

    for model in models:
        payload = {"model": model, "messages": messages, "stream": False, "max_tokens": 1200}
        try:
            resp = requests.post(f"{base_url}/chat/completions", headers=headers, json=payload, timeout=(3.0, timeout))
            if resp.status_code == 200:
                return resp.json()["choices"][0]["message"]["content"], model
            last_status, last_err = resp.status_code, resp.text[:200]
            logger.warning("Model %s HTTP %s: %s", model, last_status, last_err)
        except Exception as exc:
            last_exc, last_err = exc, str(exc)
            logger.warning("Lỗi model %s: %s", model, last_err)

    if isinstance(last_exc, requests.exceptions.ConnectionError):
        raise RuntimeError(f"Lỗi kết nối tới AI Gateway: {last_exc}")
    if isinstance(last_exc, requests.exceptions.Timeout):
        raise RuntimeError(f"Hết thời gian chờ AI Gateway phản hồi: {last_exc}")
    if last_status is not None:
        raise RuntimeError(f"Lỗi AI Gateway (HTTP {last_status}): {last_err}")
    raise RuntimeError(f"Tất cả model Gemini đều thất bại. Lỗi cuối: {last_err or last_exc}")


def _norm_platform(platform: str) -> str:
    plat = (platform or "facebook").lower().strip()
    return plat if plat in ("facebook", "threads") else "facebook"


def _build_result(parsed: Dict[str, Any], plat: str, style: str, model_name: str) -> Dict[str, Any]:
    return {
        "hook": parsed.get("hook", "").strip(),
        "body": parsed.get("body", "").strip(),
        "cta": parsed.get("cta", "").strip(),
        "hashtags": parsed.get("hashtags", []),
        "full_post": parsed.get("full_post", "").strip(),
        "platform": plat,
        "style": style,
        "model_name": model_name,
        "engine_used": "gemini",
    }


def generate_social_post(
    title: str,
    summary: str,
    platform: str = "facebook",
    style: str = "trend",
) -> Dict[str, Any]:
    """Sinh bài đăng Facebook / Threads qua Gemini 4 Hydrogen API."""
    plat = _norm_platform(platform)
    clean_t = str(title or "").strip()[:300]
    clean_s = str(summary or "").strip()[:2000]

    base_sys = THREADS_SYSTEM_PROMPT if plat == "threads" else FACEBOOK_SYSTEM_PROMPT
    messages = [
        {"role": "system", "content": f"{base_sys}\n\nPHONG CÁCH: {PROMPTS.get(style, PROMPTS['trend'])}"},
        {
            "role": "user",
            "content": f"Biên soạn bài đăng {plat.upper()} dựa trên tin tức sau:\n\nTiêu đề: {clean_t}\nTóm tắt: {clean_s}",
        },
    ]

    api_key = os.getenv("ROUTER_API_KEY") or os.getenv("GEMINI_API_KEY") or ""
    raw_text, used_model = execute_chat_completion(detect_router_base_url(), api_key, resolve_model_candidates(), messages)
    parsed = self_healing_json_parser(raw_text, platform=plat)
    if not parsed.get("full_post", "").strip():
        raise RuntimeError("Mô hình Gemini trả về nội dung rỗng.")
    return _build_result(parsed, plat, style, used_model)


REFINE_STYLE_RULES = {
    "trend": {
        "voice": "Giữ nguyên giọng văn bắt trend sôi động, cuốn hút, gần gũi và 1-2 icon tinh tế (🔥, 👀) từ bản nháp v1.",
        "hook_cues": "'bất ngờ', 'nóng', 'tiết lộ', 'chú ý', 'tại sao'",
        "cta_cues": "'bình luận', 'nghĩ sao', 'chia sẻ', 'ý kiến'",
        "fb_len": "120-195 từ chia 3-4 đoạn mạch lạc (KHÔNG cắt cụt ý hay xóa mất giọng văn của v1)",
    },
    "deep": {
        "voice": "Giữ nguyên văn phong phân tích chuyên sâu, khách quan, lập luận đa chiều và thuật ngữ chuyên môn của v1; TUYỆT ĐỐI KHÔNG dùng từ giật tít rẻ tiền hay emoji.",
        "hook_cues": "'tại sao', 'sự thật', 'cảnh báo', 'hé lộ'",
        "cta_cues": "'quan điểm', 'chia sẻ', 'thảo luận', 'theo bạn', 'bình luận'",
        "fb_len": "140-210 từ chia 3-4 đoạn sâu sắc (giữ trọn vẹn các luận điểm phân tích từ v1)",
    },
    "brief": {
        "voice": "Giữ nguyên phong cách tin vắn cô đọng, trực diện vào dữ liệu cốt lõi, súc tích, dễ quét mắt; không lan man.",
        "hook_cues": "'điểm tin', 'chú ý', 'cảnh báo', 'sự thật'",
        "cta_cues": "'bạn thấy', 'ý kiến', 'bình luận', 'theo bạn'",
        "fb_len": "90-135 từ chia 2-3 đoạn ngắn gọn, sắc nét",
    },
}


_WORD_TOKEN_RE = re.compile(r"(?u)\b\w\w+\b")
_STOPWORD_SET = {unicodedata.normalize("NFC", w).lower() for w in VIETNAMESE_STOPWORDS}


def extract_missing_source_terms(source_text: str, post_text: str, max_terms: int = 10) -> List[str]:
    """Trích xuất các cụm 2 từ (bigram) và từ đơn cốt lõi trong tin gốc chưa xuất hiện nguyên văn ở bài đăng."""
    src_norm = unicodedata.normalize("NFC", str(source_text or "")).strip()
    if not src_norm or max_terms <= 0:
        return []

    post_norm = unicodedata.normalize("NFC", str(post_text or "")).lower()
    post_tokens = set(_WORD_TOKEN_RE.findall(post_norm))

    raw_tokens = _WORD_TOKEN_RE.findall(src_norm)
    content_tokens: List[Tuple[str, str]] = [
        (tok, tok.lower())
        for tok in raw_tokens
        if tok.lower() not in _STOPWORD_SET
    ]

    selected: List[str] = []
    seen_lower: set[str] = set()

    # Ưu tiên cụm 2 từ (bigram) chưa xuất hiện nguyên văn trong bài đăng
    for idx in range(len(content_tokens) - 1):
        orig_a, low_a = content_tokens[idx]
        orig_b, low_b = content_tokens[idx + 1]
        bigram_low = f"{low_a} {low_b}"
        if bigram_low in seen_lower or bigram_low in post_norm:
            continue
        if low_a not in post_tokens or low_b not in post_tokens:
            seen_lower.add(bigram_low)
            selected.append(f"{orig_a} {orig_b}")
            if len(selected) >= max_terms:
                return selected

    # Bổ sung từ đơn cốt lõi còn thiếu (ưu tiên số liệu, tên riêng viết hoa, từ dài)
    missing_unigrams: List[Tuple[int, int, str, str]] = []
    seen_uni: set[str] = set()
    for pos, (orig, low) in enumerate(content_tokens):
        if low in post_tokens or low in seen_uni:
            continue
        if any(low in s.lower().split() for s in selected):
            continue
        seen_uni.add(low)
        has_digit = any(ch.isdigit() for ch in orig)
        is_cap = orig[0].isupper()
        priority = (0 if has_digit else (1 if is_cap else 2), -len(orig), pos)
        missing_unigrams.append((priority[0], priority[1], orig, low))

    missing_unigrams.sort(key=lambda item: (item[0], item[1]))
    for _, _, orig, low in missing_unigrams:
        if low not in seen_lower:
            seen_lower.add(low)
            selected.append(orig)
            if len(selected) >= max_terms:
                break

    return selected


def refine_post(
    original_post: str,
    feedback_checklist: List[str],
    platform: str = "facebook",
    title: str = "",
    summary: str = "",
    style: str = "trend",
    current_cosine_score: Optional[float] = None,
    missing_keywords: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Tối ưu hóa bài đăng v1 → v2 theo danh sách phản hồi XAI, giữ đúng phong cách đã chọn."""
    plat = _norm_platform(platform)
    clean_style = style if style in REFINE_STYLE_RULES else "trend"
    style_cfg = REFINE_STYLE_RULES[clean_style]
    clean_orig = str(original_post or "").strip()[:4000]
    clean_t = str(title or "").strip()[:300]
    clean_s = str(summary or "").strip()[:2000]

    fb_lines = [f"- {str(it).strip()[:300]}" for it in (feedback_checklist or []) if str(it).strip()]
    fb_text = "\n".join(fb_lines) or "- Tối ưu Hook (<15 từ, '?'), bám sát tin gốc và bổ sung CTA câu hỏi mở."

    needs_cosine_boost = (
        (current_cosine_score is not None and float(current_cosine_score) < 85.0)
        or any(
            any(cue in str(it).lower() for cue in ("cosine", "xa rời", "bám tin"))
            for it in (feedback_checklist or [])
        )
    )

    source_combined = f"{clean_t} {clean_s}".strip()
    if missing_keywords is not None:
        missing_terms = [str(t).strip() for t in missing_keywords if str(t).strip()][:10]
    elif source_combined:
        missing_terms = extract_missing_source_terms(source_combined, clean_orig, max_terms=10)
    else:
        missing_terms = []

    if plat == "facebook":
        length_rule = (
            "85-130 từ súc tích (chia 3 đoạn gọn, đạt 100đ Cấu trúc 75-220 từ và tăng mật độ từ khóa gốc cho Cosine)"
            if needs_cosine_boost
            else style_cfg["fb_len"]
        )
    else:
        length_rule = "40-78 từ súc tích (tính cả 1-2 hashtag ngắn)"

    preserve_rule = (
        "Hãy nâng cấp bản nháp v1 thành bản tối ưu v2 đạt chuẩn Hạng S (>=85đ): giữ đúng giọng văn/phong cách của v1, ĐƯỢC PHÉP cắt gọn các câu bình luận ngoài lề và đưa trực tiếp nguyên văn các cụm từ khóa của tin gốc vào Hook và Body để kéo điểm Độ bám tin (Cosine) lên >=85đ:"
        if needs_cosine_boost
        else "Hãy nâng cấp bản nháp v1 thành bản tối ưu v2 chỉ sửa các điểm yếu trong danh sách phản hồi để đạt chuẩn Hạng S (>=85đ), đồng thời giữ nguyên thân bài, lập luận và chất văn của v1:"
    )

    system_prompt = (
        f"Bạn là Chuyên gia Tối ưu Nội Dung {plat.upper()}.\n"
        f"PHONG CÁCH BẮT BUỘC GIỮ NGUYÊN ({clean_style.upper()}): {style_cfg['voice']}\n"
        f"{preserve_rule}\n"
        f"1. HOOK (<15 từ): Giữ thật gọn 8-14 từ, kết thúc bằng '?' và dùng tự nhiên một từ khóa hợp phong cách trong ({style_cfg['hook_cues']}).\n"
        "2. ĐỘ BÁM TIN (35% điểm số): BẮT BUỘC giữ nguyên văn (verbatim) các tên riêng, thuật ngữ, cụm từ khóa và số liệu từ Tiêu đề & Tóm tắt tin gốc; tuyệt đối KHÔNG thay thế bằng từ đồng nghĩa và hạn chế thêm câu lan man không chứa từ khóa gốc.\n"
        f"3. CẤU TRÚC & ĐỘ DÀI: Tổng bài đăng (full_post) nằm trong khoảng {length_rule}.\n"
        f"4. CTA: Kết thúc bằng câu hỏi mở có dấu '?' hợp phong cách, chứa cụm kêu gọi tương tác tự nhiên ({style_cfg['cta_cues']}).\n"
        "Trả về DUY NHẤT 1 khối JSON:\n"
        '{"hook":"...?","body":"...","cta":"...?","hashtags":["#tintuc","#xuhuong"],"full_post":"..."}'
    )
    missing_block = ""
    if missing_terms:
        missing_block = (
            "\n\nCác cụm từ khóa tin gốc đang THIẾU (bắt buộc chèn nguyên văn tự nhiên vào bài):\n"
            + ", ".join(missing_terms)
        )
    cosine_hint = (
        f"\nĐiểm Độ bám tin Cosine hiện tại: {float(current_cosine_score):.1f}/100 (mục tiêu >= 85.0/100)."
        if current_cosine_score is not None
        else ""
    )
    user_prompt = (
        f"Bản nháp hiện tại (v1):\n{clean_orig}\n\n"
        f"Danh sách phản hồi cần khắc phục:\n{fb_text}{cosine_hint}{missing_block}\n\n"
        f"Tin gốc (giữ nguyên tên riêng, cụm từ khóa & số liệu):\nTiêu đề: {clean_t}\nTóm tắt: {clean_s}"
    )
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    api_key = os.getenv("ROUTER_API_KEY") or os.getenv("GEMINI_API_KEY") or ""
    raw_text, used_model = execute_chat_completion(detect_router_base_url(), api_key, resolve_model_candidates(), messages)
    parsed = self_healing_json_parser(raw_text, platform=plat)
    if not parsed.get("full_post", "").strip():
        raise RuntimeError("Mô hình Gemini trả về nội dung rỗng khi tối ưu.")
    return _build_result(parsed, plat, "optimized", used_model)

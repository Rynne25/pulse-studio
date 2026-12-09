"""M2: AI Tạo Sinh & Tối Ưu Hóa Bài Đăng Mạng Xã Hội (Facebook & Threads) tích hợp Gemini 4 Hydrogen API."""

import ast
import json
import logging
import os
import re
import socket
import unicodedata
import urllib.parse
from typing import Any, Dict, List, Optional, Tuple

import requests
from dotenv import load_dotenv

from src.eval.scorer import VIETNAMESE_STOPWORDS

load_dotenv(override=False)

logger = logging.getLogger("ai.generator")
_CACHED_ROUTER_BASE_URL: Optional[str] = None
_SESSION = requests.Session()

PROMPTS = {
    "trend": "Phong cách bắt trend sôi động (Theanh28, Beatvn): giọng văn cuốn hút, dùng icon tinh tế (🔥, 👀), gần gũi và dễ lan tỏa.",
    "deep": "Phong cách phân tích chuyên sâu (160-220 từ chia 3-4 đoạn trên Facebook; 60-85 từ chia 2 đoạn trên Threads): chuyên nghiệp, góc nhìn đa chiều, lập luận logic theo mạch Bối cảnh -> Nguyên nhân/Cơ chế -> Tác động & Hàm ý, văn phong sắc sảo, giàu chiều sâu.",
    "brief": "Phong cách tin vắn cô đọng: trực diện vào thông tin và dữ liệu cốt lõi, súc tích, dễ quét mắt.",
}
FACEBOOK_SYSTEM_PROMPT = (
    "Bạn là Biên tập viên Nội dung Mạng Xã Hội.\n"
    "Nhiệm vụ: Chuyển thể tin tức thời sự thành bản nháp bài đăng Facebook (v1) tự nhiên, mạch lạc và dễ đọc.\n"
    "YÊU CẦU CƠ BẢN:\n"
    "1. HOOK: Câu mở đầu dạng trần thuật giới thiệu trực tiếp tâm điểm sự kiện.\n"
    "2. BODY: Tóm lược diễn biến chính thành 2-3 đoạn rõ ràng, bám sát thông tin từ tin gốc.\n"
    "3. CTA: Câu kết đúc rút nhận định hoặc lời nhắn ngắn gọn khép lại bài viết.\n"
    "4. HASHTAGS: 3-4 hashtag liên quan.\n"
    'ĐẦU RA BẮT BUỘC DUY NHẤT 1 KHỐI JSON:\n'
    '{"hook":"...", "body":"Đoạn 1\\n\\nĐoạn 2\\n\\nĐoạn 3", "cta":"...", "hashtags":["#tintuc","#xuhuong"], "full_post":"..."}'
)
THREADS_SYSTEM_PROMPT = (
    "Bạn là Biên tập viên Nội dung Threads.\n"
    "Nhiệm vụ: Chuyển thể tin tức thành bản nháp bài viết ngắn (v1) tự nhiên, súc tích.\n"
    "YÊU CẦU CƠ BẢN:\n"
    "1. HOOK: Câu mở đầu ngắn gọn giới thiệu sự kiện.\n"
    "2. BODY: 1 đoạn súc tích khoảng 30-55 từ trình bày thông tin chính từ tin gốc.\n"
    "3. CTA: Câu kết ngắn gọn khép lại bài viết.\n"
    "4. HASHTAGS: 1-2 hashtag liên quan.\n"
    'ĐẦU RA BẮT BUỘC DUY NHẤT 1 KHỐI JSON:\n'
    '{"hook":"...", "body":"...", "cta":"...", "hashtags":["#threads"], "full_post":"..."}'
)
REFINE_STYLE_RULES = {
    "trend": {
        "label": "Bắt trend & viral",
        "voice": "Giữ nguyên 100% phong cách bắt trend sôi động (Theanh28, Beatvn): giọng trẻ trung, cuốn hút, gần gũi, dùng 1-2 icon tinh tế (🔥, 👀), câu nhịp nhanh bắt mắt.",
        "forbidden": "TUYỆT ĐỐI KHÔNG biến thành văn báo cáo hành chính khô khan hay giáo điều làm mất độ cuốn hút.",
        "hook_cues": "'nóng', 'bất ngờ', 'tin sốc', 'tại sao', 'sự thật'",
        "cta_cues": "'nghĩ sao', 'bình luận', 'ý kiến', 'tranh luận'",
        "fb_len": "110-165 từ chia 3 đoạn ngắn dễ đọc lướt trên mobile",
    },
    "deep": {
        "label": "Phân tích chuyên sâu",
        "voice": "Giữ nguyên 100% phong cách phân tích chuyên sâu: giọng chuyên gia sắc sảo, lập luận logic đa chiều (Bối cảnh & dữ kiện -> Nguyên nhân/Cơ chế -> Tác động đa chiều & hàm ý -> Góc nhìn mở), văn phong báo chí chuẩn mực.",
        "forbidden": "TUYỆT ĐỐI KHÔNG cắt ngắn bài phân tích thành tin vắn dưới 155 từ (trên Facebook) hoặc lược bỏ lập luận đa chiều; KHÔNG giật tít rẻ tiền, KHÔNG dùng văn nói suồng sã kiểu page giải trí, KHÔNG chèn emoji màu mè làm mất chất chuyên gia.",
        "hook_cues": "'tại sao', 'sự thật', 'cảnh báo', 'bất ngờ'",
        "cta_cues": "'quan điểm', 'theo bạn', 'bình luận', 'thảo luận'",
        "fb_len": "160-220 từ chia 3-4 đoạn phân tích mạch lạc có chiều sâu (Bối cảnh & dữ kiện -> Nguyên nhân/Cơ chế -> Tác động đa chiều -> Nhận định); TUYỆT ĐỐI KHÔNG rút gọn dưới 155 từ",
    },
    "brief": {
        "label": "Tin vắn cô đọng",
        "voice": "Giữ nguyên 100% phong cách tin vắn cô đọng: trực diện vào sự kiện và số liệu cốt lõi, câu ngắn gãy gọn, dễ quét mắt trong 5 giây.",
        "forbidden": "TUYỆT ĐỐI KHÔNG kể lể dài dòng, KHÔNG thêm cảm thán hoa mỹ hay bình luận lan man làm loãng tin vắn.",
        "hook_cues": "'điểm tin', 'chú ý', 'cảnh báo', 'sự thật'",
        "cta_cues": "'bạn thấy', 'ý kiến', 'bình luận', 'theo bạn'",
        "fb_len": "90-135 từ chia 2-3 đoạn ngắn gọn, sắc nét",
    },
}

_WORD_TOKEN_RE = re.compile(r"(?u)\b\w\w+\b")
_STOPWORD_SET = frozenset(unicodedata.normalize("NFC", w).lower() for w in VIETNAMESE_STOPWORDS)
_RE_FENCE = re.compile(r"^```(?:json|json5)?\s*|\s*```$", re.IGNORECASE | re.MULTILINE)
_RE_TRAIL_COMMA = re.compile(r",\s*([}\]])")
_RE_UNICODE_ESC = re.compile(r"\\u([0-9a-fA-F]{4})")


def is_port_reachable(host: str, port: int, timeout: float = 0.3) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _probe_url(url: str, timeout: float = 0.25) -> bool:
    p = urllib.parse.urlparse(url)
    return bool(p.hostname) and is_port_reachable(p.hostname, p.port or (443 if p.scheme == "https" else 80), timeout=timeout)


def detect_router_base_url(force_refresh: bool = False) -> str:
    """Trả về AI Gateway URL (không TCP probe lặp khi đã cache; dò lại khi chưa cache hoặc force_refresh)."""
    global _CACHED_ROUTER_BASE_URL
    env_url = os.getenv("ROUTER_BASE_URL", "").strip().rstrip("/")
    if env_url:
        return env_url
    if _CACHED_ROUTER_BASE_URL and not force_refresh:
        return _CACHED_ROUTER_BASE_URL
    for raw in ("http://127.0.0.1:20128/v1", "http://localhost:20128/v1", "https://ai-api.rynne.indevs.in/v1"):
        if _probe_url(raw, timeout=0.8):
            _CACHED_ROUTER_BASE_URL = raw
            return raw
    _CACHED_ROUTER_BASE_URL = "https://ai-api.rynne.indevs.in/v1"
    return _CACHED_ROUTER_BASE_URL


def resolve_model_candidates() -> List[str]:
    """Danh sách model Gemini 4 Hydrogen ưu tiên kèm dự phòng tự động."""
    env_m = os.getenv("ROUTER_MODEL", "ag/gemini-4-hydrogen-medium").strip()
    raw = ([env_m if "/" in env_m else f"ag/{env_m}"] if env_m else []) + [
        "ag/gemini-4-hydrogen-medium", "ag/gemini-4-hydrogen-high", "ag/gemini-4-hydrogen-low",
        "ag/gemini-4-hydrogen-extra", "ag/gemini-4-hydrogen", "ag/gemini-3.5-flash-lite", "ag/gemini-3.8-flash-high",
    ]
    return list(dict.fromkeys(m for m in raw if m))


def _clean_str_field(val: object) -> str:
    if not val:
        return ""
    text = str(val).strip()
    if "\\u" in text:
        try:
            text = _RE_UNICODE_ESC.sub(lambda m: chr(int(m.group(1), 16)), text)
        except Exception:
            pass
    return text.replace('\\"', '"').replace("\\'", "'").strip()


def _normalize_tags(raw_tags: Any) -> List[str]:
    items = [str(t) for t in raw_tags] if isinstance(raw_tags, list) else (re.split(r"[, ]+", raw_tags) if isinstance(raw_tags, str) else [])
    return [f"#{t.lstrip('#').strip()}" for t in items if t.strip()]


def _norm_platform(platform: str) -> str:
    plat = (platform or "facebook").lower().strip()
    return plat if plat in ("facebook", "threads") else "facebook"


def _assemble_post(result: Dict[str, Any], raw_text: str, platform: str) -> Dict[str, Any]:
    parts = [result[k].strip() for k in ("hook", "body", "cta") if result.get(k, "").strip()]
    tags_str = " ".join(result.get("hashtags", []))
    if not result.get("full_post"):
        if parts:
            result["full_post"] = "\n\n".join(parts + ([tags_str] if tags_str else []))
        elif raw_text.strip():
            result["full_post"] = result["body"] = raw_text.strip()
    result["platform"] = _norm_platform(platform)
    return result


def _regex_extract_field(text: str, key_pattern: str, next_keys: str) -> str:
    m = re.search(rf'"(?:{key_pattern})"\s*:\s*"((?:[^"\\]|\\.)*)"', text, re.DOTALL)
    if not m and next_keys:
        m = re.search(rf'"(?:{key_pattern})"\s*:\s*"(.*?)"\s*,\s*"(?:{next_keys})', text, re.DOTALL)
    return _clean_str_field(m.group(1)) if m else ""


def self_healing_json_parser(raw_text: str, platform: str = "facebook") -> Dict[str, Any]:
    """Bộ phân tích JSON tự phục hồi cho phản hồi từ Gemini (code fence, trailing comma, literal, regex)."""
    result: Dict[str, Any] = {"hook": "", "body": "", "cta": "", "hashtags": [], "full_post": "", "platform": platform}
    parsed = raw_text if isinstance(raw_text, dict) else None
    text = "" if parsed is not None else str(raw_text or "").strip()
    if parsed is None and not text:
        return result

    if parsed is None:
        if "```" in text:
            text = _RE_FENCE.sub("", text).strip()
        s, e = text.find("{"), text.rfind("}")
        cand = text[s : e + 1] if 0 <= s < e else text
        for attempt in (cand, _RE_TRAIL_COMMA.sub(r"\1", cand)):
            for loader in (json.loads, ast.literal_eval):
                try:
                    loaded = loader(attempt)
                    if isinstance(loaded, dict):
                        parsed = loaded
                        break
                except Exception:
                    pass
            if isinstance(parsed, dict):
                break

    if isinstance(parsed, dict):
        result["hook"] = _clean_str_field(parsed.get("hook", ""))
        result["body"] = _clean_str_field(parsed.get("body", ""))
        result["cta"] = _clean_str_field(parsed.get("cta") or parsed.get("call_to_action", ""))
        result["hashtags"] = _normalize_tags(parsed.get("hashtags") or parsed.get("tags", []))
        result["full_post"] = _clean_str_field(parsed.get("full_post", ""))
        return _assemble_post(result, text, platform)

    result["hook"] = _regex_extract_field(text, "hook", "body|cta|hashtags|full_post")
    result["body"] = _regex_extract_field(text, "body", "cta|hashtags|full_post")
    result["cta"] = _regex_extract_field(text, "cta|call_to_action", "hashtags|tags|full_post")
    result["full_post"] = _regex_extract_field(text, "full_post", "")
    tag_m = re.search(r'"(?:hashtags|tags)"\s*:\s*\[([^\]]*)\]', text, re.DOTALL)
    if tag_m:
        result["hashtags"] = _normalize_tags([t[0] or t[1] for t in re.findall(r'"([^"]+)"|\'([^\']+)\'', tag_m.group(1))])
    return _assemble_post(result, text, platform)


def execute_chat_completion(
    base_url: str,
    api_key: str,
    models: List[str],
    messages: List[Dict[str, str]],
    timeout: float = 35.0,
) -> Tuple[str, str]:
    """Thực thi HTTP POST /chat/completions qua Keep-Alive Session với fallback model Gemini."""
    global _CACHED_ROUTER_BASE_URL
    headers = {"Authorization": f"Bearer {api_key}" if api_key else "", "Content-Type": "application/json"}
    last_err: Optional[str] = None
    last_status: Optional[int] = None
    last_exc: Optional[Exception] = None

    for model in models:
        try:
            resp = _SESSION.post(
                f"{base_url}/chat/completions", headers=headers,
                json={"model": model, "messages": messages, "stream": False, "max_tokens": 1800},
                timeout=(3.0, timeout),
            )
            if resp.status_code == 200:
                return resp.json()["choices"][0]["message"]["content"], model
            last_status, last_err = resp.status_code, resp.text[:200]
            logger.warning("Model %s HTTP %s: %s", model, last_status, last_err)
        except Exception as exc:
            if isinstance(exc, requests.exceptions.ConnectionError):
                _CACHED_ROUTER_BASE_URL = None
            last_exc, last_err = exc, str(exc)
            logger.warning("Lỗi model %s: %s", model, last_err)

    if isinstance(last_exc, requests.exceptions.ConnectionError):
        raise RuntimeError(f"Lỗi kết nối tới AI Gateway: {last_exc}")
    if isinstance(last_exc, requests.exceptions.Timeout):
        raise RuntimeError(f"Hết thời gian chờ AI Gateway phản hồi: {last_exc}")
    if last_status is not None:
        raise RuntimeError(f"Lỗi AI Gateway (HTTP {last_status}): {last_err}")
    raise RuntimeError(f"Tất cả model Gemini đều thất bại. Lỗi cuối: {last_err or last_exc}")


def _build_result(parsed: Dict[str, Any], plat: str, style: str, model_name: str) -> Dict[str, Any]:
    return {
        "hook": parsed.get("hook", "").strip(), "body": parsed.get("body", "").strip(),
        "cta": parsed.get("cta", "").strip(), "hashtags": parsed.get("hashtags", []),
        "full_post": parsed.get("full_post", "").strip(), "platform": plat,
        "style": style, "model_name": model_name, "engine_used": "gemini",
    }


def generate_social_post(title: str, summary: str, platform: str = "facebook", style: str = "trend") -> Dict[str, Any]:
    """Sinh bài đăng Facebook / Threads qua Gemini 4 Hydrogen API."""
    plat = _norm_platform(platform)
    sys_prompt = THREADS_SYSTEM_PROMPT if plat == "threads" else FACEBOOK_SYSTEM_PROMPT
    user_msg = (
        f"Phong cách yêu cầu: {PROMPTS.get(style, PROMPTS['trend'])}\n"
        f"Tiêu đề tin gốc: {str(title or '').strip()[:300]}\nTóm tắt tin gốc: {str(summary or '').strip()[:2000]}\n"
        "Hãy viết bài đăng hoàn chỉnh bám sát tin gốc và trả về duy nhất JSON theo đúng schema."
    )
    api_key = os.getenv("ROUTER_API_KEY") or os.getenv("GEMINI_API_KEY") or ""
    raw_text, used_model = execute_chat_completion(
        detect_router_base_url(), api_key, resolve_model_candidates(),
        [{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_msg}],
    )
    parsed = self_healing_json_parser(raw_text, platform=plat)
    if not parsed.get("full_post", "").strip():
        raise RuntimeError("Mô hình Gemini trả về nội dung rỗng.")
    return _build_result(parsed, plat, style, used_model)


def extract_missing_source_terms(source_text: str, post_text: str, max_terms: int = 10) -> List[str]:
    """Trích xuất các cụm 2 từ (bigram) và từ đơn cốt lõi trong tin gốc chưa xuất hiện nguyên văn ở bài đăng."""
    src_norm = unicodedata.normalize("NFC", str(source_text or "")).strip()
    if not src_norm or max_terms <= 0:
        return []
    post_norm = unicodedata.normalize("NFC", str(post_text or "")).lower()
    post_tokens = set(_WORD_TOKEN_RE.findall(post_norm))
    toks = [(t, t.lower()) for t in _WORD_TOKEN_RE.findall(src_norm) if t.lower() not in _STOPWORD_SET]

    selected: List[str] = []
    seen_low: set[str] = set()
    for (oa, la), (ob, lb) in zip(toks, toks[1:]):
        bi = f"{la} {lb}"
        if bi not in seen_low and bi not in post_norm and (la not in post_tokens or lb not in post_tokens):
            seen_low.add(bi)
            selected.append(f"{oa} {ob}")
            if len(selected) >= max_terms:
                return selected

    uni = sorted(
        {
            (0 if any(c.isdigit() for c in o) else (1 if o[0].isupper() else 2), -len(o), o, l)
            for o, l in toks
            if l not in post_tokens and not any(l in s.lower().split() for s in selected)
        },
        key=lambda x: (x[0], x[1], x[3]),
    )
    for _, _, o, l in uni:
        if l not in seen_low:
            seen_low.add(l)
            selected.append(o)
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
    """Tối ưu hóa bài đăng v1 -> v2 theo danh sách phản hồi XAI, giữ đúng phong cách đã chọn."""
    plat = _norm_platform(platform)
    clean_style = style if style in REFINE_STYLE_RULES else "trend"
    scfg = REFINE_STYLE_RULES[clean_style]
    clean_orig, clean_t, clean_s = str(original_post or "").strip()[:4000], str(title or "").strip()[:300], str(summary or "").strip()[:2000]
    fb_text = "\n".join(f"- {str(it).strip()[:300]}" for it in (feedback_checklist or []) if str(it).strip()) or (
        "- Tối ưu Hook (<15 từ, '?'), bám sát tin gốc và bổ sung CTA câu hỏi mở."
    )
    needs_cos = (current_cosine_score is not None and float(current_cosine_score) < 85.0) or any(
        any(c in str(it).lower() for c in ("cosine", "xa rời", "bám tin")) for it in (feedback_checklist or [])
    )
    src_all = f"{clean_t} {clean_s}".strip()
    missing = (
        [str(t).strip() for t in missing_keywords if str(t).strip()][:10]
        if missing_keywords is not None
        else (extract_missing_source_terms(src_all, clean_orig, max_terms=10) if src_all else [])
    )
    cos_hint = (
        f"\n- CẢNH BÁO COSINE: Điểm bám tin hiện đạt {float(current_cosine_score):.1f}/100 (< 85đ). KHÔNG dùng từ đồng nghĩa thay thế các cụm từ cốt lõi trong tin gốc."
        if (needs_cos and current_cosine_score is not None) else ""
    )
    miss_blk = (
        f"\n- CỤM TỪ CỐT LÕI BẮT BUỘC GIỮ NGUYÊN VĂN TỪ TIN GỐC (chèn tự nhiên ít nhất 60-80% cụm này): {', '.join(missing)}"
        if (needs_cos and missing) else ""
    )
    if plat == "threads":
        len_rule = (
            "60-85 từ chia 2 đoạn phân tích sắc sảo cho Threads; giữ đủ lập luận cốt lõi, không cắt cụt ý"
            if clean_style == "deep"
            else "40-75 từ, 1-2 đoạn ngắn cực sắc bén cho Threads"
        )
    elif clean_style == "deep":
        len_rule = (
            "160-220 từ chia 3-4 đoạn phân tích chuyên sâu có chiều sâu (Bối cảnh & dữ kiện -> Nguyên nhân/Cơ chế -> Tác động đa chiều & hàm ý -> Câu hỏi mở); TUYỆT ĐỐI KHÔNG rút gọn dưới 155 từ — để nâng Cosine >= 0.55 hãy lặp và phân tích xoay quanh chính cụm từ khóa, tên riêng, số liệu từ tin gốc trong từng đoạn thay vì cắt ngắn bài"
            if needs_cos
            else scfg["fb_len"]
        )
    else:
        len_rule = (
            "85-130 từ chia 3 đoạn ngắn (cô đọng để nâng mật độ TF-IDF Cosine >= 0.55)"
            if needs_cos
            else scfg["fb_len"]
        )
    cos_rule = (
        "2. BÁM TIN GỐC (Cosine TF-IDF >= 0.45): Lồng ghép nguyên văn cụm từ khóa, tên riêng, số liệu từ tin gốc làm trục phân tích xuyên suốt 3-4 đoạn; đào sâu đúng dữ kiện tin gốc thay vì cắt ngắn bài hoặc viết lan man ngoài chủ đề.\n"
        if clean_style == "deep"
        else "2. BÁM TIN GỐC (Cosine TF-IDF >= 0.45): Lặp lại nguyên văn cụm từ khóa, tên riêng, số liệu từ tin gốc; hạn chế câu mở rộng chung chung.\n"
    )
    sys_prompt = (
        f"Bạn là Biên tập viên Trưởng tối ưu nội dung {plat.upper()} theo vòng lặp phản hồi XAI.\n"
        f"PHONG CÁCH BẮT BUỘC ({clean_style.upper()} - {scfg['label']}): {scfg['voice']}\n"
        f"RÀNG BUỘC BẢO TOÀN CHẤT GIỌNG: {scfg['forbidden']} Chỉ nâng cấp các trụ cột XAI đang thiếu ngay bên trong đúng phong cách {scfg['label']}, giữ nguyên tông giọng, cách xưng hô và mật độ biểu cảm của bản nháp v1 — KHÔNG đồng hóa về giọng viral đại trà.\n"
        "NHIỆM VỤ: Nâng cấp bản nháp v1 lên v2 đạt Hạng S (>=85/100) trên 4 trụ cột:\n"
        f"1. HOOK (<=15 từ, đúng chất {scfg['label']}): chứa câu hỏi '?' và 1 từ khóa thu hút ({scfg['hook_cues']}).\n"
        f"{cos_rule}"
        f"3. CẤU TRÚC & ĐỘ DÀI: {len_rule}.\n"
        f"4. CTA (đúng chất {scfg['label']}): kết thúc bằng câu hỏi mở '?' chứa từ khóa kêu gọi ({scfg['cta_cues']}).\n"
        'ĐẦU RA DUY NHẤT 1 KHỐI JSON: {"hook":"...","body":"...","cta":"...","hashtags":["#tag"],"full_post":"..."}'
    )
    user_prompt = (
        f"Phong cách người dùng đã chọn (BẮT BUỘC giữ đúng chất giọng khi tối ưu): {scfg['label']} ({clean_style.upper()}) — {PROMPTS[clean_style]}\n\n"
        f"Bản nháp hiện tại (v1):\n{clean_orig}\n\n"
        f"Danh sách phản hồi cần khắc phục:\n{fb_text}{cos_hint}{miss_blk}\n\n"
        f"Tin gốc (giữ nguyên tên riêng, cụm từ khóa & số liệu):\nTiêu đề: {clean_t}\nTóm tắt: {clean_s}"
    )
    api_key = os.getenv("ROUTER_API_KEY") or os.getenv("GEMINI_API_KEY") or ""
    raw_text, used_model = execute_chat_completion(
        detect_router_base_url(), api_key, resolve_model_candidates(),
        [{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_prompt}],
    )
    parsed = self_healing_json_parser(raw_text, platform=plat)
    if not parsed.get("full_post", "").strip():
        raise RuntimeError("Mô hình Gemini trả về nội dung rỗng khi tối ưu.")
    res = _build_result(parsed, plat, "optimized", used_model)
    res["writing_style"] = clean_style
    return res

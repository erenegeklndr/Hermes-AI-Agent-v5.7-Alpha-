import hashlib
import hmac
import json
import os
import time

PLAN_ORDER = ["free", "lite", "pro", "ultra", "coder"]

PLAN_CONFIG = {
    "free": {
        "id": "free",
        "name": "Hermes Free",
        "badge": "Ücretsiz Plan",
        "token_limit": 15000,
        "allowed_engines": ["ollama"],
        "nexus_version": "v7.0",
        "pro_access": "none",
        "features": [
            "Sadece Hermes Nexus 7.0 erişimi",
            "Düşük Token Sınırları (15.000 Token)",
            "Sadece Hermes Local Modelleri erişimi",
        ],
    },
    "lite": {
        "id": "lite",
        "name": "Hermes Lite",
        "badge": "Lite Plan",
        "token_limit": 150000,
        "allowed_engines": ["ollama", "gemini"],
        "nexus_version": "v7.0",
        "pro_access": "none",
        "features": [
            "Hermes Nexus 7.0'a Yüksek Tokenla erişim (150.000 Token)",
            "Google API Key Erişimi",
            "Hermes Local Modelleri erişimi",
        ],
    },
    "pro": {
        "id": "pro",
        "name": "Hermes Pro",
        "badge": "Pro Plan",
        "token_limit": 500000,
        "allowed_engines": ["ollama", "gemini"],
        "nexus_version": "v7.0",
        "pro_access": "limited",
        "features": [
            "Hermes Pro v7.0'a sınırlı erişim",
            "Hermes Nexus 7.0'a Öncelikli ve En Yüksek Tokenla Erişim (500.000 Token)",
            "Google API Key + Local Modeller",
        ],
    },
    "ultra": {
        "id": "ultra",
        "name": "Hermes Ultra",
        "badge": "Ultra Plan",
        "token_limit": 2000000,
        "allowed_engines": ["ollama", "gemini"],
        "nexus_version": "v7.0",
        "pro_access": "priority",
        "features": [
            "Hermes Nexus 7.0'a Yüksek Tokenlı Erişim (2.000.000 Token)",
            "Hermes Pro v7.0 Öncelikli ve En Yüksek Erişim",
            "Google API Key + Tüm Local Llama Modelleri",
        ],
    },
    "coder": {
        "id": "coder",
        "name": "Hermes Coder",
        "badge": "Coder Plan",
        "token_limit": 2000000,
        "allowed_engines": ["ollama", "gemini"],
        "nexus_version": "v7.0",
        "pro_access": "priority",
        "coder_access": "v5.7",
        "features": [
            "Hermes Ultra'daki tüm özellikler (2.000.000 Token)",
            "Hermes Nexus 7.0 & Pro v7.0 Öncelikli Erişim",
            "Hermes Coder v5.7'ye Erişim",
        ],
    },
}

_PBKDF2_ITERS = 310000
_GIFT_SALT = b"HERMES_V7_PBKDF2_GIFT_SALT_2026"
_ADMIN_SALT = b"HERMES_V7_PBKDF2_ADMIN_SALT_2026"
_HMAC_KEY = hashlib.sha256(
    (os.getenv("COMPUTERNAME", "HERMES") + "::" + os.getenv("USERNAME", "LOCAL") + "::HERMES_SUB_INTEGRITY_V7").encode("utf-8")
).digest()

GIFT_CODE_HASHES = {
    "843f4cb33eb0076a9c429b49d68de05fae4984ab1e69e1cd63a1f2eb68159a6d": {"plan": "lite", "bonus_tokens": 0, "label": "Hermes Lite"},
    "7c591c41eeea9e84616c5d006a53571739675a538cd21c8fe1f3d60b7a1b7fd4": {"plan": "lite", "bonus_tokens": 0, "label": "Hermes Lite"},
    "3923c2c334de9ae84265cece2a0d60546097101d6e0c5914f8d254d561f602f3": {"plan": "pro", "bonus_tokens": 0, "label": "Hermes Pro"},
    "7e86b855026893ecf7b34b6dbf155b4c37dd66aef5840e17a12d98bea77b66a7": {"plan": "pro", "bonus_tokens": 0, "label": "Hermes Pro"},
    "cb961ee575a8c78dd4e8344949f7308edb3c2337ec97e172da691261a606dbb8": {"plan": "ultra", "bonus_tokens": 0, "label": "Hermes Ultra"},
    "c8d689a87f72302d3c39c7e627521db33f337cb09e90874100789412f9407e57": {"plan": "ultra", "bonus_tokens": 0, "label": "Hermes Ultra"},
}

ADMIN_CODE_HASHES = (
    "26735589a2f40f6fde3ba2c5a6ab79fad0737a29f8e24ebc2dedd674465eb9c5",
    "239cf5d1643b6a708659396ea4eafea23a573152611cb753abb89fce3c074643",
    "da2a663036ea1e44ab0bd9da47943692753e366eb2484ad91ae11e95fd6828b9",
    "368b2ae716f0a184360118f655b2713b2bf4f1529bfab51c2ef4b7fad5675096",
    "bfc6e6f7a43be0f0418a7bcefe55ed3a2c49e97bce4f01ccc186e32677e58c3b",
)

# Simple in-memory rate limiter: bucket -> list of failed timestamps
_RATE_BUCKETS = {}
_RATE_MAX_ATTEMPTS = 5
_RATE_WINDOW_SEC = 60


def check_rate_limit(bucket):
    now = time.time()
    recent = [t for t in _RATE_BUCKETS.get(bucket, []) if now - t < _RATE_WINDOW_SEC]
    _RATE_BUCKETS[bucket] = recent
    if len(recent) >= _RATE_MAX_ATTEMPTS:
        wait = int(_RATE_WINDOW_SEC - (now - recent[0])) + 1
        return False, f"Çok fazla başarısız deneme. Lütfen {wait} saniye sonra tekrar deneyin."
    return True, None


def record_failed_attempt(bucket):
    now = time.time()
    recent = [t for t in _RATE_BUCKETS.get(bucket, []) if now - t < _RATE_WINDOW_SEC]
    recent.append(now)
    _RATE_BUCKETS[bucket] = recent


def clear_rate_limit(bucket):
    _RATE_BUCKETS.pop(bucket, None)


def _pbkdf2_hash(salt, value):
    return hashlib.pbkdf2_hmac("sha256", value.encode("utf-8"), salt, _PBKDF2_ITERS).hex()


def _compute_sub_sig(sub):
    payload = json.dumps(
        {
            "plan": sub.get("plan", "free"),
            "tokens_used": int(sub.get("tokens_used", 0)),
            "bonus_tokens": int(sub.get("bonus_tokens", 0)),
            "redeemed_codes": list(sub.get("redeemed_codes", [])),
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hmac.new(_HMAC_KEY, payload, hashlib.sha256).hexdigest()


def _sub_path(data_dir):
    os.makedirs(data_dir, exist_ok=True)
    return os.path.join(data_dir, "subscription.json")


def load_subscription(data_dir):
    path = _sub_path(data_dir)
    defaults = {
        "plan": "free",
        "tokens_used": 0,
        "bonus_tokens": 0,
        "redeemed_codes": [],
    }
    try:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            sig = data.get("_sig", "")
            candidate = {
                "plan": data.get("plan", "free"),
                "tokens_used": max(0, int(data.get("tokens_used", 0))),
                "bonus_tokens": max(0, int(data.get("bonus_tokens", 0))),
                "redeemed_codes": list(data.get("redeemed_codes", [])),
            }
            if sig and hmac.compare_digest(sig, _compute_sub_sig(candidate)):
                defaults.update(candidate)
            else:
                # Integrity check failed (tampered or unsigned file) -> reset safely to free
                save_subscription(data_dir, defaults)
    except Exception:
        pass
    if defaults["plan"] not in PLAN_CONFIG:
        defaults["plan"] = "free"
    return defaults


def save_subscription(data_dir, sub):
    path = _sub_path(data_dir)
    clean = {
        "plan": sub.get("plan", "free"),
        "tokens_used": max(0, int(sub.get("tokens_used", 0))),
        "bonus_tokens": max(0, int(sub.get("bonus_tokens", 0))),
        "redeemed_codes": list(sub.get("redeemed_codes", [])),
    }
    clean["_sig"] = _compute_sub_sig(clean)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(clean, f, ensure_ascii=False, indent=2)


def get_subscription_summary(data_dir, god_mode=False):
    sub = load_subscription(data_dir)
    if god_mode:
        god_plan = dict(PLAN_CONFIG["coder"])
        god_plan["name"] = "Hermes GOD MODE"
        god_plan["badge"] = "GOD MODE"
        return {
            "plan": "coder",
            "plan_info": god_plan,
            "tokens_used": 0,
            "bonus_tokens": 0,
            "token_limit": 999999999,
            "tokens_remaining": 999999999,
            "redeemed_count": len(sub.get("redeemed_codes", [])),
            "all_plans": [PLAN_CONFIG[k] for k in PLAN_ORDER],
            "god_mode": True,
            "unlimited": True,
            "has_coder_access": True,
        }
    plan_info = PLAN_CONFIG[sub["plan"]]
    total_limit = plan_info["token_limit"] + int(sub.get("bonus_tokens", 0))
    used = int(sub.get("tokens_used", 0))
    remaining = max(0, total_limit - used)
    return {
        "plan": sub["plan"],
        "plan_info": plan_info,
        "tokens_used": used,
        "bonus_tokens": int(sub.get("bonus_tokens", 0)),
        "token_limit": total_limit,
        "tokens_remaining": remaining,
        "redeemed_count": len(sub.get("redeemed_codes", [])),
        "all_plans": [PLAN_CONFIG[k] for k in PLAN_ORDER],
        "god_mode": False,
        "unlimited": False,
        "has_coder_access": sub["plan"] == "coder",
    }


def check_chat_permission(data_dir, ai_engine):
    summary = get_subscription_summary(data_dir)
    plan_info = summary["plan_info"]
    if summary["tokens_remaining"] <= 0:
        return False, "Token limitiniz doldu! Ayarlar > Aboneliğim bölümünden hediye kodu ile planınızı yükseltebilirsiniz."

    engine = ai_engine or "ollama"
    if engine not in plan_info["allowed_engines"]:
        if engine == "gemini":
            return False, "Google Gemini API erişimi için en az Hermes Lite planı gereklidir. (Ayarlar > Aboneliğim)"
        return False, f"Seçili motor ({engine}) mevcut planınızda ({plan_info['name']}) kullanılamıyor."
    return True, None


def consume_tokens(data_dir, input_text="", output_text="", exact_tokens=None):
    sub = load_subscription(data_dir)
    if exact_tokens is not None and int(exact_tokens) > 0:
        delta = int(exact_tokens)
    else:
        total_chars = len(str(input_text or "")) + len(str(output_text or ""))
        delta = max(10, total_chars // 4)
    sub["tokens_used"] = int(sub.get("tokens_used", 0)) + delta
    save_subscription(data_dir, sub)
    return get_subscription_summary(data_dir)


def redeem_gift_code(data_dir, raw_code):
    ok_rate, rate_msg = check_rate_limit("gift_redeem")
    if not ok_rate:
        return False, rate_msg, get_subscription_summary(data_dir)

    code = (raw_code or "").strip().upper()
    if not code:
        return False, "Lütfen bir hediye kodu girin.", get_subscription_summary(data_dir)

    code_hash = _pbkdf2_hash(_GIFT_SALT, code)
    sub = load_subscription(data_dir)
    if any(hmac.compare_digest(code_hash, used) for used in sub.get("redeemed_codes", [])):
        return False, "Bu hediye kodu zaten kullanılmış.", get_subscription_summary(data_dir)

    matched_entry = None
    for stored_hash, entry in GIFT_CODE_HASHES.items():
        if hmac.compare_digest(code_hash, stored_hash):
            matched_entry = entry
            break

    if not matched_entry:
        record_failed_attempt("gift_redeem")
        return False, "Geçersiz veya tanımlanmamış hediye kodu.", get_subscription_summary(data_dir)

    clear_rate_limit("gift_redeem")
    new_plan = matched_entry.get("plan")
    if new_plan in PLAN_CONFIG:
        cur_idx = PLAN_ORDER.index(sub["plan"])
        new_idx = PLAN_ORDER.index(new_plan)
        if new_idx > cur_idx:
            sub["plan"] = new_plan

    bonus = int(matched_entry.get("bonus_tokens", 0))
    if bonus > 0:
        sub["bonus_tokens"] = int(sub.get("bonus_tokens", 0)) + bonus

    sub.setdefault("redeemed_codes", []).append(code_hash)
    save_subscription(data_dir, sub)
    label = matched_entry.get("label") or PLAN_CONFIG.get(new_plan, {}).get("name", "Hediye")
    return True, f"Hediye kodu etkinleştirildi: {label}!", get_subscription_summary(data_dir)


def verify_admin_code(raw_code):
    ok_rate, rate_msg = check_rate_limit("admin_auth")
    if not ok_rate:
        return False, rate_msg

    code = (raw_code or "").strip()
    if not code:
        return False, "Admin kodu boş olamaz."

    env_pass = os.getenv("HERMES_ADMIN_PASS", "").strip()
    if env_pass and hmac.compare_digest(code, env_pass):
        clear_rate_limit("admin_auth")
        return True, None

    h = _pbkdf2_hash(_ADMIN_SALT, code)
    matched = any(hmac.compare_digest(h, stored) for stored in ADMIN_CODE_HASHES)
    if matched:
        clear_rate_limit("admin_auth")
        return True, None

    record_failed_attempt("admin_auth")
    return False, "Geçersiz admin kodu!"


def register_billing_routes(app, data_dir):
    from flask import jsonify, request, session

    @app.route("/api/subscription", methods=["GET"])
    def api_get_subscription():
        return jsonify(get_subscription_summary(data_dir, god_mode=bool(session.get("god_mode", False))))

    @app.route("/api/subscription/redeem", methods=["POST"])
    def api_redeem_gift_code():
        data = request.json or {}
        ok, msg, summary = redeem_gift_code(data_dir, data.get("code", ""))
        return jsonify({"status": "success" if ok else "error", "message": msg, "subscription": summary}), (200 if ok else 400)

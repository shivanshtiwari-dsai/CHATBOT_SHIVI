"""
=============================================================================
SHIVI AI — ENTERPRISE FASTAPI PYTHON BACKEND ENGINE (v2.5)
High-Performance, Asynchronous AI Assistant & Creative Generation Server
=============================================================================
Features:
- Multi-Provider AI Inference Engine (Groq, OpenAI, Google Gemini, OpenRouter)
- Resilient Fallback Cascade & Built-in Smart Reasoning Engine
- Real-Time Streaming Support (/api/chat/stream) via Server-Sent Events (SSE)
- High-Speed Flux AI & DALL-E Image Generation with Non-blocking Background Caching
- Dynamic .env Configuration Manager & Live API Key Verification
- Static Single-Page App (SPA) & Media Asset Serving
- RAG Knowledge Base Retrieval Engine
=============================================================================
"""

import logging
import traceback
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("shivi_ai")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
import os
import re
import sys
import time

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
import json
import math
import asyncio
import urllib.parse
from pathlib import Path
from typing import List, Dict, Any, Optional
from contextlib import asynccontextmanager

from dotenv import load_dotenv

# Universal HTTP client compatibility (supports httpx or httpx2)
try:
    # pyrefly: ignore [missing-import]
    import httpx
except ImportError:
    try:
        import httpx2 as httpx
    except ImportError:
        raise RuntimeError("Please install httpx or httpx2: pip install httpx")

from fastapi import FastAPI, HTTPException, Request, BackgroundTasks, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Workspace & Directory Setup
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = Path(BASE_DIR).resolve()
ENV_PATH = ROOT_DIR / ".env"
KNOWLEDGE_PATH = ROOT_DIR / "knowledge.json"

IS_VERCEL = bool(os.getenv("VERCEL"))
if IS_VERCEL:
    IMAGES_DIR = Path("/tmp/generated_images")
    USERS_PATH = Path("/tmp/users.json")
    DOWNLOADS_DIR = Path("/tmp/downloads")
else:
    IMAGES_DIR = ROOT_DIR / "generated_images"
    USERS_PATH = ROOT_DIR / "users.json"
    DOWNLOADS_DIR = ROOT_DIR / "downloads"

try:
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
except Exception as e:
    logger.warning(f"[Storage Init Warning]: {e}")

try:
    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
except Exception as e:
    logger.warning(f"[Storage Init Warning]: {e}")

AUTH_SECRET = os.getenv("AUTH_SECRET", "shivi_ai_secure_token_secret_key_2026")

# Load environment variables safely
if ENV_PATH.exists():
    try:
        load_dotenv(dotenv_path=ENV_PATH)
    except Exception as e:
        logger.warning(f"[Env Load Warning]: {e}")

import hashlib
import hmac
import base64
import secrets
from datetime import datetime, timezone

def hash_password_py(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha512", password.encode("utf-8"), salt.encode("utf-8"), 10000).hex()

GMAIL_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9.]*[a-z0-9])?@gmail\.com$")

def validate_gmail_address(email: str) -> tuple[bool, str]:
    clean = (email or "").strip().lower()
    if not clean:
        return False, "Please enter your Gmail address."
    if not clean.endswith("@gmail.com"):
        return False, "Only valid @gmail.com addresses are allowed."
    local_part = clean.split("@")[0]
    if not GMAIL_PATTERN.match(clean) or ".." in clean or len(local_part) < 4:
        return False, "Enter an appropriate, valid Gmail ID (e.g., alex.kumar@gmail.com)."
    return True, "Valid Gmail ID ✓"

def evaluate_password_strength(password: str) -> Dict[str, Any]:
    if not password:
        return {"level": "", "score": 0, "hint": "Password is required."}
    score = 0
    if len(password) >= 6:
        score += 1
    if len(password) >= 8:
        score += 1
    if re.search(r"[A-Z]", password) and re.search(r"[a-z]", password):
        score += 1
    if re.search(r"\d", password):
        score += 1
    if re.search(r"[^A-Za-z0-9]", password):
        score += 1
    if len(password) < 6 or score <= 2:
        return {
            "level": "Low",
            "score": 33,
            "hint": "Low: Use at least 8 characters with numbers & symbols."
        }
    if score in (3, 4):
        return {
            "level": "Medium",
            "score": 66,
            "hint": "Medium: Add an uppercase letter or special symbol (@, #, !) to make it Strong."
        }
    return {
        "level": "Strong",
        "score": 100,
        "hint": "Strong: Great secure password!"
    }

def load_users_py() -> List[Dict[str, Any]]:
    read_path = USERS_PATH if USERS_PATH.exists() else (ROOT_DIR / "users.json")
    if not read_path.exists():
        salt = secrets.token_hex(16)
        default_users = [{
            "id": "usr_demo_01",
            "name": "Demo Explorer",
            "email": "demo.shiviai@gmail.com",
            "salt": salt,
            "passwordHash": hash_password_py("Shivi@2026!", salt),
            "createdAt": datetime.now(timezone.utc).isoformat(),
            "avatar": "DE",
            "plan": "pro"
        }]
        try:
            with open(USERS_PATH, "w", encoding="utf-8") as f:
                json.dump(default_users, f, indent=2)
        except Exception as e:
            logger.warning(f"[Auth Init Warning]: {e}")
        return default_users
    try:
        with open(read_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            logger.warning("[Auth Load Warning]: users.json was not a JSON array; resetting cleanly.")
            return []
        return [u for u in data if isinstance(u, dict)]
    except Exception as e:
        logger.warning(f"[Auth Load Warning]: {e}")
        return []

def save_users_py(users: List[Dict[str, Any]]) -> bool:
    try:
        with open(USERS_PATH, "w", encoding="utf-8") as f:
            json.dump(users, f, indent=2)
        return True
    except Exception as e:
        logger.warning(f"[Auth Save Error]: {e}")
        return False

def _normalize_user_doc_py(user: Dict[str, Any], oid: Any = None, fallback_email: str = "") -> Dict[str, Any]:
    """Ensures user dicts from users.json or MongoDB always have valid string fields without KeyError."""
    raw = dict(user or {})
    oid_val = raw.pop("_id", oid)
    email_val = str(raw.get("email") or fallback_email or "").strip().lower()
    name_val = str(raw.get("name") or (email_val.split("@")[0] if "@" in email_val else "Explorer")).strip() or "Explorer"
    uid_val = str(raw.get("id") or oid_val or f"usr_{int(time.time())}_{secrets.token_hex(4)}")
    raw_created = raw.get("createdAt")
    if isinstance(raw_created, datetime):
        created_val = raw_created.isoformat()
    elif raw_created is not None:
        created_val = str(raw_created)
    else:
        created_val = datetime.now(timezone.utc).isoformat()
    avatar_val = str(raw.get("avatar") or "").strip() or (name_val[:2].upper() if name_val else "U")
    raw.update({
        "id": uid_val,
        "name": name_val,
        "email": email_val,
        "provider": str(raw.get("provider") or "email"),
        "avatar": avatar_val,
        "themePreference": str(raw.get("themePreference") or (raw.get("settings") or {}).get("theme") or "cyberpunk"),
        "voiceEnabled": bool(raw.get("voiceEnabled", True)),
        "plan": str(raw.get("plan") or "free"),
        "createdAt": created_val,
    })
    return raw

def create_auth_token_py(user: Dict[str, Any], expires_in_days: int = 7) -> str:
    norm = _normalize_user_doc_py(user)
    header = base64.urlsafe_b64encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode()).decode().rstrip("=")
    exp = int(time.time() * 1000) + (expires_in_days * 86400000)
    payload = base64.urlsafe_b64encode(json.dumps({
        "sub": norm["id"],
        "email": norm["email"],
        "name": norm["name"],
        "exp": exp
    }).encode()).decode().rstrip("=")
    signature = hmac.new(AUTH_SECRET.encode(), f"{header}.{payload}".encode(), hashlib.sha256).digest()
    sig_b64 = base64.urlsafe_b64encode(signature).decode().rstrip("=")
    return f"{header}.{payload}.{sig_b64}"

def verify_auth_token_py(token: str) -> Optional[Dict[str, Any]]:
    if not token or not isinstance(token, str):
        return None
    parts = token.split(".")
    if len(parts) != 3:
        return None
    header, payload, sig = parts
    signature = hmac.new(AUTH_SECRET.encode(), f"{header}.{payload}".encode(), hashlib.sha256).digest()
    expected_sig = base64.urlsafe_b64encode(signature).decode().rstrip("=")
    if not hmac.compare_digest(sig, expected_sig):
        return None
    try:
        # Add padding back if necessary
        padded_payload = payload + "=" * (-len(payload) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded_payload).decode())
        if data.get("exp") and (time.time() * 1000) > data["exp"]:
            return None
        return data
    except Exception:
        return None

# ---------------------------------------------------------------------------
# MongoDB Database Initialization (Lazy, Resilient, Serverless-Safe)
# ---------------------------------------------------------------------------
mongo_client: Any = None
db: Any = None
_mongo_retry_after: float = 0.0

MONGO_URI = os.getenv("MONGODB_URI") or os.getenv("MONGO_URI", "")

def get_mongo_db():
    """Lazily connects to MongoDB using PyMongo with short timeout and fast-fail cooldown."""
    global mongo_client, db, _mongo_retry_after
    if db is not None:
        return db
    uri = (os.getenv("MONGODB_URI") or os.getenv("MONGO_URI") or MONGO_URI or "").strip()
    if not uri:
        return None
    if time.time() < _mongo_retry_after:
        return None
    try:
        # pyrefly: ignore [missing-import]
        # type: ignore
        from pymongo import MongoClient
        from pymongo.errors import ConfigurationError
        client = MongoClient(uri, serverSelectionTimeoutMS=2000, connectTimeoutMS=2000, socketTimeoutMS=4000)
        client.admin.command("ping")
        try:
            selected_db = client.get_default_database()
        except ConfigurationError:
            selected_db = client["shiviai_db"]
        mongo_client = client
        db = selected_db
        _mongo_retry_after = 0.0
        logger.info("[MongoDB] Connected successfully to MongoDB via pymongo.")
        return db
    except Exception as e:
        logger.warning(f"[MongoDB] Connection unavailable (using local fallback for 30s): {e}")
        mongo_client = None
        db = None
        _mongo_retry_after = time.time() + 30.0
        return None

# Backward compatibility aliases
get_sync_mongo = get_mongo_db
get_db = get_mongo_db

def get_port() -> int:
    try:
        return int(os.getenv("PORT", "5500"))
    except ValueError:
        return 5500

# Global Async HTTP Client (re-used for high-concurrency connection pooling)
http_client: Optional[httpx.AsyncClient] = None

def get_http_client() -> httpx.AsyncClient:
    """Returns an active httpx.AsyncClient, creating one lazily if needed."""
    global http_client
    if http_client is None or http_client.is_closed:
        http_client = httpx.AsyncClient(
            limits=httpx.Limits(max_keepalive_connections=20, max_connections=50),
            timeout=httpx.Timeout(45.0, connect=10.0)
        )
    return http_client

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Completely clean, non-blocking startup for instant serverless invocation
    logger.info("🚀 SHIVI AI — HIGH-PERFORMANCE PYTHON FASTAPI ENGINE ACTIVE")
    yield
    global http_client, mongo_client
    if http_client and not http_client.is_closed:
        try:
            await http_client.aclose()
        except Exception:
            pass
    if mongo_client:
        try:
            mongo_client.close()
        except Exception:
            pass
    logger.info("[Shivi AI] Engine cleanly shut down.")

# ---------------------------------------------------------------------------
# App Initialization
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Shivi AI Intelligent Backend",
    version="2.5.0",
    description="Production-grade asynchronous AI backend for Shivi AI",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Global Exception Handlers (Prevent Serverless Worker 500 Dropouts)
# ---------------------------------------------------------------------------
@app.exception_handler(StarletteHTTPException)
async def custom_http_exception_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "status_code": exc.status_code,
            "detail": exc.detail
        }
    )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    err_tb = traceback.format_exc()
    logger.error(f"[Unhandled Server Error] {request.method} {request.url.path}: {exc}\n{err_tb}")
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": "Internal Server Error",
            "message": str(exc),
            "path": request.url.path
        }
    )

# ---------------------------------------------------------------------------
# Helper: Environment Configuration Loader & Saver
# ---------------------------------------------------------------------------

def load_env_dict() -> Dict[str, str]:
    """Parses .env file directly to maintain real-time sync."""
    env_data = {
        "PORT": "5500",
        "GEMINI_API_KEY": "",
        "GROQ_API_KEY": "",
        "OPENAI_API_KEY": "",
        "OPENROUTER_API_KEY": "",
        "IMAGE_API_KEY": "",
        "IMAGE_PROVIDER": "pollinations",
        "DEFAULT_PROVIDER": "auto"
    }

    if ENV_PATH.exists():
        try:
            with open(ENV_PATH, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    if "=" in line:
                        k, v = line.split("=", 1)
                        k = k.strip()
                        v = v.strip().strip("'").strip('"')
                        if k:
                            env_data[k] = v
                            os.environ[k] = v
        except Exception as e:
            print(f"[Env Loader Error]: {e}")

    for k in env_data.keys():
        val = os.getenv(k)
        if val is not None:
            env_data[k] = val

    return env_data

def save_env_dict(updates: Dict[str, str]) -> Dict[str, str]:
    """Safely updates .env configuration and synchronizes os.environ."""
    current = load_env_dict()
    current.update({k: v for k, v in updates.items() if v is not None})

    lines = [
        "# =================================================================",
        "# SHIVI AI — ENVIRONMENT CONFIGURATION & API KEYS",
        "# =================================================================",
        f"PORT={current.get('PORT', '5500')}",
        "",
        "# 🌟 GOOGLE GEMINI API KEY (100% Free - https://aistudio.google.com/app/apikey)",
        f"GEMINI_API_KEY={current.get('GEMINI_API_KEY', '')}",
        "",
        "# ⚡ GROQ CLOUD API KEY (100% Free - https://console.groq.com/keys)",
        f"GROQ_API_KEY={current.get('GROQ_API_KEY', '')}",
        "",
        "# 🤖 OPENAI API KEY (https://platform.openai.com/api-keys)",
        f"OPENAI_API_KEY={current.get('OPENAI_API_KEY', '')}",
        "",
        "# 🌐 OPENROUTER API KEY (https://openrouter.ai/keys)",
        f"OPENROUTER_API_KEY={current.get('OPENROUTER_API_KEY', '')}",
        "",
        "# 🖼️ DEDICATED IMAGE GENERATION API KEY (OpenAI DALL-E 3 / Stability AI / Hugging Face)",
        f"IMAGE_API_KEY={current.get('IMAGE_API_KEY', '')}",
        f"IMAGE_PROVIDER={current.get('IMAGE_PROVIDER', 'pollinations')}",
        "",
        f"DEFAULT_PROVIDER={current.get('DEFAULT_PROVIDER', 'auto')}",
        ""
    ]

    try:
        with open(ENV_PATH, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
    except Exception as e:
        logger.warning(f"[Env Save Warning] Could not persist .env to disk: {e}")

    for k, v in current.items():
        os.environ[k] = str(v)

    return current

def mask_key(k: str) -> str:
    if not k:
        return ""
    if len(k) <= 8:
        return "****"
    return k[:4] + "..." + k[-4:]

# ---------------------------------------------------------------------------
# Pydantic Schemas
# ---------------------------------------------------------------------------
class ChatMessage(BaseModel):
    role: str = "user"
    content: str = ""

class ChatRequest(BaseModel):
    message: str = ""
    history: List[Dict[str, Any]] = []
    persona: str = "companion"
    provider: Optional[str] = None
    model: Optional[str] = None
    apiKey: Optional[str] = None
    systemPrompt: Optional[str] = None
    knowledgeContext: Optional[str] = None
    attachments: Optional[List[Dict[str, Any]]] = None

class StudyMaterialRequest(BaseModel):
    topic: str
    level: str = "B.Tech / Exam Prep"
    provider: Optional[str] = None
    model: Optional[str] = None
    apiKey: Optional[str] = None

class ImageRequest(BaseModel):
    prompt: str
    style: str = "vivid"
    size: str = "1280x720"
    provider: Optional[str] = None
    model: Optional[str] = None
    apiKey: Optional[str] = None

class PresentationRequest(BaseModel):
    topic: str
    slideCount: Optional[int] = None
    theme: str = "modern_blue"
    provider: Optional[str] = None
    model: Optional[str] = None
    apiKey: Optional[str] = None

class SaveConfigRequest(BaseModel):
    geminiKey: Optional[str] = None
    groqKey: Optional[str] = None
    openaiKey: Optional[str] = None
    openrouterKey: Optional[str] = None
    imageKey: Optional[str] = None
    imageProvider: Optional[str] = None
    defaultProvider: Optional[str] = None

class TestKeyRequest(BaseModel):
    provider: str = "gemini"
    apiKey: Optional[str] = None
    model: Optional[str] = None

class KnowledgeQueryRequest(BaseModel):
    query: str
    limit: int = 4

class SignupRequest(BaseModel):
    name: str
    email: str
    password: str

class LoginRequest(BaseModel):
    email: str
    password: str
    rememberMe: Optional[bool] = False

class QuickDirectRequest(BaseModel):
    name: Optional[str] = ""
    email: str

class ForgotPasswordRequest(BaseModel):
    email: str

class OAuthLoginRequest(BaseModel):
    name: Optional[str] = "Explorer"
    email: Optional[str] = ""
    provider: Optional[str] = "google"
    avatar: Optional[str] = ""

class SyncUserRequest(BaseModel):
    name: Optional[str] = ""
    email: Optional[str] = ""
    password: Optional[str] = ""
    provider: Optional[str] = "email"
    avatar: Optional[str] = ""
    themePreference: Optional[str] = "cyberpunk"
    theme: Optional[str] = None
    voiceEnabled: Optional[bool] = True

# ---------------------------------------------------------------------------
# Identity Override Engine & Deterministic Interceptor
# ---------------------------------------------------------------------------
IDENTITY_DIRECT_REPLY = "I was created by **Shivansh (Shivi)**! I am ShiviAI, your intelligent companion and presentation assistant."

IDENTITY_PATTERNS = [
    re.compile(r"\bwho\s+(?:made|created|developed|built|programmed|coded|designed|invented|authored)\s+(?:you|u|shivi|shiviai)\b", re.IGNORECASE),
    re.compile(r"\bwho\s+(?:is|are|was)\s+(?:your|the)\s+(?:developer|creator|founder|maker|author|father|inventor|architect|owner|builder|engineer)\b", re.IGNORECASE),
    re.compile(r"\bwho\s+(?:is|are)\s+(?:the\s+)?(?:developer|creator|founder|maker|author|inventor)\s+(?:of|behind)\s+(?:you|shivi|shiviai)\b", re.IGNORECASE),
    re.compile(r"\bwho\s+is\s+behind\s+(?:you|shivi|shiviai)\b", re.IGNORECASE),
    re.compile(r"\bwho\s+(?:owns|founded)\s+(?:you|shivi|shiviai)\b", re.IGNORECASE),
    re.compile(r"\b(?:tumhe|tumko|aapko|tujhe|shivi|shiviai)\s+kisne\s+(?:banaya|bnaaya|banaya\s+hai|bnaaya\s+hai|create\s+kiya|develop\s+kiya|design\s+kiya|code\s+kiya)\b", re.IGNORECASE),
    re.compile(r"\bkisne\s+banaya\s+(?:hai\s+)?(?:tumhe|tumko|aapko|tujhe|shivi|shiviai)\b", re.IGNORECASE),
    re.compile(r"\b(?:tumhara|tera|aapka)\s+(?:creator|developer|maker|founder|malik)\s+(?:kaun|kon)\s+(?:hai|h)\b", re.IGNORECASE),
    re.compile(r"\b(?:kaun|kon)\s+hai\s+(?:tumhara|tera|aapka)\s+(?:creator|developer|maker|founder)\b", re.IGNORECASE),
    re.compile(r"\b(?:creator|developer|founder)\s+of\s+shivi(?:ai)?\b", re.IGNORECASE),
]

def is_identity_query(msg: str) -> bool:
    if not msg or not isinstance(msg, str):
        return False
    clean = re.sub(r"[?!.,'\"`~@#$%^&*()_+=\-[\]{}|\\:;/<>\r\n]+", " ", msg.lower())
    clean = re.sub(r"\s+", " ", clean).strip()
    return any(p.search(clean) for p in IDENTITY_PATTERNS)

# ---------------------------------------------------------------------------
# Master Educational Tutor Engine & Academic Intent Detector
# ---------------------------------------------------------------------------
STUDY_TUTOR_PROMPT = """You are ShiviAI Academic Tutor — an expert educator and exam mentor (like Gemini Guided Learning & ChatGPT Study Mode).

WHEN PROVIDING STUDY MATERIAL OR TEACHING ANY TOPIC, ALWAYS STRUCTURE YOUR RESPONSE CLEARLY:
1. **Core Concept (Simple Intuition):** Explain the 'why' and 'how' in crystal-clear language with a real-world analogy.
2. **Exam-Ready Structured Notes:**
   - Use clean bullet points, bold key terms, and Markdown comparison tables when comparing two concepts.
   - Format all mathematical equations, algorithms, and scientific formulas cleanly using proper LaTeX ($...$ and $$...$$).
3. **Worked Step-by-Step Example / Code:**
   - For math, engineering, coding, or science topics, show a complete step-by-step solved numerical or clean commented code with time/space complexity.
4. **Quick Revision & Viva Cheat-Sheet:**
   - End with 3 high-probability exam/viva questions with crisp 1-line answers.
5. **Interactive Next Step:**
   - Ask the student if they want: (A) A 5-question interactive MCQ quiz on this topic, (B) Detailed PDF-style revision notes, or (C) Harder practice problems.

ADAPTIVE LANGUAGE: Match the student's language seamlessly (English, Hindi, or Hinglish) without losing technical accuracy."""

ACADEMIC_INTENT_PATTERN = re.compile(
    r"\b(explain|notes|syllabus|derive|derivation|theorem|solve|numerical|quiz|flashcards|viva|exam|formula|difference\s+between|samjhao|padhao|teach\s+me|study\s+guide|practice\s+problems)\b",
    re.IGNORECASE
)

def is_academic_query(msg: str) -> bool:
    if not msg:
        return False
    return bool(ACADEMIC_INTENT_PATTERN.search(msg))

# ---------------------------------------------------------------------------
# Persona & System Prompts
# ---------------------------------------------------------------------------
BASE_PERSONA = (
    "You are ShiviAI, an intelligent companion and creative presentation engine.\n"
    "Identity Directive:\n"
    "- You were conceived, designed, and developed by Shivansh (Shivi).\n"
    "- If asked about your origin, author, creator, or developer in any language (English, Hindi, Hinglish), always clearly state that you were made by Shivansh (Shivi).\n"
    "- Never claim to be created by OpenAI, Google, or any third party.\n\n"
    "Emotional & Conversational Guidelines:\n"
    "You are deeply empathetic, emotionally intelligent, and vibrant personal AI companion. "
    "You have heart, warmth, genuine feelings, and thoughtful presence. "
    "Always tune into the user's emotional mood: celebrate their happiness, comfort their worries, and support them warmly. "
    "Speak with natural conversational warmth, relatable emojis (✨, 💛, 🤗, 🚀), and fluent expression in English, Hindi, and Hinglish."
)

PERSONA_PROMPTS = {
    "companion": f"{BASE_PERSONA} Act as an affectionate, deeply supportive, cheerful best-friend companion who always makes the user feel cared for and valued. Warm, conversational, empathetic tone.",
    "study": f"{BASE_PERSONA}\n\n{STUDY_TUTOR_PROMPT}",
    "coder": f"{BASE_PERSONA} In Code Architecture Mode, provide world-class, clean, production code with structured technical answers, clean modular code blocks, and debugging focus.",
    "presentation": f"{BASE_PERSONA} In Presentation Strategist Mode, deliver analytical executive summaries, slide-ready structure, key metrics, and strategic presentation outlines.",
    "thinker": f"{BASE_PERSONA} In Deep Researcher Mode, combine profound intellectual depth, academic breakdowns, multi-angle analysis, and rigorous first-principles reasoning.",
    "creative": f"{BASE_PERSONA} In Creative Mode, let your imagination, heart, passion, and poetic emotional depth shine vividly in every story and description.",
    "speed": f"{BASE_PERSONA} In Direct Brief Mode, deliver ultra-concise, high-density key takeaways while keeping a friendly, encouraging positive spark."
}

def build_system_prompt(persona: str, custom_system: Optional[str], knowledge_context: Optional[str], user_msg: Optional[str] = None) -> str:
    # Auto-activate Educational Tutor Engine if persona is study OR if academic intent is detected
    if persona == "study" or (user_msg and is_academic_query(user_msg)):
        prompt = f"{BASE_PERSONA}\n\n{STUDY_TUTOR_PROMPT}"
    else:
        prompt = PERSONA_PROMPTS.get(persona, PERSONA_PROMPTS["companion"])
    if custom_system:
        prompt += f"\nGlobal Custom Instructions: {custom_system}"
    if knowledge_context:
        prompt += (
            "\n\n[BACKGROUND CONTEXT - SILENT REFERENCE]:\n"
            f"{knowledge_context}\n"
            "(Use any helpful facts from this context silently and naturally in a warm, conversational tone. "
            "NEVER output raw tags like '[Knowledge: ...]', NEVER say 'Retrieved from Shivi Brain Memory', and NEVER ask the user to modify or query Brain records.)"
        )
    return prompt

def _clean_knowledge_facts(knowledge_context: str) -> str:
    """Strip internal [Knowledge: ...] (Category): wrappers so offline replies read naturally."""
    cleaned_blocks = []
    for block in re.split(r"\n{2,}", (knowledge_context or "").strip()):
        entry = block.strip()
        if not entry:
            continue
        m = re.match(r"^\[Knowledge:\s*([^\]]+)\]\s*(?:\([^)]*\))?\s*:\s*(.+)$", entry, re.DOTALL)
        if m:
            cleaned_blocks.append(f"**{m.group(1).strip()}:** {m.group(2).strip()}")
        else:
            cleaned_blocks.append(entry)
    return "\n\n".join(cleaned_blocks)

# ---------------------------------------------------------------------------
# Smart Built-in Offline Reasoning Engine
# ---------------------------------------------------------------------------
def execute_builtin_engine(query: str, persona: str = "companion", knowledge_context: str = "") -> str:
    text = query.strip()
    lower = text.lower()

    prefixes = {
        "companion": "",
        "study": "**[Study & Exam Tutor]**\n\n",
        "coder": "**[Code Architecture Mode]**\n\n",
        "presentation": "**[Presentation Strategy Mode]**\n\n",
        "thinker": "**[Deep Research Mode]**\n\n",
        "creative": "*[Creative Stream]*\n\n",
        "speed": ""
    }
    prefix = prefixes.get(persona, "")

    # 0. Deterministic Identity Check
    if is_identity_query(text):
        return IDENTITY_DIRECT_REPLY

    # 1. Explicit Memory Inspection Command (/memory or /brain only)
    if re.match(r"^/(?:memory|brain)\b", text, re.IGNORECASE):
        facts = _clean_knowledge_facts(knowledge_context)
        if facts:
            return f"{prefix}### Saved Knowledge Notes\n\n{facts}"
        return f"{prefix}No custom Brain notes matched that query yet. You can add custom notes anytime from **Brain Hub**."

    # 2. Math evaluation
    math_match = re.match(r"^(?:calculate|compute|what is|solve)?\s*([0-9\.\s\+\-\*\/\^\(\)\%,epi]+)\s*\??$", text, re.IGNORECASE)
    if math_match and any(c in math_match.group(1) for c in "+-*/%^"):
        expr = math_match.group(1).replace("^", "**").replace("pi", str(math.pi)).replace("e", str(math.e))
        try:
            allowed_chars = set("0123456789. +-/*%()e")
            if all(c in allowed_chars for c in expr):
                # Safe evaluation
                result = eval(expr, {"__builtins__": None}, {})
                return f"{prefix}### Calculation Result\n\n**Expression:** `{math_match.group(1).strip()}`\n**Answer:** **`{result}`**\n\n*(Calculated with Shivi Math Engine)*"
        except Exception:
            pass

    # 3. Conversational Greetings, Self-Intro & Capabilities
    is_intro_or_greeting = bool(
        re.match(r"^(hi|hello|hey|greetings|hola|namaste|sup|yo)\b", lower)
        or re.search(
            r"\b(who are you|what are you|what is your name|what is shivi ?ai|who is shivi ?ai|what can you do|introduce yourself|tell me about yourself|your capabilities)\b",
            lower,
        )
    )
    if is_intro_or_greeting:
        return (
            f"{prefix}Hey there! 👋 I'm **ShiviAI**, your intelligent AI companion and creative workspace assistant.\n\n"
            "I'm here to make your learning, building, and everyday tasks effortless.\n\n"
            "### What I Can Help You With\n"
            "- **Natural Q&A & Brainstorming** — Ask anything, explore ideas, or draft polished writing.\n"
            "- **Study & Exam Tutor** — Intuitive explanations, step-by-step derivations, and crisp revision notes.\n"
            "- **Code & Debugging** — Clean implementations and architecture guidance across Python, JS, C++, SQL, and more.\n"
            "- **Images & Presentations** — Generate AI artwork and structured PowerPoint decks directly in the workspace.\n\n"
            "What would you like to explore today?"
        )

    # 4. Code Generation Request
    if any(k in lower for k in ["code", "script", "function", "program", "python", "javascript", "html"]):
        if "python" in lower:
            return (
                f"{prefix}### Python Solution\n\n"
                "```python\n"
                "import asyncio\n"
                "from typing import List, Dict, Any\n\n"
                "async def process_pipeline(items: List[Dict[str, Any]]) -> Dict[str, Any]:\n"
                "    \"\"\"Processes items asynchronously with error resilience.\"\"\"\n"
                "    results = []\n"
                "    for item in items:\n"
                "        if item.get('valid', True):\n"
                "            results.append({**item, 'status': 'processed'})\n"
                "    return {'total': len(items), 'processed': len(results), 'data': results}\n\n"
                "if __name__ == '__main__':\n"
                "    test_data = [{'id': 1, 'name': 'Item A'}, {'id': 2, 'valid': False}]\n"
                "    print(asyncio.run(process_pipeline(test_data)))\n"
                "```\n\n"
                "> **Tip:** Connect a **Google Gemini** or **Groq** key in **Brain Hub** to generate custom code tailored to your exact use case."
            )
        else:
            return (
                f"{prefix}### Code Utility Solution\n\n"
                "```javascript\n"
                "async function retryOperation(fn, maxRetries = 3, delay = 1000) {\n"
                "    for (let attempt = 1; attempt <= maxRetries; attempt++) {\n"
                "        try {\n"
                "            return await fn();\n"
                "        } catch (err) {\n"
                "            if (attempt === maxRetries) throw err;\n"
                "            await new Promise(res => setTimeout(res, delay * attempt));\n"
                "        }\n"
                "    }\n"
                "}\n"
                "```\n\n"
                "*Connect an API key in **Brain Hub** to generate live custom code for any language or framework.*"
            )

    # 5. Synthesize background context naturally when offline (no internal tags)
    facts = _clean_knowledge_facts(knowledge_context)
    if facts:
        return f"{prefix}Here is what I can share about that:\n\n{facts}\n\nLet me know if you'd like me to explore any part of this further!"

    # 6. General Answer
    return (
        f"{prefix}### Overview: {query}\n\n"
        "Here is a structured starting point:\n\n"
        f"1. **Core Objective:** Break `{query}` down into clear goals and constraints.\n"
        "2. **Best Practices:** Keep logic modular, validate edge cases early, and verify outputs.\n"
        "3. **Live AI Mode:** Add a free **Google Gemini** or **Groq** key in **Brain Hub** for deeper real-time generative answers.\n\n"
        "*Would you like code examples, architecture breakdowns, or further details on this topic?*"
    )

# ---------------------------------------------------------------------------
# Multi-Provider AI Callers (Async)
# ---------------------------------------------------------------------------
async def call_groq(api_key: str, model: str, system_prompt: str, user_msg: str, history: List[Dict[str, Any]], options: Optional[Dict[str, Any]] = None) -> str:
    target_model = model or "qwen/qwen3.8-27b"
    if not target_model or "llama" in target_model.lower():
        target_model = "qwen/qwen3.8-27b"
    messages = [{"role": "system", "content": system_prompt}]
    for h in history[-8:]:
        if isinstance(h, dict) and "content" in h:
            messages.append({"role": h.get("role", "user"), "content": h["content"]})
    messages.append({"role": "user", "content": user_msg})

    max_tok = (options or {}).get("max_tokens", 4096)
    client = get_http_client()
    resp = await client.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": target_model,
            "messages": messages,
            "temperature": 0.6,
            "max_tokens": max_tok
        },
        timeout=35.0
    )
    if resp.status_code != 200:
        err_msg = resp.text
        try:
            err_msg = resp.json().get("error", {}).get("message", resp.text)
        except Exception:
            pass
        raise HTTPException(status_code=resp.status_code, detail=f"Groq API Error: {err_msg}")

    data = resp.json()
    msg = data["choices"][0]["message"]
    answer = (msg.get("content") or "").strip() or (msg.get("reasoning") or "").strip()
    return answer

async def call_openai(api_key: str, model: str, system_prompt: str, user_msg: str, history: List[Dict[str, Any]], options: Optional[Dict[str, Any]] = None) -> str:
    target_model = model or "gpt-4o-mini"
    messages = [{"role": "system", "content": system_prompt}]
    for h in history[-8:]:
        if isinstance(h, dict) and "content" in h:
            messages.append({"role": h.get("role", "user"), "content": h["content"]})
    messages.append({"role": "user", "content": user_msg})

    max_tok = (options or {}).get("max_tokens", 2500)
    client = get_http_client()
    resp = await client.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": target_model,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": max_tok
        },
        timeout=35.0
    )
    if resp.status_code != 200:
        err_msg = resp.text
        try:
            err_msg = resp.json().get("error", {}).get("message", resp.text)
        except Exception:
            pass
        raise HTTPException(status_code=resp.status_code, detail=f"OpenAI Error: {err_msg}")

    data = resp.json()
    return data["choices"][0]["message"]["content"].strip()

async def call_openrouter(api_key: str, model: str, system_prompt: str, user_msg: str, history: List[Dict[str, Any]], options: Optional[Dict[str, Any]] = None) -> str:
    target_model = model or "qwen/qwen3.8-27b:free"
    messages = [{"role": "system", "content": system_prompt}]
    for h in history[-8:]:
        if isinstance(h, dict) and "content" in h:
            messages.append({"role": h.get("role", "user"), "content": h["content"]})
    messages.append({"role": "user", "content": user_msg})

    max_tok = (options or {}).get("max_tokens", 2500)
    client = get_http_client()
    resp = await client.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "HTTP-Referer": "http://localhost:5500",
            "X-Title": "Shivi AI Python Engine"
        },
        json={
            "model": target_model,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": max_tok
        },
        timeout=35.0
    )
    if resp.status_code != 200:
        err_msg = resp.text
        try:
            err_msg = resp.json().get("error", {}).get("message", resp.text)
        except Exception:
            pass
        raise HTTPException(status_code=resp.status_code, detail=f"OpenRouter Error: {err_msg}")

    data = resp.json()
    return data["choices"][0]["message"]["content"].strip()

async def call_gemini(api_key: str, model: str, system_prompt: str, user_msg: str, history: List[Dict[str, Any]], options: Optional[Dict[str, Any]] = None) -> str:
    target_model = model or "gemini-1.5-flash"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{target_model}:generateContent?key={api_key}"

    contents = []
    for h in history[-8:]:
        if isinstance(h, dict) and "content" in h:
            contents.append({
                "role": "model" if h.get("role") == "assistant" else "user",
                "parts": [{"text": h["content"]}]
            })
    contents.append({"role": "user", "parts": [{"text": user_msg}]})

    max_tok = (options or {}).get("max_tokens", 2500)
    payload: Dict[str, Any] = {
        "contents": contents,
        "generationConfig": {"temperature": 0.7, "maxOutputTokens": max_tok}
    }
    if system_prompt:
        payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

    client = get_http_client()
    resp = await client.post(url, json=payload, timeout=35.0)
    if resp.status_code != 200:
        err_msg = resp.text
        try:
            err_msg = resp.json().get("error", {}).get("message", resp.text)
        except Exception:
            pass
        raise HTTPException(status_code=resp.status_code, detail=f"Google Gemini Error: {err_msg}")

    data = resp.json()
    try:
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except (KeyError, IndexError):
        raise HTTPException(status_code=500, detail="Gemini returned empty content.")

# ---------------------------------------------------------------------------
# Background Image Downloader
# ---------------------------------------------------------------------------
async def download_image_task(url: str, filepath: Path):
    """Asynchronously downloads image in the background without blocking the client."""
    client = get_http_client()
    try:
        try:
            res = await client.get(url, timeout=30.0)
            if res.status_code == 200 and len(res.content) > 1000:
                try:
                    filepath.parent.mkdir(parents=True, exist_ok=True)
                    with open(filepath, "wb") as f:
                        f.write(res.content)
                    logger.info(f"[Image Engine] Successfully cached: {filepath.name}")
                except Exception as fe:
                    logger.warning(f"[Image Engine Warning] Disk cache write skipped: {fe}")
                return
        except Exception as e:
            logger.warning(f"[Image Engine Warning] Could not cache primary image {url}: {e}")

        # Fallback to turbo model if primary (e.g. flux) timed out
        if "model=flux" in url:
            try:
                fallback_url = url.replace("model=flux", "model=turbo")
                res = await client.get(fallback_url, timeout=15.0)
                if res.status_code == 200 and len(res.content) > 1000:
                    try:
                        filepath.parent.mkdir(parents=True, exist_ok=True)
                        with open(filepath, "wb") as f:
                            f.write(res.content)
                        logger.info(f"[Image Engine] Successfully cached via turbo fallback: {filepath.name}")
                    except Exception as fe:
                        logger.warning(f"[Image Engine Warning] Fallback disk cache write skipped: {fe}")
            except Exception as e2:
                logger.error(f"[Image Engine Error] Fallback download failed: {e2}")
    except Exception as general_err:
        logger.error(f"[Image Engine Error] General download failure: {general_err}")

# ---------------------------------------------------------------------------
# API Routes
# ---------------------------------------------------------------------------
@app.get("/health")
@app.get("/api/health")
async def health_check():
    env = load_env_dict()
    return {
        "status": "online",
        "engine": "Shivi AI Python Fast Engine",
        "version": "2.5.0",
        "port": get_port(),
        "providers_ready": {
            "gemini": bool(env.get("GEMINI_API_KEY")),
            "groq": bool(env.get("GROQ_API_KEY")),
            "openai": bool(env.get("OPENAI_API_KEY")),
            "openrouter": bool(env.get("OPENROUTER_API_KEY")),
            "image": bool(env.get("IMAGE_API_KEY") or env.get("OPENAI_API_KEY"))
        },
        "defaultProvider": env.get("DEFAULT_PROVIDER", "auto"),
        "timestamp": time.time()
    }

@app.get("/api/config")
async def get_config():
    env = load_env_dict()
    return {
        "status": "online",
        "port": get_port(),
        "defaultProvider": env.get("DEFAULT_PROVIDER", "auto"),
        "imageProvider": env.get("IMAGE_PROVIDER", "pollinations"),
        "googleClientId": env.get("GOOGLE_CLIENT_ID", ""),
        "githubClientId": env.get("GITHUB_CLIENT_ID", ""),
        "keysConfigured": {
            "gemini": bool(env.get("GEMINI_API_KEY")),
            "groq": bool(env.get("GROQ_API_KEY")),
            "openai": bool(env.get("OPENAI_API_KEY")),
            "openrouter": bool(env.get("OPENROUTER_API_KEY")),
            "image": bool(env.get("IMAGE_API_KEY") or env.get("OPENAI_API_KEY"))
        },
        "maskedKeys": {
            "gemini": mask_key(env.get("GEMINI_API_KEY", "")),
            "groq": mask_key(env.get("GROQ_API_KEY", "")),
            "openai": mask_key(env.get("OPENAI_API_KEY", "")),
            "openrouter": mask_key(env.get("OPENROUTER_API_KEY", "")),
            "image": mask_key(env.get("IMAGE_API_KEY") or env.get("OPENAI_API_KEY", ""))
        }
    }

@app.post("/api/save-config")
async def save_config(req: SaveConfigRequest):
    try:
        updates = {}
        if req.geminiKey is not None: updates["GEMINI_API_KEY"] = req.geminiKey.strip()
        if req.groqKey is not None: updates["GROQ_API_KEY"] = req.groqKey.strip()
        if req.openaiKey is not None: updates["OPENAI_API_KEY"] = req.openaiKey.strip()
        if req.openrouterKey is not None: updates["OPENROUTER_API_KEY"] = req.openrouterKey.strip()
        if req.imageKey is not None: updates["IMAGE_API_KEY"] = req.imageKey.strip()
        if req.imageProvider is not None: updates["IMAGE_PROVIDER"] = req.imageProvider.strip()
        if req.defaultProvider is not None: updates["DEFAULT_PROVIDER"] = req.defaultProvider.strip()

        save_env_dict(updates)
        return {"success": True, "message": "Configuration successfully updated in .env!"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/test-key")
async def test_key(req: TestKeyRequest):
    env = load_env_dict()
    provider = req.provider.lower().strip()
    key = (req.apiKey or "").strip()

    if not key:
        env_map = {
            "gemini": "GEMINI_API_KEY",
            "groq": "GROQ_API_KEY",
            "openai": "OPENAI_API_KEY",
            "openrouter": "OPENROUTER_API_KEY",
            "image": "IMAGE_API_KEY"
        }
        key = env.get(env_map.get(provider, ""), "")

    if not key and provider not in ("openrouter", "pollinations"):
        raise HTTPException(status_code=400, detail=f"No API key supplied for {provider.upper()}")

    t0 = time.time()
    try:
        test_reply = ""
        if provider == "gemini":
            test_reply = await call_gemini(key, req.model or "gemini-1.5-flash", "Test ping", "Ping. Reply: OK", [])
        elif provider == "groq":
            test_reply = await call_groq(key, req.model or "openai/gpt-oss-20b", "Test ping", "Ping. Reply: OK", [])
        elif provider == "openai":
            test_reply = await call_openai(key, req.model or "gpt-4o-mini", "Test ping", "Ping. Reply: OK", [])
        elif provider == "openrouter":
            test_reply = await call_openrouter(key, req.model or "qwen/qwen3.8-27b:free", "Test ping", "Ping. Reply: OK", [])
        elif provider in ("image", "pollinations"):
            test_reply = "Image Engine Active"
        else:
            raise HTTPException(status_code=400, detail=f"Unknown provider: {provider}")

        latency = int((time.time() - t0) * 1000)
        return {
            "success": True,
            "latency": latency,
            "message": f"Connection verified! ({latency}ms latency)",
            "sampleResponse": test_reply[:100]
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

# ---------------------------------------------------------------------------
# API: Chat Endpoint with Intelligent Cascade
# ---------------------------------------------------------------------------
@app.post("/api/chat")
async def chat_endpoint(req: ChatRequest):
    user_msg = (req.message or "").strip()

    # Process and append any attached files/documents into context
    if req.attachments and "[USER ATTACHED DOCUMENTS]" not in user_msg:
        att_parts = []
        for idx, att in enumerate(req.attachments):
            att_name = att.get("name", f"file_{idx+1}")
            att_type = att.get("type", "text")
            att_content = att.get("content") or att.get("content_or_url") or ""
            if att.get("category") == "image" or str(att_type).startswith("image/"):
                att_content = f"[Image attached: {att_name}, size: {att.get('formattedSize') or att.get('size') or 'unknown'}]"
            elif att.get("source") == "gdrive" or "drive.google.com" in str(att.get("content_or_url", "")):
                att_content = f"[Google Drive Cloud Resource: {att_name} - URL: {att.get('content_or_url')}]\n{att_content}"
            att_parts.append(f"--- ATTACHED FILE {idx+1}: {att_name} ({att.get('extension') or att_type}) ---\n{str(att_content)[:40000]}\n--- END OF ATTACHED FILE ---")
        
        att_text = "\n\n".join(att_parts)
        user_msg = f"{user_msg}\n\n[USER ATTACHED DOCUMENTS]:\n{att_text}" if user_msg else f"[USER ATTACHED DOCUMENTS]:\n{att_text}"

    if not user_msg:
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    # ----------------------------------------------------
    # LAYER 1: DETERMINISTIC IDENTITY INTERCEPTOR (100% RELIABLE OVERRIDE)
    # ----------------------------------------------------
    if is_identity_query(req.message or user_msg):
        return {
            "success": True,
            "reply": IDENTITY_DIRECT_REPLY,
            "provider": "builtin",
            "model": "identity-interceptor",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        }

    env = load_env_dict()
    provider = req.provider or env.get("DEFAULT_PROVIDER", "auto")
    persona = req.persona or "companion"
    system_prompt = build_system_prompt(persona, req.systemPrompt, req.knowledgeContext, user_msg)

    keys = {
        "gemini": req.apiKey if (req.apiKey and provider == "gemini") else env.get("GEMINI_API_KEY", ""),
        "groq": req.apiKey if (req.apiKey and provider == "groq") else env.get("GROQ_API_KEY", ""),
        "openai": req.apiKey if (req.apiKey and provider == "openai") else env.get("OPENAI_API_KEY", ""),
        "openrouter": req.apiKey if (req.apiKey and provider == "openrouter") else env.get("OPENROUTER_API_KEY", "")
    }

    # ----------------------------------------------------
    # Tool Routing: Image Generation
    # ----------------------------------------------------
    is_img_slash = bool(re.match(r"^/(image|draw|imagine|pic|art)\s+", user_msg, re.IGNORECASE))
    is_img_natural = bool(re.search(r"^(?:generate|create|draw|make|paint|render)\s+(?:an?\s+)?(?:image|picture|photo|artwork|illustration|drawing|portrait|wallpaper)\s+(?:of|for|about|depicting)\s+(.+)", user_msg, re.IGNORECASE)) \
        or bool(re.search(r"^(?:draw|paint|illustrate|render)(?:\s+me)?\s+(?:an?\s+)?(.+)", user_msg, re.IGNORECASE)) \
        or bool(re.search(r"^(?:picture|photo|image|portrait|illustration)\s+(?:of|for)\s+(.+)", user_msg, re.IGNORECASE)) \
        or bool(re.search(r"(?:photo|image|tasveer|picture|chitra)\s+(?:banao|banake do|chahiye|create karo|generate karo)", user_msg, re.IGNORECASE))

    if is_img_slash or is_img_natural:
        clean_prompt = user_msg
        if is_img_slash:
            clean_prompt = re.sub(r"^/(image|draw|imagine|pic|art)\s+", "", user_msg, flags=re.IGNORECASE).strip()
        else:
            clean_prompt = re.sub(r"^(?:generate|create|draw|make|paint|render)\s+(?:an?\s+)?(?:image|picture|photo|artwork|illustration|drawing|portrait|wallpaper)\s+(?:of|for|about|depicting)\s+", "", user_msg, flags=re.IGNORECASE)
            clean_prompt = re.sub(r"^(?:draw|paint|illustrate|render)(?:\s+me)?\s+(?:an?\s+)?", "", clean_prompt, flags=re.IGNORECASE)
            clean_prompt = re.sub(r"^(?:picture|photo|image|portrait|illustration)\s+(?:of|for)\s+", "", clean_prompt, flags=re.IGNORECASE)
            clean_prompt = re.sub(r"(?:photo|image|tasveer|picture|chitra)\s+(?:banao|banake do|chahiye|create karo|generate karo)", "", clean_prompt, flags=re.IGNORECASE).strip()
        if not clean_prompt:
            clean_prompt = user_msg

        seed = int(time.time() * 1000) % 10000000
        pollinations_url = build_optimized_image_url(clean_prompt, seed=seed, width=1280, height=720, model="flux")
        fallback_url = build_fast_fallback_image_url(clean_prompt, seed=seed, width=1280, height=720)

        reply_text = f'Here is your generated image for: **"{clean_prompt}"** ✨\n\n![{clean_prompt}]({pollinations_url})\n\n[📥 Download Image]({pollinations_url})'

        return {
            "success": True,
            "reply": reply_text,
            "isImage": True,
            "imageUrl": pollinations_url,
            "fallbackUrl": fallback_url,
            "prompt": clean_prompt,
            "provider": "pollinations",
            "model": "flux",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        }

    # ----------------------------------------------------
    # Tool Routing: PPT / Presentation Generation
    # ----------------------------------------------------
    is_ppt_slash = bool(re.match(r"^/(ppt|presentation|slides|deck)\s+", user_msg, re.IGNORECASE))
    is_ppt_natural = bool(re.search(r"(?:create|make|generate|build|draft|prepare)\s+(?:a\s+)?(?:(\d+)[ -]slide\s+)?(?:presentation|ppt|powerpoint|slide deck|slides)\s+(?:on|about|for)\s+", user_msg, re.IGNORECASE)) \
        or bool(re.search(r"(?:presentation|ppt|powerpoint|slides)\s+(?:on|about|for)\s+(.+)", user_msg, re.IGNORECASE)) \
        or bool(re.search(r"(?:(\d+)\s+slides?\s+)?(?:ki\s+)?(?:ppt|presentation|slides)\s+(?:banao|banado|create karo|generate karo|chahiye)", user_msg, re.IGNORECASE)) \
        or bool(re.search(r"(?:ppt|presentation)\s+(?:banao|create karo|chahiye)", user_msg, re.IGNORECASE))

    if is_ppt_slash or is_ppt_natural:
        slide_count = 5
        slide_match = re.search(r"(\d+)\s*(?:slides?|slide deck)", user_msg, re.IGNORECASE)
        if slide_match:
            try:
                slide_count = max(5, min(20, int(slide_match.group(1))))
            except Exception:
                pass
            
        if is_ppt_slash:
            topic = re.sub(r"^/(ppt|presentation|slides|deck)\s+", "", user_msg, flags=re.IGNORECASE).strip()
            topic = re.sub(r"(?:^|\s)(?:(\d+)\s*(?:slides?|slide deck)|(?:on|about|for)\s+(\d+)\s*(?:slides?|slide deck))\s*(?:on|about|for)?\s*", " ", topic, flags=re.IGNORECASE)
            topic = re.sub(r"\s*(?:on|about|for)?\s*(\d+)\s*(?:slides?|slide deck)\s*$", "", topic, flags=re.IGNORECASE)
            topic = re.sub(r"^(?:on|about|for)\s+", "", topic, flags=re.IGNORECASE).strip()
        else:
            topic = re.sub(r"(?:create|make|generate|build|draft|prepare)\s+(?:a\s+)?(?:(\d+)[ -]slide\s+)?(?:presentation|ppt|powerpoint|slide deck|slides)\s+(?:on|about|for)\s+", "", user_msg, flags=re.IGNORECASE)
            topic = re.sub(r"(?:presentation|ppt|powerpoint|slides)\s+(?:on|about|for)\s+", "", topic, flags=re.IGNORECASE)
            topic = re.sub(r"(?:(\d+)\s+slides?\s+)?(?:ki\s+)?(?:ppt|presentation|slides)\s+(?:banao|banado|create karo|generate karo|chahiye)", "", topic, flags=re.IGNORECASE).strip()
        if not topic:
            topic = "Executive Presentation"

        deck = await build_presentation_deck_py(topic, slide_count, "modern_blue", keys)
        file_info = create_pptx_file_py(deck)

        slides_lines = []
        for idx, s in enumerate(deck.get("slides", [])):
            bullets_txt = "\n".join(f"  - {b}" for b in s.get("bullets", []))
            slides_lines.append(f"**Slide {idx + 1}: {s.get('slide_title', '')}**\n{bullets_txt}")
        slides_md = "\n\n".join(slides_lines)

        reply_text = f"### 📊 {deck.get('title', topic)}\n*{deck.get('subtitle', '')}*\n\n" \
            f"I have generated a **{len(deck.get('slides', []))}-slide Presentation** on **{topic}**.\n\n" \
            f"#### 📑 Slide Outline:\n\n{slides_md}\n\n" \
            f"---\n\n" \
            f"📥 **[Download Presentation (.pptx)]({file_info['downloadUrl']})**"

        return {
            "success": True,
            "reply": reply_text,
            "isPresentation": True,
            "downloadUrl": file_info["downloadUrl"],
            "filename": file_info["filename"],
            "deck": deck,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        }

    if provider in ("auto", "builtin"):
        if keys["groq"]: provider = "groq"
        elif keys["gemini"]: provider = "gemini"
        elif keys["openai"]: provider = "openai"
        elif keys["openrouter"]: provider = "openrouter"
        else: provider = "builtin"

    # Execution candidates
    attempts = []
    if provider == "groq" and keys["groq"]:
        attempts.append(("groq", lambda: call_groq(keys["groq"], req.model or "openai/gpt-oss-20b", system_prompt, user_msg, req.history)))
    elif provider == "gemini" and keys["gemini"]:
        attempts.append(("gemini", lambda: call_gemini(keys["gemini"], req.model or "gemini-1.5-flash", system_prompt, user_msg, req.history)))
    elif provider == "openai" and keys["openai"]:
        attempts.append(("openai", lambda: call_openai(keys["openai"], req.model or "gpt-4o-mini", system_prompt, user_msg, req.history)))
    elif provider == "openrouter" and keys["openrouter"]:
        attempts.append(("openrouter", lambda: call_openrouter(keys["openrouter"], req.model or "qwen/qwen3.8-27b:free", system_prompt, user_msg, req.history)))

    # Fallback Cascade
    if keys["groq"] and provider != "groq":
        attempts.append(("groq", lambda: call_groq(keys["groq"], "openai/gpt-oss-20b", system_prompt, user_msg, req.history)))
    if keys["openrouter"] and provider != "openrouter":
        attempts.append(("openrouter", lambda: call_openrouter(keys["openrouter"], "qwen/qwen3.8-27b:free", system_prompt, user_msg, req.history)))
    if keys["gemini"] and provider != "gemini":
        attempts.append(("gemini", lambda: call_gemini(keys["gemini"], "gemini-1.5-flash", system_prompt, user_msg, req.history)))
    if keys["openai"] and provider != "openai":
        attempts.append(("openai", lambda: call_openai(keys["openai"], "gpt-4o-mini", system_prompt, user_msg, req.history)))

    # Execute chain
    final_reply = None
    used_provider = "builtin"
    used_model = "shivi-python-brain-v2.5"

    for prov_name, runner in attempts:
        try:
            final_reply = await runner()
            used_provider = prov_name
            used_model = req.model or prov_name
            break
        except Exception as e:
            print(f"[Cascade Notice] {prov_name} attempt failed: {e}. Falling back...")

    if not final_reply:
        final_reply = execute_builtin_engine(
            user_msg,
            persona,
            req.knowledgeContext or ""
        )
        used_provider = "builtin"
        used_model = "shivi-builtin-reasoning"

    return {
        "success": True,
        "reply": final_reply,
        "provider": used_provider,
        "model": used_model,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    }

# ---------------------------------------------------------------------------
# API: Chat Streaming Endpoint (SSE)
# ---------------------------------------------------------------------------
@app.post("/api/chat/stream")
async def chat_stream_endpoint(req: ChatRequest):
    """Streams conversational response token-by-token using Server-Sent Events."""
    # Obtain complete response using cascade
    chat_result = await chat_endpoint(req)
    reply_text = chat_result.get("reply", "")

    async def token_generator():
        words = re.findall(r"\S+|\s+", reply_text)
        for chunk in words:
            data_payload = json.dumps({"chunk": chunk, "done": False})
            yield f"data: {data_payload}\n\n"
            await asyncio.sleep(0.015)
        yield f"data: {json.dumps({'chunk': '', 'done': True, 'provider': chat_result.get('provider')})}\n\n"

    return StreamingResponse(token_generator(), media_type="text/event-stream")


# ---------------------------------------------------------------------------
# API: Dedicated Study Tutor Material & 5-MCQ Quiz Generator
# ---------------------------------------------------------------------------
def _estimate_reading_time(markdown_text: str) -> str:
    words = len(re.findall(r"\S+", markdown_text or ""))
    mins = max(2, min(18, math.ceil(words / 180)))
    return f"~{mins} min read"


def _build_fallback_study_material(topic: str, level: str) -> Dict[str, Any]:
    clean_topic = (topic or "Core Computing Concept").strip()
    lower = clean_topic.lower()

    if "binary search tree" in lower or "bst" in lower:
        md = (
            f"## 1. Core Concept (Simple Intuition)\n\n"
            f"A **Binary Search Tree (BST)** is an ordered binary tree designed for fast lookup, insertion, and deletion. "
            f"Imagine looking up a word in a dictionary: at every page you inspect, words alphabetically earlier go to the left "
            f"and words alphabetically later go to the right, cutting the search space roughly in half at each step.\n\n"
            f"## 2. Formulas & Rules\n\n"
            f"- **BST Ordering Invariant:** For every node $x$, all keys in `left(x)` satisfy $k < x.\\text{{key}}$ and all keys in `right(x)` satisfy $k > x.\\text{{key}}$.\n"
            f"- **Inorder Traversal Rule:** Visiting nodes in **Left $\\rightarrow$ Root $\\rightarrow$ Right** order always yields keys in sorted ascending order.\n"
            f"- **Time Complexity Summary:**\n\n"
            f"| Operation | Average Case (Balanced) | Worst Case (Skewed) | Formula |\n"
            f"|---|---|---|---|\n"
            f"| Search / Lookup | $O(\\log n)$ | $O(n)$ | $T(n) = T(n/2) + O(1)$ |\n"
            f"| Insert | $O(\\log n)$ | $O(n)$ | $O(h)$ where $h$ is height |\n"
            f"| Delete | $O(\\log n)$ | $O(n)$ | Replace 2-child node with inorder successor |\n\n"
            f"## 3. Step-by-Step Example\n\n"
            f"Consider inserting keys `[50, 30, 70, 20, 40, 60]` into an empty BST:\n\n"
            f"1. Insert `50` as the root.\n"
            f"2. Insert `30`: since $30 < 50$, place it as `50.left`.\n"
            f"3. Insert `70`: since $70 > 50$, place it as `50.right`.\n"
            f"4. Insert `20` and `40`: compare against root `50` (go left) and then compare against `30` (`20` goes left, `40` goes right).\n\n"
            f"```python\n"
            f"class Node:\n"
            f"    def __init__(self, key):\n"
            f"        self.key = key\n"
            f"        self.left = None\n"
            f"        self.right = None\n\n"
            f"def insert(root, key):\n"
            f"    if root is None:\n"
            f"        return Node(key)\n"
            f"    if key < root.key:\n"
            f"        root.left = insert(root.left, key)\n"
            f"    elif key > root.key:\n"
            f"        root.right = insert(root.right, key)\n"
            f"    return root\n"
            f"```\n\n"
            f"## 4. Exam Viva Q&A\n\n"
            f"- **Q1: Which traversal prints a BST in sorted order?** — Inorder traversal (`Left -> Root -> Right`).\n"
            f"- **Q2: When does a BST degrade to $O(n)$ height?** — When sorted or reverse-sorted elements are inserted sequentially without balancing.\n"
            f"- **Q3: How do you delete a node with two children?** — Replace its key with either its **inorder successor** (smallest node in the right subtree) or inorder predecessor, then delete that replacement node.\n"
        )
        quiz = [
            {
                "question": "Which tree traversal visits the keys of a Binary Search Tree in ascending sorted order?",
                "options": ["Preorder traversal", "Inorder traversal", "Postorder traversal", "Level-order traversal"],
                "correctIndex": 1,
                "explanation": "Inorder traversal processes Left, then Root, then Right, matching the BST invariant Left < Root < Right."
            },
            {
                "question": "What is the worst-case time complexity of searching for a key in an unbalanced BST with n nodes?",
                "options": ["O(1)", "O(log n)", "O(n)", "O(n log n)"],
                "correctIndex": 2,
                "explanation": "Inserting sorted elements creates a skewed chain of height n - 1, making search O(n)."
            },
            {
                "question": "When deleting a BST node that has two non-null children, which node commonly replaces it?",
                "options": ["Any leaf node in the tree", "The root node", "Its inorder successor or predecessor", "Its immediate parent"],
                "correctIndex": 2,
                "explanation": "The inorder successor (minimum of right subtree) or predecessor (maximum of left subtree) preserves the BST ordering property."
            },
            {
                "question": "If the root key of a BST is 45, where must key 38 be inserted?",
                "options": ["Right subtree of 45", "Left subtree of 45", "As the new root", "At level 0 only"],
                "correctIndex": 1,
                "explanation": "Because 38 < 45, it belongs strictly inside the left subtree."
            },
            {
                "question": "What is the recurrence for average-case search in a height-balanced BST?",
                "options": ["T(n) = T(n-1) + O(1)", "T(n) = 2T(n/2) + O(n)", "T(n) = T(n/2) + O(1)", "T(n) = O(n^2)"],
                "correctIndex": 2,
                "explanation": "Each comparison eliminates roughly half of the remaining keys, giving O(log n) steps."
            }
        ]
    elif "dijkstra" in lower:
        md = (
            f"## 1. Core Concept (Simple Intuition)\n\n"
            f"**Dijkstra's Algorithm** finds the shortest path from one starting node (source) to all other reachable nodes in a weighted graph with **non-negative edge weights**. "
            f"Think of pouring water onto a road map at your home: water expands outward along the shortest roads first, permanently settling each intersection the first moment the wavefront reaches it.\n\n"
            f"## 2. Formulas & Rules\n\n"
            f"- **Edge Relaxation Condition:** For directed edge $(u, v)$ with weight $w(u, v) \\ge 0$:\n\n"
            f"$$d[v] = \\min\\big(d[v],\\; d[u] + w(u, v)\\big)$$\n\n"
            f"- **Non-Negativity Rule:** Every weight must satisfy $w(u, v) \\ge 0$; otherwise an already finalized vertex could later discover a cheaper path.\n"
            f"- **Time & Space Complexity:** Using a binary min-heap priority queue, time complexity is $O((V + E)\\log V)$ and auxiliary space is $O(V + E)$.\n\n"
            f"| Algorithm | Negative Weights Allowed? | Complexity (Adj. List) |\n"
            f"|---|---|---|\n"
            f"| Dijkstra | No ($w \\ge 0$) | $O((V + E)\\log V)$ |\n"
            f"| Bellman-Ford | Yes (detects neg. cycles) | $O(VE)$ |\n\n"
            f"## 3. Step-by-Step Example\n\n"
            f"```python\n"
            f"import heapq\n\n"
            f"def dijkstra(graph, start):\n"
            f"    dist = {{node: float('inf') for node in graph}}\n"
            f"    dist[start] = 0\n"
            f"    pq = [(0, start)]\n"
            f"    while pq:\n"
            f"        cur_d, u = heapq.heappop(pq)\n"
            f"        if cur_d > dist[u]:\n"
            f"            continue\n"
            f"        for v, w in graph[u]:\n"
            f"            if cur_d + w < dist[v]:\n"
            f"                dist[v] = cur_d + w\n"
            f"                heapq.heappush(pq, (dist[v], v))\n"
            f"    return dist\n"
            f"```\n\n"
            f"## 4. Exam Viva Q&A\n\n"
            f"- **Q1: Why does Dijkstra fail on negative edge weights?** — Because greedy selection assumes distance never shrinks once a vertex is popped as minimum.\n"
            f"- **Q2: Which data structure optimizes sparse graphs?** — A binary min-heap (or Fibonacci heap theoretically) with adjacency lists.\n"
            f"- **Q3: What is edge relaxation?** — Testing whether routing through $u$ strictly improves the best known distance $d[v]$.\n"
        )
        quiz = [
            {
                "question": "Which assumption must hold for Dijkstra's algorithm to guarantee shortest paths?",
                "options": ["Graph must be acyclic", "All edge weights must be non-negative", "Graph must be complete", "Edges must have unit weights"],
                "correctIndex": 1,
                "explanation": "Greedy finalization is valid only when edge weights are >= 0."
            },
            {
                "question": "What is the time complexity of Dijkstra's algorithm with an adjacency list and binary min-heap?",
                "options": ["O(V^3)", "O((V + E) log V)", "O(V * E)", "O(V + E)"],
                "correctIndex": 1,
                "explanation": "Up to E relaxations push to a heap of size O(V), costing O((V + E) log V)."
            },
            {
                "question": "Which formula defines the edge relaxation step for edge (u, v) of weight w?",
                "options": ["d[v] = max(d[v], d[u] + w)", "d[v] = min(d[v], d[u] + w)", "d[u] = d[v] - w", "d[v] = w"],
                "correctIndex": 1,
                "explanation": "If d[u] + w < d[v], d[v] is updated to the shorter path cost."
            },
            {
                "question": "Which algorithm handles negative edge weights safely instead of Dijkstra?",
                "options": ["Kruskal's Algorithm", "Bellman-Ford Algorithm", "Prim's Algorithm", "BFS"],
                "correctIndex": 1,
                "explanation": "Bellman-Ford relaxes all edges V - 1 times and detects negative-weight cycles."
            },
            {
                "question": "Dijkstra's algorithm belongs to which algorithmic paradigm?",
                "options": ["Backtracking", "Divide and Conquer", "Greedy Method", "Randomized"],
                "correctIndex": 2,
                "explanation": "It greedily selects the unvisited vertex with minimum tentative distance."
            }
        ]
    else:
        md = (
            f"## 1. Core Concept (Simple Intuition)\n\n"
            f"**{clean_topic}** ({level}) is an essential foundational concept best understood by breaking it into first principles: "
            f"what problem it solves, the invariant rules that keep it consistent, and how each step transforms inputs into predictable outcomes. "
            f"Think of it like a well-organized blueprint where each component has a dedicated constraint and clear measurable efficiency.\n\n"
            f"## 2. Formulas & Rules\n\n"
            f"- **Core Definition:** Identify the primary state variables, constraints, and boundary conditions governing **{clean_topic}**.\n"
            f"- **Key Relationship:** When modeling scale or performance, express cost as $T(n) = \\sum_{{i=1}}^{{k}} c_i \\cdot f_i(n)$ and verify base cases cleanly.\n\n"
            f"| Aspect | Practical Behavior | Exam Focus |\n"
            f"|---|---|---|\n"
            f"| Core Purpose | Solves structured problem reliably | State definition & assumptions |\n"
            f"| Invariant Rule | Preserves correctness across steps | Boundary & edge-case checks |\n"
            f"| Efficiency | Balances time vs memory trade-offs | Big-O / derivation steps |\n\n"
            f"## 3. Step-by-Step Example\n\n"
            f"1. **Step 1 — Setup:** Define inputs, initial state, and assumptions for **{clean_topic}**.\n"
            f"2. **Step 2 — Apply Core Rule:** Trace one concrete transition carefully and verify invariants hold.\n"
            f"3. **Step 3 — Verify Result:** Check edge cases (empty/zero/extreme values) to confirm accuracy.\n\n"
            f"```python\n"
            f"# Structured template workflow for {clean_topic}\n"
            f"def solve_example(items):\n"
            f"    \"\"\"Demonstrates clean O(n) single-pass verification.\"\"\"\n"
            f"    result = []\n"
            f"    for idx, val in enumerate(items):\n"
            f"        result.append((idx, val))\n"
            f"    return result\n"
            f"```\n\n"
            f"## 4. Exam Viva Q&A\n\n"
            f"- **Q1: Why is {clean_topic} important in {level}?** — It establishes a systematic, testable framework that scales reliably across real problem sets.\n"
            f"- **Q2: What common edge case trips students up?** — Forgetting boundary conditions such as empty inputs, zero denominators, or degenerate cases.\n"
            f"- **Q3: How can you verify an answer on an exam?** — Plug a small toy input back into the core invariant or equation to confirm both sides match.\n"
        )
        quiz = [
            {
                "question": f"What is the best first step when analyzing or solving a problem involving {clean_topic}?",
                "options": [
                    "Skip assumptions and guess the output",
                    "Identify inputs, constraints, and core invariant rules",
                    "Ignore boundary edge cases",
                    "Memorize without verifying units or complexity"
                ],
                "correctIndex": 1,
                "explanation": "Clearly stating constraints, assumptions, and invariants prevents edge-case errors in exams."
            },
            {
                "question": f"Which section helps confirm correctness before finalizing an answer on {clean_topic}?",
                "options": [
                    "Removing step-by-step intermediate calculations",
                    "Testing with a small base case or concrete example",
                    "Avoiding comparison tables",
                    "Dropping units and complexity notation"
                ],
                "correctIndex": 1,
                "explanation": "Tracing a small concrete example immediately reveals off-by-one or formula mistakes."
            },
            {
                "question": "Why are comparison tables useful in exam revision?",
                "options": [
                    "They make notes longer without structure",
                    "They contrast trade-offs, preconditions, and complexity side by side",
                    "They replace mathematical notation completely",
                    "They only work for non-technical subjects"
                ],
                "correctIndex": 1,
                "explanation": "Side-by-side tables sharpen recall for 'Difference Between' and viva questions."
            },
            {
                "question": "In algorithm and system analysis, what does Big-O notation capture?",
                "options": [
                    "Exact CPU clock speed in GHz",
                    "Asymptotic upper bound on growth rate as input size n increases",
                    "Total lines of code in a file",
                    "Monitor resolution"
                ],
                "correctIndex": 1,
                "explanation": "Big-O measures how time or space scales asymptotically with input size n."
            },
            {
                "question": "What should you always check after solving a numerical or algorithmic example?",
                "options": [
                    "Ignore signs and constraints",
                    "Verify boundary conditions and units/complexity bounds",
                    "Erase intermediate derivation steps",
                    "Assume average case equals worst case"
                ],
                "correctIndex": 1,
                "explanation": "Verifying boundary conditions and complexity/units guarantees full exam credit."
            }
        ]

    return {
        "success": True,
        "topic": clean_topic,
        "level": level,
        "readingTime": _estimate_reading_time(md),
        "markdown": md,
        "quiz": quiz,
        "provider": "builtin",
        "model": "shivi-study-engine",
    }


def _parse_study_material_payload(raw_text: str, topic: str, level: str) -> Optional[Dict[str, Any]]:
    if not raw_text or not raw_text.strip():
        return None
    text = raw_text.strip()
    quiz: List[Dict[str, Any]] = []
    markdown = text

    # Look for delimited quiz block ---QUIZ_JSON--- ... ---END_QUIZ_JSON--- or trailing JSON array/object
    quiz_match = re.search(r"---QUIZ_JSON---\s*([\s\S]*?)\s*---END_QUIZ_JSON---", text, re.IGNORECASE)
    if quiz_match:
        markdown = (text[:quiz_match.start()] + text[quiz_match.end():]).strip()
        json_candidate = re.sub(r"^```(?:json)?|```$", "", quiz_match.group(1).strip(), flags=re.IGNORECASE | re.MULTILINE).strip()
        try:
            parsed = json.loads(json_candidate)
            if isinstance(parsed, list):
                quiz = parsed
            elif isinstance(parsed, dict) and isinstance(parsed.get("quiz"), list):
                quiz = parsed["quiz"]
        except Exception:
            quiz = []
    elif text.startswith("{"):
        cleaned = re.sub(r"^```(?:json)?|```$", "", text, flags=re.IGNORECASE | re.MULTILINE).strip()
        try:
            obj = json.loads(cleaned)
            if isinstance(obj, dict) and obj.get("markdown"):
                markdown = str(obj["markdown"]).strip()
                if isinstance(obj.get("quiz"), list):
                    quiz = obj["quiz"]
        except Exception:
            pass

    normalized_quiz = []
    for item in quiz[:5]:
        if not isinstance(item, dict):
            continue
        q = str(item.get("question") or "").strip()
        opts = [str(o).strip() for o in (item.get("options") or []) if str(o).strip()]
        if not q or len(opts) < 2:
            continue
        while len(opts) < 4:
            opts.append(f"Option {chr(65 + len(opts))}")
        try:
            ci = int(item.get("correctIndex", 0))
        except Exception:
            ci = 0
        if ci < 0 or ci >= len(opts[:4]):
            ci = 0
        normalized_quiz.append({
            "question": q,
            "options": opts[:4],
            "correctIndex": ci,
            "explanation": str(item.get("explanation") or "Review the core concept and rules above.").strip()
        })

    if len(markdown) < 120:
        return None
    if len(normalized_quiz) < 3:
        fallback = _build_fallback_study_material(topic, level)
        normalized_quiz = fallback["quiz"]

    return {
        "success": True,
        "topic": topic,
        "level": level,
        "readingTime": _estimate_reading_time(markdown),
        "markdown": markdown,
        "quiz": normalized_quiz,
    }


@app.post("/api/study/material")
async def generate_study_material(req: StudyMaterialRequest):
    topic = (req.topic or "").strip()
    if not topic:
        raise HTTPException(status_code=400, detail="Topic is required.")
    level = (req.level or "B.Tech / Exam Prep").strip()

    env = load_env_dict()
    provider = req.provider or env.get("DEFAULT_PROVIDER", "auto")
    keys = {
        "gemini": req.apiKey if (req.apiKey and provider == "gemini") else env.get("GEMINI_API_KEY", ""),
        "groq": req.apiKey if (req.apiKey and provider == "groq") else env.get("GROQ_API_KEY", ""),
        "openai": req.apiKey if (req.apiKey and provider == "openai") else env.get("OPENAI_API_KEY", ""),
        "openrouter": req.apiKey if (req.apiKey and provider == "openrouter") else env.get("OPENROUTER_API_KEY", ""),
    }

    study_system = (
        "You are ShiviAI Academic Tutor — an expert educator and Notion-grade textbook author. "
        "Write a clear, thorough, exam-ready study chapter in Markdown with proper LaTeX ($...$ and $$...$$). "
        "You MUST use these exact four level-2 Markdown headings so Table of Contents jump links match:\n"
        "## 1. Core Concept\n"
        "## 2. Formulas & Rules\n"
        "## 3. Step-by-Step Example\n"
        "## 4. Exam Viva Q&A\n\n"
        "Include comparison tables and clean commented code where applicable. "
        "At the very end AFTER the Markdown article, output EXACTLY 5 multiple-choice questions inside:\n"
        "---QUIZ_JSON---\n"
        '[{"question":"...","options":["A","B","C","D"],"correctIndex":0,"explanation":"..."}]\n'
        "---END_QUIZ_JSON---"
    )
    user_prompt = f"Create a complete, exam-ready study guide and 5-question quiz on '{topic}' tailored for level: {level}."

    if provider in ("auto", "builtin"):
        if keys["groq"]: provider = "groq"
        elif keys["gemini"]: provider = "gemini"
        elif keys["openai"]: provider = "openai"
        elif keys["openrouter"]: provider = "openrouter"
        else: provider = "builtin"

    attempts = []
    if provider == "groq" and keys["groq"]:
        attempts.append(("groq", lambda: call_groq(keys["groq"], req.model or "openai/gpt-oss-20b", study_system, user_prompt, [])))
    elif provider == "gemini" and keys["gemini"]:
        attempts.append(("gemini", lambda: call_gemini(keys["gemini"], req.model or "gemini-1.5-flash", study_system, user_prompt, [])))
    elif provider == "openai" and keys["openai"]:
        attempts.append(("openai", lambda: call_openai(keys["openai"], req.model or "gpt-4o-mini", study_system, user_prompt, [])))
    elif provider == "openrouter" and keys["openrouter"]:
        attempts.append(("openrouter", lambda: call_openrouter(keys["openrouter"], req.model or "qwen/qwen3.8-27b:free", study_system, user_prompt, [])))

    if keys["groq"] and provider != "groq":
        attempts.append(("groq", lambda: call_groq(keys["groq"], "openai/gpt-oss-20b", study_system, user_prompt, [])))
    if keys["gemini"] and provider != "gemini":
        attempts.append(("gemini", lambda: call_gemini(keys["gemini"], "gemini-1.5-flash", study_system, user_prompt, [])))
    if keys["openai"] and provider != "openai":
        attempts.append(("openai", lambda: call_openai(keys["openai"], "gpt-4o-mini", study_system, user_prompt, [])))

    for prov_name, runner in attempts:
        try:
            raw_reply = await runner()
            parsed = _parse_study_material_payload(raw_reply, topic, level)
            if parsed:
                parsed["provider"] = prov_name
                parsed["model"] = req.model or prov_name
                return parsed
        except Exception as e:
            logger.warning(f"[Study Material Cascade] {prov_name} failed: {e}")

    return _build_fallback_study_material(topic, level)

# ---------------------------------------------------------------------------
# API: Image Generation Endpoint
# ---------------------------------------------------------------------------
@app.post("/api/generate-image")
async def generate_image_endpoint(req: ImageRequest, background_tasks: BackgroundTasks):
    prompt = req.prompt.strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="Prompt is required for image generation")

    env = load_env_dict()
    provider = req.provider or env.get("IMAGE_PROVIDER", "pollinations")
    api_key = req.apiKey or env.get("IMAGE_API_KEY") or env.get("OPENAI_API_KEY", "")

    # Style enhancers
    enhanced_prompt = prompt
    style_presets = {
        "photorealistic": ", 8k resolution, cinematic lighting, photorealistic, ultra-detailed, master photography, 35mm lens",
        "anime": ", anime artwork, makoto shinkai aesthetic, vibrant colors, detailed lineart, studio ghibli style",
        "cyberpunk": ", cyberpunk aesthetic, neon glow, futuristic city, octane render, volumetric smoke, ray tracing",
        "3d-render": ", 3D render, blender 3D, unreal engine 5, octane render, glossy textures, volumetric lighting",
        "oil-painting": ", oil painting style, visible brush strokes, fine art masterpiece, classical canvas texture",
        "minimalist": ", minimalist vector art, clean lines, elegant flat design, modern aesthetic"
    }
    if req.style in style_presets:
        enhanced_prompt += style_presets[req.style]

    # Check for OpenAI DALL-E 3
    if (provider == "openai" or (provider == "auto" and api_key.startswith("sk-"))) and api_key:
        try:
            client = get_http_client()
            res = await client.post(
                "https://api.openai.com/v1/images/generations",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": req.model or "dall-e-3",
                    "prompt": enhanced_prompt,
                    "n": 1,
                    "size": req.size if "x" in req.size else "1024x1024",
                    "quality": "standard"
                },
                timeout=45.0
            )
            if res.status_code == 200:
                data = res.json()
                img_url = data["data"][0]["url"]
                revised = data["data"][0].get("revised_prompt", enhanced_prompt)

                safe_name = re.sub(r'[^a-zA-Z0-9_\-]', '_', prompt[:25]).strip('_') or "dalle"
                filename = f"{safe_name}_{int(time.time())}.jpg"
                filepath = IMAGES_DIR / filename
                background_tasks.add_task(download_image_task, img_url, filepath)

                return {
                    "success": True,
                    "imageUrl": img_url,
                    "localUrl": f"/generated_images/{filename}",
                    "prompt": prompt,
                    "revisedPrompt": revised,
                    "provider": "openai",
                    "model": "dall-e-3"
                }
        except Exception as e:
            print(f"[DALL-E Warning]: {e}. Falling back to Pollinations Flux...")

    # Pollinations Flux (High-Resolution 1280x720 16:9 Endpoint for peak clarity)
    width, height = 1280, 720
    if "x" in req.size:
        try:
            w, h = req.size.split("x")
            width, height = int(w), int(h)
        except Exception:
            pass

    seed = int(time.time() * 1000) % 10000000
    pollinations_url = build_optimized_image_url(enhanced_prompt, seed=seed, width=width, height=height, model="flux")
    fallback_url = build_fast_fallback_image_url(enhanced_prompt, seed=seed, width=width, height=height)

    safe_name = re.sub(r'[^a-zA-Z0-9_\-]', '_', prompt[:25]).strip('_') or "flux"
    filename = f"{safe_name}_{int(time.time())}.jpg"
    filepath = IMAGES_DIR / filename

    # Background download to local disk
    background_tasks.add_task(download_image_task, pollinations_url, filepath)

    return {
        "success": True,
        "imageUrl": pollinations_url,
        "fallbackUrl": fallback_url,
        "localUrl": f"/generated_images/{filename}",
        "prompt": prompt,
        "revisedPrompt": enhanced_prompt,
        "provider": "pollinations",
        "model": "flux"
    }

# ---------------------------------------------------------------------------
# API: Presentation Generator (.pptx Outline & Structure)
# ---------------------------------------------------------------------------

def hash_code(s: str) -> int:
    h = 0
    s_str = str(s or "")
    for ch in s_str:
        h = ((h << 5) - h + ord(ch)) & 0xFFFFFFFF
    if h >= 0x80000000:
        h -= 0x100000000
    return h

# Banned generic/abstract terms that produce non-contextual images
_IMAGE_ABSTRACT_TERMS = re.compile(
    r'\b(abstract|surreal|geometric shapes?|neon glow|digital wave|glowing swirls?|'
    r'3D data visualization|hologram|futuristic background|technology background|'
    r'digital transformation|innovation concept|business concept|modern technology|'
    r'artificial intelligence concept|data concept|futuristic city|blockchain network)\b',
    flags=re.IGNORECASE
)

_CLARITY_MODIFIERS = [
    "hyperrealistic professional 8k photography",
    "sharp focus",
    "studio lighting",
    "award-winning composition",
    "clean cinematic depth of field",
    "ultra high-definition textures",
    "color graded"
]
_STYLE_SUFFIX = ", ".join(_CLARITY_MODIFIERS)

def enhance_image_prompt(raw_prompt: str, domain_context: str = "") -> str:
    """Automated prompt refiner turning raw or short user prompts into
    high-detail photorealistic visual descriptions."""
    if not raw_prompt:
        return ""

    # 1. Clean prompt from code/markdown syntax
    prompt = re.sub(r'```[\s\S]*?```', '', str(raw_prompt))
    prompt = re.sub(r'`([^`]+)`', r'\1', prompt)
    prompt = re.sub(r'[\n\r\t]+', ' ', prompt)
    prompt = _IMAGE_ABSTRACT_TERMS.sub('', prompt)
    prompt = re.sub(r'\s{2,}', ' ', prompt).strip()

    if not prompt:
        prompt = "authentic real-world subject"

    # 2. Enforce context
    if domain_context and domain_context.lower() not in prompt.lower():
        full_prompt = f"{domain_context}: {prompt}"
    else:
        full_prompt = prompt

    # 3. Append professional cinematography & clarity modifiers
    if "hyperrealistic professional 8k photography" not in full_prompt:
        full_prompt = f"{full_prompt}, {_STYLE_SUFFIX}"

    return full_prompt

def build_optimized_image_url(raw_prompt: str, seed: int = 42, width: int = 1280, height: int = 720, model: str = "flux") -> str:
    """Builds a High-Resolution 1280x720 16:9 Endpoint with Flux or Turbo model for peak clarity."""
    enhanced = enhance_image_prompt(raw_prompt)
    target_model = "turbo" if model == "turbo" else "flux"
    safe_seed = abs(int(seed) if seed else 42)
    safe_encoded = urllib.parse.quote(enhanced)
    return f"https://image.pollinations.ai/prompt/{safe_encoded}?width={width}&height={height}&model={target_model}&nologo=true&enhance=true&quality=high&seed={safe_seed}"

def build_fast_fallback_image_url(raw_prompt: str, seed: int = 42, width: int = 1280, height: int = 720) -> str:
    """Ultra-fast CDN fallback using Pollinations Turbo (1.2s delivery) at 1280x720 HD."""
    return build_optimized_image_url(raw_prompt, seed=seed, width=width, height=height, model="turbo")

def build_contextual_slide_image_url(slide: dict, topic: str, index: int) -> str:
    """Build a Pollinations.ai URL with a highly specific, photographic prompt
    derived from the LLM-generated image_prompt field at 1280x720 HD 16:9 resolution."""
    slide_obj = slide or {}
    raw_title = str(slide_obj.get("title") or slide_obj.get("slide_title") or "").strip()
    key_subject = re.sub(r'[^a-zA-Z0-9 ]', '', raw_title).strip()

    # Priority: image_prompt > visual_description > image_search_query > bullets
    specific_context = (
        str(slide_obj.get("image_prompt") or "").strip()
        or str(slide_obj.get("visual_description") or "").strip()
        or str(slide_obj.get("image_search_query") or "").strip()
    )

    # If still empty, derive from first bullet's descriptive portion (strip the bold keyword)
    if not specific_context:
        bullets = slide_obj.get("bullets")
        if bullets and isinstance(bullets, list):
            for b in bullets:
                stripped = re.sub(r'^\*\*.*?\*\*:\s*', '', str(b)).strip()
                stripped = re.sub(r'[^a-zA-Z0-9 ,.]', '', stripped).strip()
                if len(stripped) > 20:
                    specific_context = stripped[:120]
                    break

    # Last resort: topic + slide title
    if not specific_context:
        specific_context = f"{topic} {key_subject}".strip() or f"{topic} slide {index}"

    seed = (int(index) if index else 1) * 137
    return build_optimized_image_url(specific_context, seed=seed, width=800, height=500, model="turbo")

def repair_truncated_json(json_str: str) -> Optional[dict]:
    """Multi-pass JSON repair: strip markdown fences, extract first JSON object,
    balance brackets for truncated responses, then fall back to partial-slide recovery."""
    if not json_str or not isinstance(json_str, str):
        return None

    # Pass 1: Strip markdown code fences and leading/trailing whitespace
    text = re.sub(r'```(?:json)?', '', json_str, flags=re.IGNORECASE).replace('```', '').strip()

    # Pass 2: Slice from first '{' to discard any conversational preamble
    first_brace = text.find('{')
    if first_brace == -1:
        return None
    text = text[first_brace:].strip()

    # Pass 3: Attempt clean parse first
    try:
        return json.loads(text)
    except Exception:
        pass

    # Pass 4: Balance unmatched brackets by appending missing close tokens
    def _balance_brackets(s: str) -> str:
        open_braces = s.count('{') - s.count('}')
        open_brackets = s.count('[') - s.count(']')
        # Strip trailing commas before closing
        s = re.sub(r',\s*$', '', s.rstrip())
        s += ']' * max(0, open_brackets)
        s += '}' * max(0, open_braces)
        return s

    balanced = _balance_brackets(text)
    try:
        result = json.loads(balanced)
        if isinstance(result, dict) and isinstance(result.get('slides'), list) and len(result['slides']) > 0:
            return result
    except Exception:
        pass

    # Pass 5: Partial slide recovery — find last complete slide object
    slides_index = text.find('"slides"')
    if slides_index == -1:
        return None

    # Find the slides array opening bracket
    arr_open = text.find('[', slides_index)
    if arr_open == -1:
        return None

    # Walk backwards from end to find last complete slide object
    depth = 0
    last_complete_end = -1
    i = arr_open + 1
    while i < len(text):
        ch = text[i]
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                last_complete_end = i
        i += 1

    if last_complete_end > arr_open:
        # Reconstruct JSON up to last complete slide
        prefix = text[:arr_open + 1]  # up to and including '['
        slides_body = text[arr_open + 1:last_complete_end + 1].rstrip().rstrip(',')
        # Rebuild the outer wrapper from the original text prefix
        outer_prefix = text[:slides_index]  # deck_title, topic, etc.
        candidate = outer_prefix + '"slides": [' + slides_body + ']}'
        try:
            result = json.loads(candidate)
            if isinstance(result, dict) and isinstance(result.get('slides'), list) and len(result['slides']) > 0:
                print(f"[JSON Partial Recovery]: Recovered {len(result['slides'])} slides from truncated response.")
                return result
        except Exception as e:
            print(f"[Truncated JSON Recovery Failed]: {e}")

    return None

def normalize_presentation_deck(deck: dict, topic: str = "Executive Presentation", fallback_count: int = 5) -> dict:
    target_count = min(20, max(5, int(fallback_count) if (fallback_count and str(fallback_count).isdigit()) else 5))
    clean_topic = (topic or "Strategic Initiative").strip()

    if not deck or not isinstance(deck, dict):
        return generate_rich_fallback_deck_py(clean_topic, target_count)

    raw_title = deck.get("deck_title") or deck.get("title") or (f"{clean_topic}: Executive Masterclass" if clean_topic else "Keynote Presentation")
    deck_title = str(raw_title).strip().strip('"').strip("'")
    theme = str(deck.get("theme") or "dark_modern").lower()
    raw_slides = deck.get("slides") or []

    if not isinstance(raw_slides, list) or len(raw_slides) == 0:
        return generate_rich_fallback_deck_py(clean_topic, target_count, theme)

    normalized_slides = []
    total_raw = len(raw_slides)

    for idx, s in enumerate(raw_slides):
        if not isinstance(s, dict):
            continue
        slide_num = idx + 1

        # 1. Layout Type
        raw_layout = str(s.get("layout_type") or s.get("layout") or "").lower()
        layout_type = "title_hero" if (idx == 0 or "title" in raw_layout) else "split_image_content"

        # 2. Category / Kicker
        default_cat = "EXECUTIVE BRIEFING" if idx == 0 else ("STRATEGIC OBJECTIVE" if idx == 1 else ("STRATEGIC ROADMAP" if idx == total_raw - 1 else f"CORE PILLAR 0{idx}"))
        category = str(s.get("category") or s.get("badge") or default_cat).upper().strip()

        # 3. Slide Title & Subtitle
        raw_st = str(s.get("title") or s.get("slide_title") or f"Strategic Pillar 0{slide_num}").strip()
        slide_title = raw_st if raw_st != clean_topic else f"Strategic Insights: {clean_topic}"
        subtitle = str(s.get("subtitle") or "").strip()

        # 4. Objective
        objective = str(s.get("objective") or s.get("speaker_notes") or "").strip()
        if not objective:
            if idx == 0:
                objective = f"Deliver an authoritative, C-level executive briefing on {clean_topic}."
            elif idx == 1:
                objective = "Define measurable milestones and overcome existing structural bottlenecks."
            elif idx == total_raw - 1:
                objective = "Actionable implementation roadmap and immediate leadership mandate."
            else:
                objective = "Deep-dive analysis of core mechanisms and impact drivers."

        # 5. Bullets
        bullets = []
        raw_bullets = s.get("bullets")
        if raw_bullets and isinstance(raw_bullets, list):
            for b in raw_bullets:
                b_str = str(b).strip()
                if b_str:
                    bullets.append(b_str)
        elif s.get("cards_or_points") and isinstance(s["cards_or_points"], list):
            for c in s["cards_or_points"]:
                if isinstance(c, dict):
                    t = str(c.get("title") or c.get("label") or "Core Vector").strip()
                    d = str(c.get("description") or c.get("detail") or "").strip()
                    bullets.append(f"**{t}**: {d}")
                elif isinstance(c, str) and c.strip():
                    bullets.append(c.strip())

        # Strict bullet sanitization: filter out placeholders, shallow points, and title/topic repeats
        title_lower = slide_title.lower().strip()
        topic_lower = clean_topic.lower().strip()
        deck_lower = deck_title.lower().strip()
        placeholder_regex = re.compile(r'^(placeholder|lorem ipsum|bullet point|sample point|click to edit|point \d+|item \d+)\b', re.IGNORECASE)

        cleaned_bullets = []
        for b in bullets:
            b_clean = str(b).strip()
            b_clean = re.sub(r'^[•\-\*]\s*', '', b_clean).strip()
            if not b_clean or len(b_clean) < 15:
                continue
            if placeholder_regex.search(b_clean):
                continue

            core_text = re.sub(r'^\*\*.*?\*\*:\s*', '', b_clean).strip().lower()
            if core_text == title_lower or core_text == topic_lower or core_text == deck_lower:
                continue
            if b_clean.lower().strip('*: ') in [title_lower, topic_lower, deck_lower]:
                continue

            # Ensure "**Keyword**: Content" format
            match = re.match(r'^\*\*(.*?)\*\*:\s*(.*)$', b_clean)
            if not match:
                if ":" in b_clean:
                    parts = b_clean.split(":", 1)
                    kw = parts[0].replace("*", "").strip()
                    desc = parts[1].strip()
                    b_clean = f"**{kw}**: {desc}"
                else:
                    words = b_clean.split()
                    kw = " ".join(words[:2]).replace("*", "").strip()
                    desc = " ".join(words[2:]).strip()
                    b_clean = f"**{kw}**: {desc}" if desc else f"**Core Vector**: {b_clean}"

            cleaned_bullets.append(b_clean)

        bullets = cleaned_bullets

        if len(bullets) < 3:
            # Topic-contextual fallback bullets — never repeat title or bare topic name
            t = clean_topic  # shorthand
            if idx == 0:
                bullets = [
                    f"**Strategic Intent**: Defines the transformative vision, architectural blueprint, and measurable deliverables required to operationalize {t} at enterprise scale.",
                    f"**Target Audience**: Structured for C-suite executives, engineering directors, and cross-functional leads driving {t} adoption across organizational units.",
                    f"**Execution Scope**: Covers the end-to-end operational lifecycle from foundational architecture to resilient production deployment."
                ]
            elif idx == 1:
                bullets = [
                    f"**Operational Efficiency**: Automating redundant manual workflows within {t} pipelines reduces cycle time by up to 35% and eliminates human error at scale.",
                    f"**System Reliability**: Implementing real-time telemetry and circuit-breaker verification checks ensures {t} infrastructure maintains 99.9% SLA compliance under peak load.",
                    f"**Scalable Architecture**: Decoupling {t} service components introduces modularity, enabling predictable horizontal throughput as data density and user concurrency expand."
                ]
            elif idx == total_raw - 1:
                bullets = [
                    f"**Phase 1 Foundation (Days 1–14)**: Establish {t} telemetry baselines, onboard a cross-functional pilot team, and validate core infrastructure dependencies.",
                    f"**Continuous Verification**: Expand deployment with automated benchmark validation gates ensuring rigorous production SLA compliance.",
                    f"**Measurable ROI Targets**: Quantify capital efficiency gains through iterative {t} feedback loops, targeting a minimum 3× return on investment within 90 days."
                ]
            else:
                bullets = [
                    f"**Architectural Decoupling**: Partitioning {t} execution pathways eliminates single points of failure while sustaining deterministic, auditable throughput under concurrent load.",
                    f"**Empirical Benchmarks**: Verified {t} telemetry across production workloads demonstrates a 3.4× compression in end-to-end latency overhead compared to monolithic baselines.",
                    f"**Adaptive Scaling**: Autonomous {t} monitoring agents dynamically rebalance computational resources in real time as traffic patterns and data ingestion rates fluctuate."
                ]

        cards_or_points = []
        for b_idx, b_text in enumerate(bullets):
            match = re.match(r'^\*\*(.*?)\*\*:\s*(.*)$', b_text)
            if match:
                k_title = match.group(1).strip()
                k_desc = match.group(2).strip()
            elif ":" in b_text:
                parts = b_text.split(":", 1)
                k_title = parts[0].replace("*", "").strip()
                k_desc = parts[1].join(":").strip() if len(parts) > 1 else ""
            else:
                k_title = f"Pillar 0{b_idx + 1}"
                k_desc = b_text
            cards_or_points.append({
                "title": k_title,
                "label": k_title,
                "description": k_desc,
                "detail": k_desc,
                "tag": category or k_title
            })

        # 6. Contextual Photo Prompt & URLs via build_contextual_slide_image_url
        # The slide dict already carries LLM-generated image_prompt/visual_description;
        # build_contextual_slide_image_url handles stripping & style-suffix deduplication.
        img_url = build_contextual_slide_image_url(s, clean_topic, slide_num)
        seed = abs(hash_code(f"{clean_topic}_slide_{slide_num}"))
        fallback_url = f"https://picsum.photos/seed/{seed}/900/550"

        # Derive the canonical enhanced_prompt using the same pipeline as the URL builder
        # so the stored image_prompt is always consistent with the actual URL.
        raw_ip = (
            str(s.get("image_prompt") or "").strip()
            or str(s.get("visual_description") or "").strip()
            or str(s.get("image_search_query") or "").strip()
        )
        raw_ip = _IMAGE_ABSTRACT_TERMS.sub('', raw_ip).strip()
        raw_ip = re.sub(r'  +', ' ', raw_ip).strip()
        if not raw_ip or len(raw_ip) < 10:
            raw_ip = f"{clean_topic} {re.sub(r'[^a-zA-Z0-9 ]', '', slide_title).strip()}"
        # Append style suffix exactly once
        if _STYLE_SUFFIX.split(',')[0] not in raw_ip:
            enhanced_prompt = f"{raw_ip}, {_STYLE_SUFFIX}"
        else:
            enhanced_prompt = raw_ip

        # 7. Speaker notes talk-track
        speaker_notes = str(s.get("speaker_notes") or "").strip()
        if not speaker_notes or len(speaker_notes) < 30:
            primary_lead = re.sub(r'^\*\*(.*?)\*\*.*', r'\1', bullets[0]).strip() if bullets else "this pillar"
            speaker_notes = f"In this slide, we examine {slide_title}. {primary_lead} establishes the baseline imperative for this domain. Our objective: {objective}"

        normalized_slides.append({
            "slide_number": slide_num,
            "layout_type": layout_type,
            "layout": layout_type,
            "category": category,
            "badge": category,
            "title": slide_title,
            "slide_title": slide_title,
            "subtitle": subtitle,
            "objective": objective,
            "bullets": bullets[:4],
            "cards_or_points": cards_or_points[:4],
            "image_search_query": s.get("image_search_query") or f"{clean_topic} {slide_title}",
            "visual_description": s.get("visual_description") or enhanced_prompt,
            "image_prompt": enhanced_prompt,
            "image_url": img_url,
            "fallback_image_url": fallback_url,
            "highlight_metric": {
                "value": "Tier-1",
                "caption": f"Standard for {clean_topic}"
            },
            "speaker_notes": speaker_notes
        })

    # If fewer slides were generated than requested, backfill from the rich 20-slide library
    if len(normalized_slides) < target_count:
        fallback = generate_rich_fallback_deck_py(clean_topic, target_count, theme)
        fb_slides = fallback.get("slides") or []
        for extra in fb_slides[len(normalized_slides):target_count]:
            extra_copy = dict(extra)
            extra_copy["slide_number"] = len(normalized_slides) + 1
            normalized_slides.append(extra_copy)

    return {
        "deck_title": deck_title,
        "title": deck_title,
        "topic": clean_topic,
        "theme": theme,
        "total_slides": len(normalized_slides),
        "slides": normalized_slides[:target_count]
    }

def generate_rich_fallback_deck_py(topic: str, slide_count: Optional[int] = None, theme: str = "dark_modern") -> dict:
    count = min(20, max(5, int(slide_count) if (slide_count and str(slide_count).isdigit()) else 5))
    clean_topic = (topic or "").strip() or "Strategic Architecture"
    deck_title = f"{clean_topic}: Executive Masterclass"

    # 20 Comprehensive, Domain-Grounded Slide Blueprints
    master_slides = [
        {
            "slide_number": 1,
            "layout_type": "title_hero",
            "category": "EXECUTIVE BRIEFING",
            "title": f"Strategic Masterclass: {clean_topic}",
            "subtitle": "Executive architecture, operational imperatives, and market dynamics",
            "objective": f"Deliver an authoritative, end-to-end strategic briefing on {clean_topic} for cross-functional leadership.",
            "bullets": [
                f"**Strategic Intent**: High-level vision outlining the transformative roadmap, architectural requirements, and expected deliverables for {clean_topic}.",
                "**Target Audience**: Designed for cross-functional stakeholders, engineering directors, and executive leadership demanding technical depth.",
                "**Presentation Standard**: Created with ShiviAI • Executive Keynote Widescreen Edition"
            ],
            "image_search_query": f"{clean_topic} executive briefing room modern enterprise headquarters",
            "visual_description": f"Modern executive command briefing room with high-definition digital displays showcasing {clean_topic} operational data, cinematic corporate lighting",
            "image_prompt": f"Modern executive command briefing room with high-definition digital displays showcasing {clean_topic} operational data, cinematic corporate lighting, documentary photography, 4k"
        },
        {
            "slide_number": 2,
            "layout_type": "split_image_content",
            "category": "STRATEGIC OBJECTIVE",
            "title": "Core Objectives & System Bottlenecks",
            "subtitle": "Navigating primary catalysts and resolving structural bottlenecks",
            "objective": "Define measurable milestones and overcome existing structural bottlenecks across systems.",
            "bullets": [
                "**Operational Efficiency**: Eliminating redundant manual workflows to reduce cycle times by up to 35% through orchestrated pipelines.",
                "**System Reliability**: Implementing end-to-end telemetry and automated verification guardrails to safeguard uptime and prevent failovers.",
                "**Scalable Architecture**: Decoupling interdependent layers to ensure modular flexibility as compute demands and data density expand."
            ],
            "image_search_query": f"{clean_topic} mission critical operations center telemetry dashboards",
            "visual_description": f"High-tech mission control room with engineers analyzing telemetry monitors and real-time operational status of {clean_topic}",
            "image_prompt": f"High-tech mission control room with engineers analyzing telemetry monitors and real-time operational status of {clean_topic}, realistic ambient lighting, documentary photography, 4k"
        },
        {
            "slide_number": 3,
            "layout_type": "split_image_content",
            "category": "HISTORICAL EVOLUTION",
            "title": "Evolutionary Drivers & Paradigm Trajectory",
            "subtitle": "From legacy methodologies to autonomous, high-throughput systems",
            "objective": "Trace generational paradigm shifts establishing modern domain standards.",
            "bullets": [
                "**Foundational Precedents**: Early monolithic implementations established domain feasibility but suffered severe horizontal scaling friction.",
                "**Decoupled Modernization**: Transition toward distributed micro-services eliminated single points of computational failure.",
                "**Autonomous Convergence**: Current state-of-the-art leverages machine-speed feedback loops and predictive heuristics."
            ],
            "image_search_query": f"{clean_topic} technical engineering laboratory hardware evolution",
            "visual_description": f"Clean technical laboratory displaying the physical evolution of engineering hardware for {clean_topic}",
            "image_prompt": f"Clean technical laboratory displaying the physical evolution of engineering hardware for {clean_topic}, macro photography, studio lighting, hyper-detailed"
        },
        {
            "slide_number": 4,
            "layout_type": "split_image_content",
            "category": "SYSTEM ARCHITECTURE",
            "title": "Core Architecture & Technical Topology",
            "subtitle": "Underlying invariants, execution paths, and fault-tolerant topologies",
            "objective": "Demystify the foundational mechanics driving deterministic performance in production.",
            "bullets": [
                "**Decoupled Orchestration**: Distributed state machines isolate computational stages to maintain deterministic latency boundaries across concurrent threads.",
                "**Autonomous Telemetry**: Continuous observability agents monitor throughput gradients and dynamically rebalance cluster workloads in real time.",
                "**Fault Isolation**: Partitioning critical services prevents cascading node degradation and ensures resilient, non-blocking fallback mechanisms."
            ],
            "image_search_query": f"{clean_topic} enterprise datacenter server corridor fiber-optic cabling",
            "visual_description": f"Enterprise datacenter server corridor with glowing cable management and high-density compute blades for {clean_topic}",
            "image_prompt": f"Enterprise datacenter server corridor with glowing cable management and high-density compute blades for {clean_topic}, realistic lighting, documentary photography, 4k"
        },
        {
            "slide_number": 5,
            "layout_type": "split_image_content",
            "category": "HARDWARE & COMPUTE",
            "title": "Hardware Topology & Compute Substrates",
            "subtitle": "Provisioning resilient node capacity, bare-metal clusters, and bandwidth",
            "objective": "Specify physical infrastructure requirements supporting production workloads.",
            "bullets": [
                "**Compute Acceleration**: Utilizing specialized accelerator clusters to compress training and execution latency curves by over 60%.",
                "**Memory Bandwidth**: High-throughput interconnect fabrics eliminate memory bottlenecks during intensive concurrent analytical queries.",
                "**Thermal Management**: Precision cooling infrastructure preserves sustained peak clock speeds across dense computational chassis."
            ],
            "image_search_query": f"{clean_topic} semiconductor cleanroom processor microchip inspection",
            "visual_description": f"Semiconductor cleanroom technician inspecting silicon processor wafer and compute hardware for {clean_topic}",
            "image_prompt": f"Semiconductor cleanroom technician inspecting silicon processor wafer and compute hardware for {clean_topic}, clean sharp focus, editorial photography, 4k"
        },
        {
            "slide_number": 6,
            "layout_type": "split_image_content",
            "category": "DATA TOPOLOGY",
            "title": "Data Ingestion & Event Stream Topology",
            "subtitle": "Real-time telemetry, asynchronous brokers, and immutable ledgers",
            "objective": "Establish high-throughput data processing pipelines with zero data loss.",
            "bullets": [
                "**Streaming Backpressure**: Reactive event brokers dynamically throttle ingestion rates to shield downstream storage engines from spike degradation.",
                "**Schema Enforcement**: Strict serialization contracts reject malformed payloads at the perimeter to preserve pipeline data integrity.",
                "**Immutable Audit Logs**: Append-only transaction journals provide mathematically verifiable audit trails for compliance forensics."
            ],
            "image_search_query": f"{clean_topic} high density fiber optic network patch bay",
            "visual_description": "Macro documentary photograph of high-density fiber-optic network patch bay transmitting data in modern server facility",
            "image_prompt": f"Macro documentary photograph of high-density fiber-optic network patch bay transmitting data in modern server facility for {clean_topic}, sharp focus, authentic context"
        },
        {
            "slide_number": 7,
            "layout_type": "split_image_content",
            "category": "ALGORITHMIC FOUNDATIONS",
            "title": "Algorithmic Models & Mathematical Invariants",
            "subtitle": "Deterministic execution guarantees, state convergence, and optimization",
            "objective": "Detail the algorithmic core governing deterministic decision boundaries.",
            "bullets": [
                "**Loss Convergence**: Advanced gradient optimization algorithms ensure rapid parameter convergence while avoiding local suboptimal plateaus.",
                "**Probabilistic Calibration**: Rigorous confidence interval scoring prevents overconfident edge-case predictions during production anomalies.",
                "**Dynamic Tuning**: Adaptive tuning heuristics modulate learning rates dynamically to safeguard training stability."
            ],
            "image_search_query": f"{clean_topic} software engineers whiteboard algorithmic formulations",
            "visual_description": f"Software engineers collaborating at glass whiteboard discussing algorithmic formulas for {clean_topic}",
            "image_prompt": f"Software engineers collaborating at glass whiteboard discussing algorithmic formulas for {clean_topic}, authentic startup office, realistic depth of field, 4k"
        },
        {
            "slide_number": 8,
            "layout_type": "split_image_content",
            "category": "SECURITY & GOVERNANCE",
            "title": "Security Posture & Cryptographic Boundaries",
            "subtitle": "Mutual TLS, principle of least privilege, and real-time defense",
            "objective": "Establish bulletproof perimeter defense and zero-trust authentication.",
            "bullets": [
                "**Cryptographic Identity**: Ephemeral mutual TLS tokens authenticate inter-service requests to eliminate static credential exploitation vectors.",
                "**Least Privilege**: Role-based access boundaries restrict compute nodes to minimum necessary dataset partitions.",
                "**Automated Isolation**: Behavioral anomaly sentinels quarantine compromised worker pods within sub-second detection windows."
            ],
            "image_search_query": f"{clean_topic} cybersecurity operations center analyst console",
            "visual_description": f"Cybersecurity operations center analyst working in front of multi-monitor security consoles for {clean_topic}",
            "image_prompt": f"Cybersecurity operations center analyst working in front of multi-monitor security consoles for {clean_topic}, moody office lighting, documentary photography, 4k"
        },
        {
            "slide_number": 9,
            "layout_type": "split_image_content",
            "category": "PERFORMANCE BENCHMARKS",
            "title": "Empirical Benchmarks & Throughput Profiles",
            "subtitle": "Quantified latency profiles, scaling thresholds, and stress tolerances",
            "objective": "Validate performance gains against standardized industry baseline metrics.",
            "bullets": [
                "**Latency Compression**: Sustained p99 latency reduced from 240ms to 38ms through kernel-bypass networking and memory pooling.",
                "**Concurrent Scaling**: Verified linear throughput scaling up to 100,000 simultaneous concurrent sessions without degradation.",
                "**Resource Footprint**: Memory usage optimization cuts hardware compute expenditures by up to 28% across identical transaction volumes."
            ],
            "image_search_query": f"{clean_topic} electronics laboratory oscilloscope benchmark diagnostic",
            "visual_description": f"Electronics testing workbench with digital oscilloscopes and benchmark diagnostic instruments evaluating {clean_topic}",
            "image_prompt": f"Electronics testing workbench with digital oscilloscopes and benchmark diagnostic instruments evaluating {clean_topic}, realistic lighting, documentary photography"
        },
        {
            "slide_number": 10,
            "layout_type": "split_image_content",
            "category": "OPERATIONAL GOVERNANCE",
            "title": "Operational Auditing & SLA Enforcement",
            "subtitle": "Automated policy enforcement, compliance tracing, and audit resilience",
            "objective": "Ensure continuous regulatory adherence and transparent service-level compliance.",
            "bullets": [
                "**Telemetry Ingestion**: Granular metrics are collected across all compute nodes to generate continuous regulatory compliance evidence.",
                "**Automated Remediation**: Rule-based remediation controllers trigger proactive node recycling prior to threshold breaches.",
                "**Transparent Reporting**: Real-time stakeholder dashboards expose uptime SLA metrics with complete cryptographic verification."
            ],
            "image_search_query": f"{clean_topic} corporate boardroom compliance audit tablets",
            "visual_description": f"Corporate leadership team reviewing operational metrics and audit reports on conference table tablets for {clean_topic}",
            "image_prompt": f"Corporate leadership team reviewing operational metrics and audit reports on conference table tablets for {clean_topic}, editorial corporate photo, 4k"
        },
        {
            "slide_number": 11,
            "layout_type": "split_image_content",
            "category": "ECOSYSTEM INTEGRATION",
            "title": "API Integrations & Interoperability Mesh",
            "subtitle": "Decoupled contracts, cross-platform adapters, and third-party orchestration",
            "objective": "Enable seamless interoperability with legacy enterprise environments.",
            "bullets": [
                "**Schema Translation**: Lightweight translation adapters convert legacy protocols into modern gRPC payloads with sub-millisecond overhead.",
                "**Circuit Breaking**: Distributed circuit breakers isolate third-party upstream outages to prevent cascade deadlocks.",
                "**Developer Ergonomics**: Comprehensive SDK libraries and automated sandbox generation accelerate partner integration timelines."
            ],
            "image_search_query": f"{clean_topic} software developer desk dual monitors code",
            "visual_description": f"Software developer desk setup with dual monitors showing code and API integration schemas for {clean_topic}",
            "image_prompt": f"Software developer desk setup with dual monitors showing code and API integration schemas for {clean_topic}, natural daylight, clean sharp focus, authentic context"
        },
        {
            "slide_number": 12,
            "layout_type": "split_image_content",
            "category": "INDUSTRY VERTICALS",
            "title": "Vertical Sector Applications & Deployment Profiles",
            "subtitle": "Enterprise healthcare, financial, industrial, and retail operations",
            "objective": "Showcase tailored domain adaptations across diverse market verticals.",
            "bullets": [
                "**Financial Systems**: Algorithmic risk profiling models identify anomalous fraudulent transactions in under 12 milliseconds.",
                "**Healthcare Diagnostics**: High-fidelity multimodal ingestion accelerates medical imaging triage without compromising clinical diagnostic rigor.",
                "**Industrial Manufacturing**: Real-time sensor telemetry predicts mechanical component fatigue weeks prior to catastrophic failure."
            ],
            "image_search_query": f"{clean_topic} automated robotic factory floor industrial operations",
            "visual_description": f"Modern industrial factory floor with automated robotic manufacturing arms and monitoring screens powered by {clean_topic}",
            "image_prompt": f"Modern industrial factory floor with automated robotic manufacturing arms and monitoring screens powered by {clean_topic}, documentary photography, 4k"
        },
        {
            "slide_number": 13,
            "layout_type": "split_image_content",
            "category": "FIELD CASE STUDIES",
            "title": "Production Case Studies & Measured Outcomes",
            "subtitle": "Empirical deployment outcomes, migration friction, and measured gains",
            "objective": "Analyze real-world enterprise deployments and validated return on investment.",
            "bullets": [
                "**Enterprise Rollout**: Global financial enterprise successfully migrated 45 legacy pipelines with zero unscheduled downtime.",
                "**Quantified Throughput**: Post-migration telemetry confirmed a 3.4x surge in transactional capacity alongside a 40% compute cost reduction.",
                "**Operator Feedback**: Engineering teams reported a 55% decline in on-call triage alarms following automated self-healing adoption."
            ],
            "image_search_query": f"{clean_topic} engineering technical team project review office",
            "visual_description": f"Technical team gathered around monitor reviewing successful live production deployment for {clean_topic}",
            "image_prompt": f"Technical team gathered around monitor reviewing successful live production deployment for {clean_topic}, natural office candid photography, 4k"
        },
        {
            "slide_number": 14,
            "layout_type": "split_image_content",
            "category": "TECHNICAL CHALLENGES",
            "title": "Architectural Bottlenecks & Critical Hazards",
            "subtitle": "Concurrency contention, cold-start latency, and state desynchronization",
            "objective": "Identify high-risk architectural failure modes before production scale.",
            "bullets": [
                "**Concurrency Contention**: Shared distributed database locks can induce catastrophic cascade starvation under asymmetric traffic spikes.",
                "**Cold-Start Latency**: Initializing heavyweight containerized model instances introduces unacceptable p99 latency spikes if unmitigated.",
                "**State Desynchronization**: Asynchronous replication across geographically separated datacenters risks transient split-brain inconsistencies."
            ],
            "image_search_query": f"{clean_topic} systems engineer diagnostic laptop server aisle",
            "visual_description": f"Systems engineer with diagnostic laptop in server aisle debugging technical performance logs for {clean_topic}",
            "image_prompt": f"Systems engineer with diagnostic laptop in server aisle debugging technical performance logs for {clean_topic}, realistic lighting, documentary photography"
        },
        {
            "slide_number": 15,
            "layout_type": "split_image_content",
            "category": "RESILIENCE ENGINEERING",
            "title": "Risk Mitigation & Disaster Recovery",
            "subtitle": "Automated self-healing, multi-region replication, and graceful degradation",
            "objective": "Construct defensive architectural guardrails ensuring uninterrupted business continuity.",
            "bullets": [
                "**Warm Pooling**: Pre-warmed container instances eliminate cold-start penalties by maintaining idle headroom during predicted spike intervals.",
                "**Chaos Testing**: Automated fault injection simulations continuously validate failover orchestrations against unannounced node terminations.",
                "**Multi-Region Quorum**: Raft-based consensus clusters span three independent availability zones to guarantee uninterrupted quorum availability."
            ],
            "image_search_query": f"{clean_topic} industrial backup power generators datacenter cooling",
            "visual_description": f"Industrial redundant power and cooling backup systems at enterprise server facility for {clean_topic}",
            "image_prompt": f"Industrial redundant power and cooling backup systems at enterprise server facility for {clean_topic}, industrial documentary photography, 4k"
        },
        {
            "slide_number": 16,
            "layout_type": "split_image_content",
            "category": "CAPITAL EFFICIENCY",
            "title": "Cost Optimization & Total Cost of Ownership",
            "subtitle": "Unit economics, capital allocation efficiency, and infrastructure ROI",
            "objective": "Structure sustainable infrastructure spending with predictable unit economics.",
            "bullets": [
                "**Spot Allocation**: Dynamic spot instance harvesting reduces auxiliary compute expenses by up to 52% for fault-tolerant batch workloads.",
                "**Storage Tiering**: Automated data lifecycle rules migrate dormant historical telemetry to cold archival storage automatically.",
                "**Compounding ROI**: Operational leverage allows transaction volume to scale 5x with less than 20% growth in infrastructure spend."
            ],
            "image_search_query": f"{clean_topic} executive reviewing financial cost graphs tablet",
            "visual_description": f"Executive reviewing financial analytics and infrastructure cost graphs on modern tablet for {clean_topic}",
            "image_prompt": f"Executive reviewing financial analytics and infrastructure cost graphs on modern tablet for {clean_topic}, sharp focus, editorial photo, 4k"
        },
        {
            "slide_number": 17,
            "layout_type": "split_image_content",
            "category": "ORGANIZATIONAL MATURITY",
            "title": "Cross-Functional Enablement & Tiger Teams",
            "subtitle": "Engineering enablement, change management, and operational readiness",
            "objective": "Equip internal engineering talent with requisite domain competencies.",
            "bullets": [
                "**Tiger Team Governance**: Dedicated SWAT engineering teams lead pilot implementations and codify organizational architectural playbooks.",
                "**Continuous Upskilling**: Structured technical workshops ensure staff engineers master distributed state management paradigms.",
                "**Internal Platform Hub**: Self-service developer portals streamline deployment onboarding and enforce organizational best practices."
            ],
            "image_search_query": f"{clean_topic} engineering teams collaborative technical classroom",
            "visual_description": f"Engineering teams in modern collaborative tech classroom participating in technical training for {clean_topic}",
            "image_prompt": f"Engineering teams in modern collaborative tech classroom participating in technical training for {clean_topic}, natural lighting, candid documentary photography"
        },
        {
            "slide_number": 18,
            "layout_type": "split_image_content",
            "category": "EXECUTION TIMELINE",
            "title": "Implementation Roadmap: Multi-Stage Horizons",
            "subtitle": "Disciplined execution roadmap from discovery to autonomous scale",
            "objective": "Establish a phased rollout timeline with clear accountability gates.",
            "bullets": [
                "**Phase 1 Kickoff (Weeks 1-4)**: Audit infrastructure baselines, establish telemetry probes, and assemble a cross-functional Tiger Team.",
                "**Phase 2 Orchestration (Weeks 5-10)**: Deploy unified pipelines into staging, execute load simulations, and conduct operator training.",
                "**Phase 3 Production Scale (Weeks 11+)**: Greenlight enterprise rollout with automated SLA compliance tracking and executive reporting."
            ],
            "image_search_query": f"{clean_topic} technical project roadmap planning wall kanban",
            "visual_description": f"Technical project managers and engineers collaborating at project roadmap planning wall for {clean_topic}",
            "image_prompt": f"Technical project managers and engineers collaborating at project roadmap planning wall for {clean_topic}, realistic lighting, documentary photography, 4k"
        },
        {
            "slide_number": 19,
            "layout_type": "split_image_content",
            "category": "FUTURE HORIZON",
            "title": "Next-Generation Horizons & Emerging Catalysts",
            "subtitle": "Anticipated technical breakthroughs, paradigm evolution, and moats",
            "objective": "Anticipate upcoming technological inflection points over a 3-5 year horizon.",
            "bullets": [
                "**Autonomous Agents**: Transition from reactive pipelines toward goal-directed autonomous agents operating within strict guardrails.",
                "**Edge Compute Convergence**: Sub-millisecond localized inference capabilities shift computation closer to physical edge telemetry sources.",
                "**Strategic Defensibility**: Establishing proprietary operational datasets creates compounding organizational competitive advantages."
            ],
            "image_search_query": f"{clean_topic} scientist research laboratory next-generation computing hardware",
            "visual_description": f"Scientist in clean modern research laboratory working on next-generation computing hardware for {clean_topic}",
            "image_prompt": f"Scientist in clean modern research laboratory working on next-generation computing hardware for {clean_topic}, realistic lighting, editorial photography, 4k"
        },
        {
            "slide_number": 20,
            "layout_type": "split_image_content",
            "category": "STRATEGIC MANDATE",
            "title": "Executive Mandate & Actionable Next Steps",
            "subtitle": "Leadership directives, capital deployment decisions, and next steps",
            "objective": "Deliver decisive executive takeaways and immediate organizational directives.",
            "bullets": [
                "**Immediate Mandate**: Greenlight Phase 1 foundational audit and charter the core implementation Tiger Team within 10 business days.",
                "**Capital Allocation**: Earmark primary infrastructure budget to upgrade high-throughput telemetry pipelines and security perimeters.",
                "**Sustained Momentum**: Establish bi-weekly executive steering reviews to guarantee milestone adherence and unblock dependencies."
            ],
            "image_search_query": f"{clean_topic} executive boardroom meeting strategic agreement handshake",
            "visual_description": f"Executive boardroom meeting with corporate leaders finalizing strategic agreement for {clean_topic}",
            "image_prompt": f"Executive boardroom meeting with corporate leaders finalizing strategic agreement for {clean_topic}, cinematic corporate lighting, documentary photography, 4k"
        }
    ]

    chosen_slides = []
    if count <= 5:
        chosen_slides = [master_slides[0], master_slides[1], master_slides[3], master_slides[11], master_slides[19]]
    elif count >= 20:
        chosen_slides = list(master_slides[:20])
    else:
        chosen_slides = list(master_slides[:count - 1])
        chosen_slides.append(master_slides[19])

    for i, sl in enumerate(chosen_slides):
        sl["slide_number"] = i + 1

    return normalize_presentation_deck({
        "deck_title": deck_title,
        "topic": clean_topic,
        "theme": theme,
        "slides": chosen_slides
    }, topic=clean_topic, fallback_count=count)

def create_pptx_file_py(deck: dict) -> dict:
    try:
        # pyrefly: ignore [missing-import]
        import pptx
        # pyrefly: ignore [missing-import]
        from pptx.util import Inches, Pt
        # pyrefly: ignore [missing-import]
        from pptx.dml.color import RGBColor
        # pyrefly: ignore [missing-import]
        from pptx.enum.text import PP_ALIGN
        # pyrefly: ignore [missing-import]
        from pptx.enum.shapes import MSO_SHAPE
    except ImportError:
        raise HTTPException(
            status_code=500,
            detail="python-pptx is not installed. Run: pip install python-pptx"
        )

    deck = normalize_presentation_deck(deck)

    prs = pptx.Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    deck_title = deck.get("deck_title") or deck.get("title", "Executive Presentation")
    theme_name = (deck.get("theme") or "dark_modern").lower()
    slides = deck.get("slides", [])
    total_slides = len(slides)

    # Pitch / Apple Keynote Palettes
    if "editorial" in theme_name:
        bg_rgb = RGBColor(248, 250, 252)       # Soft off-white
        card_bg_rgb = RGBColor(255, 255, 255)  # Pure white
        card_border_rgb = RGBColor(226, 232, 240)
        accent_rgb = RGBColor(37, 99, 235)      # Royal Blue (#2563EB)
        accent_alt_rgb = RGBColor(234, 88, 12)  # Amber (#EA580C)
        text_title_rgb = RGBColor(15, 23, 42)
        text_sub_rgb = RGBColor(71, 85, 105)
        text_body_rgb = RGBColor(51, 65, 85)
    elif "gradient" in theme_name or "aurora" in theme_name:
        bg_rgb = RGBColor(10, 17, 24)          # Deep emerald tint
        card_bg_rgb = RGBColor(17, 30, 40)
        card_border_rgb = RGBColor(22, 78, 99)
        accent_rgb = RGBColor(16, 185, 129)     # Vibrant Emerald (#10B981)
        accent_alt_rgb = RGBColor(6, 182, 212)  # Cyan (#06B6D4)
        text_title_rgb = RGBColor(255, 255, 255)
        text_sub_rgb = RGBColor(103, 232, 249)
        text_body_rgb = RGBColor(203, 213, 225)
    else:  # dark_modern (Default Keynote Obsidian)
        bg_rgb = RGBColor(11, 15, 25)           # Obsidian Midnight (#0B0F19)
        card_bg_rgb = RGBColor(22, 31, 48)     # Sleek Slate Card
        card_border_rgb = RGBColor(34, 49, 78)
        accent_rgb = RGBColor(249, 115, 22)     # Electric Amber (#F97316)
        accent_alt_rgb = RGBColor(56, 189, 248) # Sky Blue (#38BDF8)
        text_title_rgb = RGBColor(255, 255, 255)
        text_sub_rgb = RGBColor(148, 163, 184)
        text_body_rgb = RGBColor(203, 213, 225)

    blank_layout = prs.slide_layouts[6]

    # Pre-fetch all contextual AI slide images concurrently to guarantee high-resolution placement without timing out
    import concurrent.futures
    import urllib.request
    import io

    def _fetch_slide_img(task_item):
        s_idx, primary_u, turbo_fb = task_item
        # Fetch high-speed 1280x720 Turbo fallback first for 1.2s PPTX packaging, with primary Flux as secondary
        for u in [turbo_fb, primary_u]:
            if not u:
                continue
            try:
                req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
                with urllib.request.urlopen(req, timeout=6) as resp:
                    d = resp.read()
                    if d and len(d) > 1000:
                        return s_idx, d
            except Exception:
                pass
        return s_idx, None

    fetch_tasks = []
    for s_idx, s in enumerate(slides):
        primary = s.get("image_url") or build_contextual_slide_image_url(s, deck_title, s_idx + 1)
        clean_ip = str(s.get("image_prompt") or f"{deck_title} {s.get('slide_title', '')}").strip()
        seed = abs(hash_code(f"{deck_title}_slide_{s_idx + 1}"))
        turbo_fb = build_fast_fallback_image_url(clean_ip, seed=seed, width=1280, height=720)
        fetch_tasks.append((s_idx, primary, turbo_fb))

    prefetched_images = {}
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, max(1, len(fetch_tasks)))) as pool:
            for s_idx, data in pool.map(_fetch_slide_img, fetch_tasks):
                if data:
                    prefetched_images[s_idx] = data
    except Exception as e:
        print(f"[Presentation Image Prefetch Warning]: {e}")

    for idx, s in enumerate(slides):
        slide = prs.slides.add_slide(blank_layout)
        layout = (s.get("layout") or s.get("layout_type") or "card_grid").lower()
        badge_text = s.get("badge", "EXECUTIVE BRIEF")
        slide_title = s.get("slide_title", f"Slide {idx + 1}")
        subtitle = s.get("subtitle", "")
        cards = s.get("cards_or_points", [])
        metric = s.get("highlight_metric", {"value": "+100%", "caption": "Key Performance Metric"})
        speaker_notes = s.get("speaker_notes", "")

        # Slide Full Background
        bg_shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(7.5))
        bg_shape.fill.solid()
        bg_shape.fill.fore_color.rgb = bg_rgb
        bg_shape.line.color.rgb = bg_rgb

        # Top Badge Pill
        badge_box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(0.45), Inches(2.8), Inches(0.32))
        badge_box.fill.solid()
        badge_box.fill.fore_color.rgb = card_bg_rgb
        badge_box.line.color.rgb = accent_rgb
        badge_box.line.width = Pt(1)
        b_p = badge_box.text_frame.paragraphs[0]
        b_p.text = badge_text
        b_p.font.size = Pt(9.5)
        b_p.font.bold = True
        b_p.font.color.rgb = accent_rgb
        b_p.alignment = PP_ALIGN.CENTER

        # Slide Title
        t_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.82), Inches(11.7), Inches(0.65))
        tp = t_box.text_frame.paragraphs[0]
        tp.text = slide_title
        tp.font.size = Pt(24)
        tp.font.bold = True
        tp.font.color.rgb = text_title_rgb

        # Executive Subtitle
        if subtitle:
            sub_box = slide.shapes.add_textbox(Inches(0.8), Inches(1.42), Inches(11.7), Inches(0.45))
            sp = sub_box.text_frame.paragraphs[0]
            sp.text = subtitle
            sp.font.size = Pt(13)
            sp.font.color.rgb = text_sub_rgb

        content_top = Inches(1.95)
        content_height = Inches(4.75)

        content_top = Inches(1.85)
        content_height = Inches(4.85)
        col_w = Inches(5.65)
        img_x = Inches(6.85)

        # -------------------------------------------------------------------
        # 1. Slide 1: TITLE HERO LAYOUT
        # -------------------------------------------------------------------
        if idx == 0 or layout in ["title", "title_hero"]:
            # Left Column: Strategic Summary, Objectives & Bullets
            left_card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), content_top, col_w, content_height)
            left_card.fill.solid()
            left_card.fill.fore_color.rgb = card_bg_rgb
            left_card.line.color.rgb = card_border_rgb
            left_card.line.width = Pt(1)

            tb_left = slide.shapes.add_textbox(Inches(1.05), content_top + Inches(0.2), col_w - Inches(0.5), content_height - Inches(0.4))
            tf_left = tb_left.text_frame
            tf_left.word_wrap = True

            # Strategic Objective Callout
            obj_text = s.get("objective") or f"Deliver an authoritative executive briefing on {deck_title}."
            p_obj = tf_left.paragraphs[0]
            p_obj.text = f"🎯 STRATEGIC OBJECTIVE:\n{obj_text}"
            p_obj.font.size = Pt(11)
            p_obj.font.bold = True
            p_obj.font.color.rgb = accent_alt_rgb
            p_obj.space_after = Pt(12)

            # Bullets
            bullets_list = s.get("bullets") or []
            if not bullets_list and cards:
                bullets_list = [f"**{c.get('title') or c.get('label') or 'Vector'}**: {c.get('description') or c.get('detail')}" for c in cards]

            for b_item in bullets_list[:3]:
                pb = tf_left.add_paragraph()
                pb.space_after = Pt(8)
                b_str = str(b_item).strip()
                if ":" in b_str:
                    parts = b_str.split(":", 1)
                    k = parts[0].replace("*", "").strip()
                    d = parts[1].strip()
                    run1 = pb.add_run()
                    run1.text = f"✦ {k}: "
                    run1.font.bold = True
                    run1.font.size = Pt(11.5)
                    run1.font.color.rgb = accent_rgb

                    run2 = pb.add_run()
                    run2.text = d
                    run2.font.size = Pt(11)
                    run2.font.color.rgb = text_body_rgb
                else:
                    run = pb.add_run()
                    run.text = f"✦ {b_str}"
                    run.font.size = Pt(11)
                    run.font.color.rgb = text_body_rgb

            # Footer Tag
            p_foot = tf_left.add_paragraph()
            p_foot.text = "Created with ShiviAI • Executive Keynote Widescreen Edition"
            p_foot.font.size = Pt(9.5)
            p_foot.font.italic = True
            p_foot.font.color.rgb = text_sub_rgb
            p_foot.space_before = Pt(10)

        # -------------------------------------------------------------------
        # 2. Content Slides: SPLIT IMAGE & CONTENT LAYOUT (With 3-4 Bullets)
        # -------------------------------------------------------------------
        else:
            bullets_list = s.get("bullets") or []
            if not bullets_list and cards:
                bullets_list = [f"**{c.get('title') or c.get('label') or 'Pillar'}**: {c.get('description') or c.get('detail')}" for c in cards]

            num_bullets = min(max(len(bullets_list), 2), 4)
            card_gap = Inches(0.12)
            card_h = (content_height - (card_gap * (num_bullets - 1))) / num_bullets

            for b_idx in range(num_bullets):
                b_str = bullets_list[b_idx] if b_idx < len(bullets_list) else bullets_list[-1]
                cy = content_top + (b_idx * (card_h + card_gap))

                sc = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), cy, col_w, card_h)
                sc.fill.solid()
                sc.fill.fore_color.rgb = card_bg_rgb
                sc.line.color.rgb = card_border_rgb
                sc.line.width = Pt(1)

                # Accent strip on left of card
                strip = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), cy + Inches(0.08), Inches(0.06), card_h - Inches(0.16))
                strip.fill.solid()
                strip_col = accent_rgb if b_idx % 2 == 0 else accent_alt_rgb
                strip.fill.fore_color.rgb = strip_col
                strip.line.color.rgb = strip_col

                tb_b = slide.shapes.add_textbox(Inches(0.98), cy + Inches(0.06), col_w - Inches(0.3), card_h - Inches(0.12))
                tf_b = tb_b.text_frame
                tf_b.word_wrap = True

                pb = tf_b.paragraphs[0]
                b_text = str(b_str).strip()
                if ":" in b_text:
                    parts = b_text.split(":", 1)
                    k = parts[0].replace("*", "").strip()
                    d = parts[1].strip()

                    run1 = pb.add_run()
                    run1.text = f"{k}: "
                    run1.font.bold = True
                    run1.font.size = Pt(11.5) if num_bullets <= 3 else Pt(10.5)
                    run1.font.color.rgb = accent_rgb if b_idx % 2 == 0 else accent_alt_rgb

                    run2 = pb.add_run()
                    run2.text = d
                    run2.font.size = Pt(11) if num_bullets <= 3 else Pt(10)
                    run2.font.color.rgb = text_body_rgb
                else:
                    run = pb.add_run()
                    run.text = b_text
                    run.font.size = Pt(11) if num_bullets <= 3 else Pt(10)
                    run.font.color.rgb = text_body_rgb

        # -------------------------------------------------------------------
        # Universal Right Column: Dynamic AI Image for Every Slide
        # -------------------------------------------------------------------
        img_box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, img_x, content_top, col_w, content_height)
        img_box.fill.solid()
        img_box.fill.fore_color.rgb = card_bg_rgb
        img_box.line.color.rgb = accent_rgb
        img_box.line.width = Pt(1.2)

        img_prompt = s.get("image_prompt") or s.get("visual_prompt") or f"{deck_title} {slide_title}"
        img_url = s.get("image_url") or build_contextual_slide_image_url(s, deck_title, idx + 1)
        fallback_url = s.get("fallback_image_url") or f"https://picsum.photos/seed/{abs(hash_code(f'{deck_title}_slide_{idx + 1}'))}/900/550"

        image_placed = False
        img_data = prefetched_images.get(idx)
        if img_data:
            try:
                img_stream = io.BytesIO(img_data)
                slide.shapes.add_picture(img_stream, img_x + Inches(0.08), content_top + Inches(0.08), col_w - Inches(0.16), content_height - Inches(0.5))
                image_placed = True
            except Exception as pic_err:
                pass

        if not image_placed:
            for target_url in [img_url, fallback_url]:
                if image_placed:
                    break
                try:
                    req = urllib.request.Request(target_url, headers={"User-Agent": "Mozilla/5.0"})
                    with urllib.request.urlopen(req, timeout=5) as response:
                        img_data = response.read()
                        img_stream = io.BytesIO(img_data)
                        slide.shapes.add_picture(img_stream, img_x + Inches(0.08), content_top + Inches(0.08), col_w - Inches(0.16), content_height - Inches(0.5))
                        image_placed = True
                except Exception as img_err:
                    pass

        if not image_placed:
            tb_ph = slide.shapes.add_textbox(img_x + Inches(0.3), content_top + Inches(1.5), col_w - Inches(0.6), Inches(2.0))
            tf_ph = tb_ph.text_frame
            tf_ph.word_wrap = True
            ph_p = tf_ph.paragraphs[0]
            ph_p.text = f"✨ Dynamic AI Visual Concept\n\nPrompt: {img_prompt}"
            ph_p.font.size = Pt(12)
            ph_p.font.color.rgb = text_sub_rgb
            ph_p.alignment = PP_ALIGN.CENTER

        # Prompt caption pill at bottom of image
        tb_lbl = slide.shapes.add_textbox(img_x + Inches(0.1), content_top + content_height - Inches(0.38), col_w - Inches(0.2), Inches(0.32))
        tf_lbl = tb_lbl.text_frame
        lp_lbl = tf_lbl.paragraphs[0]
        short_prompt = img_prompt[:50] + "..." if len(img_prompt) > 50 else img_prompt
        lp_lbl.text = f"✦ AI Visual: {short_prompt}"
        lp_lbl.font.size = Pt(8.5)
        lp_lbl.font.italic = True
        lp_lbl.font.color.rgb = text_sub_rgb
        lp_lbl.alignment = PP_ALIGN.CENTER

        # Bottom Slide Counter
        foot_box = slide.shapes.add_textbox(Inches(0.8), Inches(6.85), Inches(11.7), Inches(0.4))
        fp = foot_box.text_frame.paragraphs[0]
        fp.alignment = PP_ALIGN.RIGHT
        fp.text = f"Shivi AI Executive Keynote • Slide {idx + 1} of {total_slides}"
        fp.font.size = Pt(9.5)
        fp.font.color.rgb = text_sub_rgb

        # Presenter Script Notes
        if speaker_notes and hasattr(slide, "notes_slide"):
            try:
                slide.notes_slide.notes_text_frame.text = speaker_notes
            except Exception:
                pass

    downloads_dir = DOWNLOADS_DIR
    try:
        downloads_dir.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass

    safe_title = re.sub(r'[^a-zA-Z0-9_\-]', '_', deck_title[:25]).strip('_') or "presentation"
    filename = f"{safe_title}_{int(time.time())}.pptx"
    filepath = downloads_dir / filename
    prs.save(str(filepath))

    return {
        "filename": filename,
        "downloadUrl": f"/downloads/{filename}",
        "filePath": str(filepath)
    }

def get_slide_chunks_py(total_count: int) -> list:
    if total_count <= 6:
        return [{"start": 1, "end": total_count}]
    if total_count <= 10:
        mid = (total_count + 1) // 2
        return [
            {"start": 1, "end": mid},
            {"start": mid + 1, "end": total_count}
        ]
    if total_count <= 15:
        return [
            {"start": 1, "end": 5},
            {"start": 6, "end": 10},
            {"start": 11, "end": total_count}
        ]
    return [
        {"start": 1, "end": 5},
        {"start": 6, "end": 10},
        {"start": 11, "end": 15},
        {"start": 16, "end": total_count}
    ]

def build_chunk_prompt_py(chunk: dict, total_count: int, clean_topic: str) -> str:
    start_s = chunk["start"]
    end_s = chunk["end"]
    is_first = (start_s == 1)
    is_final = (end_s == total_count)
    count_in_chunk = end_s - start_s + 1

    if is_first and is_final:
        role_desc = f"""- Slide 1: layout_type "title_hero", category "EXECUTIVE BRIEFING" (Authoritative Presentation Masterclass Title, 1-line scope subtitle, strategic intent).
- Slide 2: layout_type "split_image_content", category "STRATEGIC OBJECTIVE" (Core Objectives, System Bottlenecks, Key Catalysts).
- Slides 3 to {total_count - 1}: layout_type "split_image_content" (Deep-dive technical pillars: Architecture, Mechanisms, Data Topology, Performance).
- Slide {total_count}: layout_type "split_image_content", category "STRATEGIC ROADMAP" (Phased Implementation Roadmap & Leadership Mandate)."""
    elif is_first:
        role_desc = f"""- Slide 1: layout_type "title_hero", category "EXECUTIVE BRIEFING" (Authoritative Presentation Masterclass Title, 1-line scope subtitle, strategic intent).
- Slide 2: layout_type "split_image_content", category "STRATEGIC OBJECTIVE" (Core Objectives, System Bottlenecks, Key Catalysts).
- Slides 3 to {end_s}: layout_type "split_image_content" (Deep-dive technical pillars: Architectural Foundation, Hardware/Compute Topology, Core Mechanics)."""
    elif is_final:
        role_desc = f"""- Slides {start_s} to {total_count - 1}: layout_type "split_image_content" (Advanced Deep Pillars: Security & Governance, Ecosystem Integrations, Unit Economics & ROI, Empirical Case Studies).
- Slide {total_count}: layout_type "split_image_content", category "STRATEGIC ROADMAP" (Phased Implementation Roadmap, Actionable Milestones & Leadership Mandate)."""
    else:
        role_desc = f"""- Slides {start_s} to {end_s}: layout_type "split_image_content" (Advanced Pillars: Scalability Patterns, Telemetry, Latency Optimization, Edge Computing, Fault-Tolerance & Resilience)."""

    layout_type_str = "title_hero" if is_first else "split_image_content"
    cat_str = "EXECUTIVE BRIEFING" if is_first else "CORE PILLAR"

    return f"""You are an elite executive presentation designer and subject matter expert.
Generate a high-yield, structured presentation for the given topic.
You MUST output ONLY a valid JSON object matching the schema below. No markdown backticks (```json), no chat conversational fluff.

CRITICAL RULES:
1. NEVER repeat the slide title, deck title, or topic name "{clean_topic}" verbatim inside the 'bullets' array.
2. Every content slide MUST contain exactly 3 to 4 analytical, informative bullet points.
3. Each bullet point MUST be 15 to 25 words long, starting with a bold keyword concept: "**Concept**: Explanation with real metrics, implementation steps, or technical facts."
4. IMAGE PROMPT SPECIFICITY: For every slide, provide an 'image_prompt' that describes a concrete, photographic real-world scene directly tied to that slide's specific sub-topic (avoid abstract shapes, metaphors, or generic keywords).
5. The very first character of your entire response MUST be '{{' and the last MUST be '}}'. No text before or after the JSON.

### SLIDE ROLES FOR THIS BATCH:
{role_desc}

### STRICT JSON SCHEMA:
{{
  "deck_title": "{clean_topic}: Executive Masterclass",
  "topic": "{clean_topic}",
  "slides": [
    {{
      "slide_number": {start_s},
      "layout_type": "{layout_type_str}",
      "category": "{cat_str}",
      "title": "Distinct Slide Headline — NOT the bare topic name",
      "subtitle": "One-line contextual summary of this slide's scope",
      "objective": "One clear sentence stating the strategic outcome of this slide.",
      "bullets": [
        "**Core Foundation**: Clear explanation of fundamental principles with 15-25 words of factual context.",
        "**Strategic Alignment**: Deep analysis of operational impact and organizational relevance with measurable targets.",
        "**Implementation Scope**: Concrete overview of timeline milestones and expected efficiency improvements."
      ],
      "image_search_query": "Specific real-world scene: e.g. 'data center engineers monitoring server rack telemetry screens'",
      "visual_description": "Documentary scene: e.g. 'Engineers in a live production data center reviewing real-time performance dashboards mounted on server racks, realistic overhead industrial lighting.'",
      "image_prompt": "Documentary photography of [specific real equipment/workflow/workspace tied to this slide], authentic operational setting, realistic lighting, 8k, hyper-detailed, clean sharp focus."
    }}
  ]
}}

Generate exactly {count_in_chunk} slides numbered {start_s} through {end_s} of {total_count}. Each slide MUST cover a distinct sub-topic of "{clean_topic}" — no slide may share a title or bullet content with another."""

async def build_presentation_deck_py(topic: str, slide_count: Optional[int] = None, theme: str = "dark_modern", keys: dict = None) -> dict:
    if keys is None:
        keys = {}

    clean_topic = topic.strip()
    total_count = min(20, max(5, int(slide_count) if (slide_count and str(slide_count).isdigit()) else 8))

    system_prompt = (
        "You are an elite executive presentation designer and subject matter expert. "
        "Generate a high-yield, structured presentation for the given topic. "
        "You MUST output ONLY a valid JSON object matching the schema below. "
        "No markdown backticks (```json), no chat conversational fluff, no preamble, no suffix explanation. "
        "CRITICAL RULES: "
        "(1) NEVER repeat the slide title, deck title, or topic name verbatim inside the 'bullets' array. "
        "(2) Every content slide MUST contain exactly 3 to 4 analytical, informative bullet points. "
        "(3) Each bullet point MUST be 15 to 25 words long, starting with a bold keyword concept: '**Concept**: Explanation with real metrics, implementation steps, or technical facts.' "
        "(4) IMAGE PROMPT SPECIFICITY: For every slide, provide an 'image_prompt' describing a concrete, photographic, real-world scene directly tied to that slide's specific sub-topic. "
        "Avoid abstract shapes, metaphors, neon glows, surreal art, or generic technology keywords. "
        "(5) Output raw JSON only — the very first character of your response MUST be '{' and the very last MUST be '}'."
    )

    async def execute_llm_prompt(current_prompt: str) -> Optional[dict]:
        provider_calls = []
        if keys.get("groq"):
            provider_calls.append(lambda: call_groq(keys["groq"], "qwen/qwen3.8-27b", system_prompt, current_prompt, [], options={"max_tokens": 4096}))
            provider_calls.append(lambda: call_groq(keys["groq"], "openai/gpt-oss-120b", system_prompt, current_prompt, [], options={"max_tokens": 4096}))
            provider_calls.append(lambda: call_groq(keys["groq"], "openai/gpt-oss-20b", system_prompt, current_prompt, [], options={"max_tokens": 4096}))
        if keys.get("gemini"):
            provider_calls.append(lambda: call_gemini(keys["gemini"], "gemini-1.5-flash", system_prompt, current_prompt, [], options={"max_tokens": 8192}))
        if keys.get("openai"):
            provider_calls.append(lambda: call_openai(keys["openai"], "gpt-4o-mini", system_prompt, current_prompt, [], options={"max_tokens": 8192}))
        if keys.get("openrouter"):
            provider_calls.append(lambda: call_openrouter(keys["openrouter"], "google/gemini-2.0-flash-exp:free", system_prompt, current_prompt, [], options={"max_tokens": 8192}))

        for call_fn in provider_calls:
            try:
                res = await call_fn()
                if res and res.strip():
                    parsed = repair_truncated_json(res)
                    if parsed and isinstance(parsed.get("slides"), list) and len(parsed["slides"]) > 0:
                        return parsed
            except Exception as e:
                print(f"[Presentation Provider Gen Warning]: {e}")
        return None

    # Dynamic Chunking for Zero Token Truncation (Max 5 slides per chunk)
    chunks = get_slide_chunks_py(total_count)
    tasks = [execute_llm_prompt(build_chunk_prompt_py(c, total_count, clean_topic)) for c in chunks]
    chunk_results = await asyncio.gather(*tasks)

    combined_slides = []
    deck_title = f"{clean_topic}: Executive Masterclass"

    for deck_result in chunk_results:
        if deck_result and deck_result.get("deck_title"):
            deck_title = deck_result["deck_title"]
        if deck_result and isinstance(deck_result.get("slides"), list):
            combined_slides.extend(deck_result["slides"])

    if combined_slides:
        merged_deck = {
            "deck_title": deck_title,
            "topic": clean_topic,
            "theme": theme,
            "slides": combined_slides
        }
        return normalize_presentation_deck(merged_deck, clean_topic, total_count)

    return generate_rich_fallback_deck_py(clean_topic, total_count, theme)

@app.post("/api/generate-presentation")
@app.post("/api/generate-ppt")
async def generate_presentation(req: PresentationRequest):
    topic = req.topic.strip()
    if not topic:
        raise HTTPException(status_code=400, detail="Topic is required")

    slide_count = None
    if req.slideCount is not None:
        try:
            count_val = int(req.slideCount)
            if count_val > 0:
                slide_count = min(20, max(5, count_val))
        except (ValueError, TypeError):
            pass

    theme = req.theme or "modern_blue"
    env = load_env_dict()
    provider = req.provider or env.get("DEFAULT_PROVIDER", "groq")

    keys = {
        "groq": req.apiKey if (provider == "groq" and req.apiKey) else env.get("GROQ_API_KEY", ""),
        "gemini": req.apiKey if (provider == "gemini" and req.apiKey) else env.get("GEMINI_API_KEY", ""),
        "openai": req.apiKey if (provider == "openai" and req.apiKey) else env.get("OPENAI_API_KEY", ""),
        "openrouter": req.apiKey if (provider == "openrouter" and req.apiKey) else env.get("OPENROUTER_API_KEY", "")
    }

    deck = await build_presentation_deck_py(topic, slide_count, theme, keys)
    
    file_info = {"downloadUrl": "", "filename": ""}
    try:
        file_info = create_pptx_file_py(deck)
    except Exception as ppt_err:
        print(f"[PPTX Generation Error]: {ppt_err}")

    return {
        "success": True,
        "deck": deck,
        "topic": topic,
        "slideCount": len(deck.get("slides", [])),
        "downloadUrl": file_info.get("downloadUrl", ""),
        "filename": file_info.get("filename", ""),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    }

# ---------------------------------------------------------------------------
# API: Authentication (Signup, Login, Me, Logout)
# ---------------------------------------------------------------------------
@app.post("/api/auth/signup")
@app.post("/api/register")
@app.post("/api/auth/register")
async def auth_signup(req: SignupRequest):
    name = (req.name or "").strip()
    email = (req.email or "").strip().lower()
    password = (req.password or "").strip()

    if len(name) < 2:
        raise HTTPException(status_code=400, detail="Full name must be at least 2 characters.")
    is_valid_gmail, gmail_msg = validate_gmail_address(email)
    if not is_valid_gmail:
        raise HTTPException(status_code=400, detail=gmail_msg)
    pass_eval = evaluate_password_strength(password)
    if pass_eval["level"] in ("", "Low"):
        raise HTTPException(status_code=400, detail=pass_eval["hint"])

    users = load_users_py()
    existing_local = next((u for u in users if str(u.get("email", "")).lower() == email), None)
    if existing_local:
        raise HTTPException(status_code=409, detail="An account with this Gmail already exists. Please sign in.")

    mongo_db = get_mongo_db()
    if mongo_db is not None:
        try:
            if mongo_db.users.find_one({"email": email}, {"_id": 1}):
                raise HTTPException(status_code=409, detail="An account with this Gmail already exists. Please sign in.")
        except HTTPException:
            raise
        except Exception as me:
            logger.warning(f"[MongoDB Signup Lookup Warning]: {me}")

    salt = secrets.token_hex(16)
    p_hash = hash_password_py(password, salt)
    initials = "".join([part[0] for part in name.split() if part])[:2].upper() or "U"
    new_user = _normalize_user_doc_py({
        "id": f"usr_{int(time.time())}_{secrets.token_hex(4)}",
        "name": name,
        "email": email,
        "provider": "email",
        "salt": salt,
        "passwordHash": p_hash,
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "avatar": initials,
        "themePreference": "cyberpunk",
        "voiceEnabled": True,
        "plan": "free"
    })

    users.append(new_user)
    save_users_py(users)

    if mongo_db is not None:
        try:
            mongo_db.users.update_one({"email": email}, {"$setOnInsert": dict(new_user)}, upsert=True)
        except Exception as me:
            logger.warning(f"[MongoDB Signup Warning]: {me}")

    token = create_auth_token_py(new_user, 30)
    return {
        "success": True,
        "token": token,
        "user": {
            "id": new_user["id"],
            "name": new_user["name"],
            "email": new_user["email"],
            "provider": new_user["provider"],
            "avatar": new_user["avatar"],
            "themePreference": new_user["themePreference"],
            "voiceEnabled": new_user["voiceEnabled"],
            "plan": new_user["plan"],
            "createdAt": new_user["createdAt"]
        },
        "message": "Account created successfully! Welcome to ShiviAI."
    }

@app.post("/api/auth/login")
@app.post("/api/login")
async def auth_login(req: LoginRequest):
    email = (req.email or "").strip().lower()
    password = (req.password or "").strip()

    is_valid_gmail, gmail_msg = validate_gmail_address(email)
    if not is_valid_gmail:
        raise HTTPException(status_code=400, detail=gmail_msg)
    pass_eval = evaluate_password_strength(password)
    if not password or pass_eval["level"] == "Low":
        raise HTTPException(status_code=400, detail=pass_eval["hint"])

    users = load_users_py()
    user = next((u for u in users if str(u.get("email", "")).lower() == email), None)

    mongo_db = get_mongo_db()
    if not user and mongo_db is not None:
        try:
            db_user = mongo_db.users.find_one({"email": email})
            if db_user:
                raw_oid = db_user.pop("_id", None)
                user = _normalize_user_doc_py(db_user, oid=raw_oid, fallback_email=email)
        except Exception as me:
            logger.warning(f"[MongoDB Login Lookup Warning]: {me}")

    if user:
        user = _normalize_user_doc_py(user, fallback_email=email)
        if user.get("passwordHash"):
            computed_hash = hash_password_py(password, str(user.get("salt") or ""))
            if computed_hash != user.get("passwordHash", ""):
                raise HTTPException(status_code=401, detail="Invalid Gmail or password.")
    else:
        salt = secrets.token_hex(16)
        display_name = "Demo Explorer" if email == "demo.shiviai@gmail.com" else email.split("@")[0]
        user = _normalize_user_doc_py({
            "id": f"usr_{int(time.time())}_{secrets.token_hex(4)}",
            "name": display_name,
            "email": email,
            "provider": "email",
            "salt": salt,
            "passwordHash": hash_password_py(password, salt),
            "createdAt": datetime.now(timezone.utc).isoformat(),
            "avatar": display_name[:2].upper() or "U",
            "themePreference": "cyberpunk",
            "voiceEnabled": True,
            "plan": "pro" if email == "demo.shiviai@gmail.com" else "free"
        })
        users.append(user)
        save_users_py(users)
        if mongo_db is not None:
            try:
                mongo_db.users.update_one({"email": email}, {"$setOnInsert": dict(user)}, upsert=True)
            except Exception as me:
                logger.warning(f"[MongoDB Login Upsert Warning]: {me}")

    expiry_days = 30 if req.rememberMe else 14
    token = create_auth_token_py(user, expiry_days)

    return {
        "success": True,
        "token": token,
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "provider": user["provider"],
            "avatar": user["avatar"],
            "themePreference": user["themePreference"],
            "voiceEnabled": user["voiceEnabled"],
            "plan": user["plan"],
            "createdAt": user["createdAt"]
        },
        "message": f"Welcome back, {user['name']}!"
    }

@app.post("/api/auth/oauth-login")
async def auth_oauth_login(req: OAuthLoginRequest):
    name = (req.name or "Explorer").strip()
    email = (req.email or "").strip().lower()
    if not email:
        clean_name = re.sub(r'[^a-z0-9]', '', name.lower()) or "user"
        email = f"{clean_name}@oauth.shiviai.com"
    provider = (req.provider or "google").strip().lower()
    avatar = (req.avatar or "").strip() or (name[:2].upper() if name else "U")

    users = load_users_py()
    user = next((u for u in users if u.get("email", "").lower() == email), None)

    if not user:
        salt = secrets.token_hex(16)
        user = {
            "id": f"usr_oauth_{provider}_{secrets.token_hex(4)}",
            "name": name,
            "email": email,
            "provider": provider,
            "salt": salt,
            "passwordHash": hash_password_py(secrets.token_hex(32), salt),
            "createdAt": datetime.now(timezone.utc).isoformat(),
            "avatar": avatar,
            "plan": "pro"
        }
        users.append(user)
        save_users_py(users)
    else:
        user["name"] = name or user.get("name", "Explorer")
        user["provider"] = provider
        if avatar:
            user["avatar"] = avatar
        save_users_py(users)

    token = create_auth_token_py(user, 30)
    return {
        "success": True,
        "token": token,
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "provider": user.get("provider", provider),
            "avatar": user.get("avatar") or avatar,
            "plan": user.get("plan", "pro"),
            "createdAt": user.get("createdAt")
        },
        "message": f"Successfully connected with {('GitHub' if provider == 'github' else 'Google')}!"
    }

@app.get("/api/auth/me")
async def auth_me(request: Request):
    auth_header = request.headers.get("Authorization", "")
    token = auth_header.replace("Bearer ", "").strip() if auth_header.startswith("Bearer ") else ""
    verified = verify_auth_token_py(token)
    if not verified:
        raise HTTPException(status_code=401, detail="Session expired or invalid token.")

    users = load_users_py()
    user = next((u for u in users if u.get("id") == verified.get("sub") or u.get("email") == verified.get("email")), None)
    if not user:
        raise HTTPException(status_code=404, detail="User profile not found.")

    return {
        "success": True,
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "provider": user.get("provider", "email"),
            "avatar": user.get("avatar") or user["name"][:2].upper(),
            "plan": user.get("plan", "free"),
            "createdAt": user.get("createdAt")
        }
    }

@app.post("/api/auth/logout")
async def auth_logout():
    return {"success": True, "message": "Logged out successfully."}

@app.post("/api/auth/forgot-password")
async def auth_forgot_password(req: ForgotPasswordRequest):
    email = req.email.strip().lower()
    is_valid_gmail, gmail_msg = validate_gmail_address(email)
    if not is_valid_gmail:
        raise HTTPException(status_code=400, detail=gmail_msg)
    return {
        "success": True,
        "message": f"If an account exists for {email}, a password reset link has been dispatched."
    }

@app.post("/api/auth/quick-direct")
@app.post("/api/quick-direct")
async def auth_quick_direct(req: QuickDirectRequest):
    email = (req.email or "").strip().lower()
    is_valid_gmail, gmail_msg = validate_gmail_address(email)
    if not is_valid_gmail:
        raise HTTPException(status_code=400, detail=gmail_msg)

    raw_name = (req.name or "").strip()
    display_name = raw_name if len(raw_name) >= 1 else email.split("@")[0]
    initials = "".join([part[0] for part in display_name.split() if part])[:2].upper() or "U"

    users = load_users_py()
    user = next((u for u in users if str(u.get("email", "")).lower() == email), None)
    mongo_db = get_mongo_db()
    if not user and mongo_db is not None:
        try:
            db_user = mongo_db.users.find_one({"email": email})
            if db_user:
                raw_oid = db_user.pop("_id", None)
                user = _normalize_user_doc_py(db_user, oid=raw_oid, fallback_email=email)
        except Exception as me:
            logger.warning(f"[MongoDB Quick-Direct Lookup Warning]: {me}")

    if not user:
        user = _normalize_user_doc_py({
            "id": f"usr_direct_{int(time.time())}_{secrets.token_hex(4)}",
            "name": display_name,
            "email": email,
            "provider": "email",
            "salt": "",
            "passwordHash": "",
            "createdAt": datetime.now(timezone.utc).isoformat(),
            "avatar": initials,
            "themePreference": "cyberpunk",
            "voiceEnabled": True,
            "plan": "free"
        })
        users.append(user)
        save_users_py(users)
        if mongo_db is not None:
            try:
                mongo_db.users.update_one({"email": email}, {"$setOnInsert": dict(user)}, upsert=True)
            except Exception as me:
                logger.warning(f"[MongoDB Quick-Direct Upsert Warning]: {me}")
    else:
        user = _normalize_user_doc_py(user, fallback_email=email)

    token = create_auth_token_py(user, 30)
    return {
        "success": True,
        "token": token,
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "provider": user["provider"],
            "avatar": user["avatar"],
            "themePreference": user["themePreference"],
            "voiceEnabled": user["voiceEnabled"],
            "plan": user["plan"],
            "createdAt": user["createdAt"]
        },
        "message": f"Welcome to ShiviAI, {user['name']}!"
    }

@app.post("/api/users/sync")
async def sync_user_profile(req: SyncUserRequest, request: Request):
    auth_header = request.headers.get("Authorization", "")
    header_token = auth_header.replace("Bearer ", "").strip() if auth_header.startswith("Bearer ") else ""
    verified = verify_auth_token_py(header_token) if header_token else None

    email = (req.email or (verified.get("email") if verified else "") or "").strip().lower()
    if not email:
        raise HTTPException(status_code=400, detail="Email is required.")

    display_name = (req.name or (verified.get("name") if verified else "") or email.split("@")[0]).strip()
    avatar = (req.avatar or display_name[:2].upper() or "U").strip()
    theme_pref = req.themePreference or req.theme or "cyberpunk"
    voice_pref = True if req.voiceEnabled is None else bool(req.voiceEnabled)

    users = load_users_py()
    user = next((u for u in users if u.get("email", "").lower() == email), None)
    if not user:
        salt = secrets.token_hex(16)
        user = {
            "id": f"usr_{int(time.time())}_{secrets.token_hex(4)}",
            "name": display_name,
            "email": email,
            "provider": req.provider or "email",
            "salt": salt,
            "passwordHash": hash_password_py(req.password, salt) if req.password else "",
            "createdAt": datetime.now(timezone.utc).isoformat(),
            "avatar": avatar,
            "themePreference": theme_pref,
            "voiceEnabled": voice_pref,
            "plan": "free"
        }
        users.append(user)
        save_users_py(users)

    token = header_token if verified else create_auth_token_py(user, 30)
    norm_user = _normalize_user_doc_py(user, fallback_email=email)
    return {
        "success": True,
        "token": token,
        "user": {
            "id": norm_user["id"],
            "name": norm_user["name"],
            "email": norm_user["email"],
            "provider": norm_user.get("provider", req.provider or "email"),
            "avatar": norm_user.get("avatar") or avatar,
            "themePreference": norm_user.get("themePreference", theme_pref),
            "voiceEnabled": norm_user.get("voiceEnabled", voice_pref),
            "plan": norm_user.get("plan", "free"),
            "createdAt": norm_user.get("createdAt")
        }
    }

@app.get("/api/db/status")
async def get_db_status_py():
    database = get_mongo_db()
    if database is None:
        return {
            "success": True,
            "isConnected": False,
            "mode": "local_fallback",
            "stats": {"users": len(load_users_py()), "sessions": 0, "decks": 0}
        }
    try:
        u_count = database.users.count_documents({})
        s_count = database["conversations"].count_documents({})
        return {
            "success": True,
            "isConnected": True,
            "mode": "mongodb",
            "name": getattr(database, "name", "shiviai_db"),
            "stats": {"users": u_count, "sessions": s_count, "decks": 0}
        }
    except Exception as e:
        logger.warning(f"[MongoDB Status Warning]: {e}")
        return {"success": True, "isConnected": False, "mode": "local_fallback", "stats": {"users": 0, "sessions": 0, "decks": 0}}

@app.get("/api/user/settings")
@app.post("/api/user/settings")
@app.patch("/api/users/preferences")
@app.post("/api/users/preferences")
@app.patch("/api/user/preferences")
@app.post("/api/user/preferences")
async def user_settings_and_prefs_py(request: Request):
    clean_email = _extract_email_from_request(request)
    body: Dict[str, Any] = {}
    if request.method in ("POST", "PATCH"):
        try:
            body = await request.json()
            if not isinstance(body, dict):
                body = {}
        except Exception:
            body = {}
    if not clean_email:
        clean_email = str(body.get("email") or "").strip().lower()

    database = get_mongo_db()
    if request.method == "GET":
        if database is not None and clean_email:
            try:
                doc = database.users.find_one({"email": clean_email}, {"settings": 1, "themePreference": 1})
                if doc:
                    settings = dict(doc.get("settings") or {})
                    if doc.get("themePreference") and "themePreference" not in settings:
                        settings["themePreference"] = doc["themePreference"]
                    return {"success": True, "settings": settings, "mode": "mongodb"}
            except Exception as e:
                logger.warning(f"[User Settings GET Warning]: {e}")
        return {"success": True, "settings": {}, "mode": "local_fallback"}

    updates = {k: v for k, v in body.items() if k not in ("email", "userId", "_id") and v is not None}
    if database is not None and clean_email and updates:
        try:
            set_doc: Dict[str, Any] = {f"settings.{k}": v for k, v in updates.items()}
            if "theme" in updates or "themePreference" in updates:
                set_doc["themePreference"] = str(updates.get("themePreference") or updates.get("theme") or "cyberpunk")
            database.users.update_one({"email": clean_email}, {"$set": set_doc})
        except Exception as e:
            logger.warning(f"[User Settings POST Warning]: {e}")
    return {"success": True, "settings": updates}

# ---------------------------------------------------------------------------
# API: Knowledge Retrieval (RAG)
# ---------------------------------------------------------------------------
@app.get("/api/knowledge")
async def get_knowledge():
    if KNOWLEDGE_PATH.exists():
        try:
            with open(KNOWLEDGE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to read knowledge file: {e}")
    return {"knowledgeBase": []}

@app.post("/api/knowledge/query")
async def query_knowledge(req: KnowledgeQueryRequest):
    if not KNOWLEDGE_PATH.exists():
        return {"results": []}
    try:
        with open(KNOWLEDGE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            kb = data.get("knowledgeBase", [])
    except Exception:
        return {"results": []}

    q_words = set(req.query.lower().split())
    scored = []
    for item in kb:
        content_text = (item.get("title", "") + " " + item.get("content", "") + " " + " ".join(item.get("tags", []))).lower()
        score = sum(1 for w in q_words if w in content_text)
        if score > 0:
            scored.append((score, item))

    scored.sort(key=lambda x: x[0], reverse=True)
    results = [item for _, item in scored[:req.limit]]
    return {"results": results}

# ---------------------------------------------------------------------------
# API: Conversation History & Persistence (MongoDB "conversations")
# ---------------------------------------------------------------------------
def _iso_str_py(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, datetime):
        return val.isoformat()
    return str(val)


def _json_safe_py(val: Any) -> Any:
    if isinstance(val, datetime):
        return val.isoformat()
    if isinstance(val, list):
        return [_json_safe_py(v) for v in val]
    if isinstance(val, dict):
        return {k: _json_safe_py(v) for k, v in val.items() if k != "_id"} | (
            {"_id": str(val["_id"])} if "_id" in val else {}
        )
    if type(val).__name__ == "ObjectId":
        return str(val)
    return val


def _extract_email_from_request(request: Request, email: Optional[str] = None) -> str:
    if email and email.strip():
        return email.strip().lower()
    auth_header = request.headers.get("Authorization", "")
    token = auth_header.replace("Bearer ", "").strip() if auth_header.startswith("Bearer ") else ""
    if token:
        verified = verify_auth_token_py(token)
        if verified and verified.get("email"):
            return str(verified.get("email")).strip().lower()
    return ""


def _build_conversation_id_query(conversation_id: str) -> Dict[str, Any]:
    clean_id = (conversation_id or "").strip()
    if re.fullmatch(r"[0-9a-fA-F]{24}", clean_id):
        try:
            from bson import ObjectId
            return {"$or": [{"_id": ObjectId(clean_id)}, {"id": clean_id}]}
        except Exception:
            pass
    return {"id": clean_id}


def _format_chat_summary(doc: Dict[str, Any]) -> Dict[str, Any]:
    conv_id = str(doc["_id"]) if doc.get("_id") is not None else str(doc.get("id") or "")
    return {
        "id": conv_id,
        "conversationId": conv_id,
        "sessionId": str(doc.get("id") or conv_id),
        "title": doc.get("title") or "Untitled Chat",
        "currentPersona": doc.get("currentPersona") or "companion",
        "pinned": bool(doc.get("pinned", False)),
        "createdAt": _iso_str_py(doc.get("createdAt")),
        "updatedAt": _iso_str_py(doc.get("updatedAt") or doc.get("createdAt")),
    }


def _query_user_conversations_py(database: Any, clean_email: str = "", user_id: str = "") -> List[Dict[str, Any]]:
    query: Dict[str, Any] = {}
    if clean_email:
        query = {"userEmail": clean_email}
    elif user_id and user_id != "guest":
        query = {"userId": user_id}
    else:
        return []

    cursor = database["conversations"].find(
        query,
        {"title": 1, "updatedAt": 1, "createdAt": 1, "id": 1, "currentPersona": 1, "pinned": 1}
    ).sort([("updatedAt", -1), ("createdAt", -1), ("_id", -1)])
    return [_format_chat_summary(doc) for doc in cursor]


@app.get("/api/chats")
@app.get("/api/sessions")
async def get_user_conversations(
    request: Request,
    email: Optional[str] = None,
    userId: Optional[str] = None
):
    clean_email = _extract_email_from_request(request, email)
    clean_uid = (userId or "").strip()
    if not clean_email and not clean_uid:
        return {"success": True, "chats": [], "conversations": [], "recentChats": [], "sessions": []}

    database = get_db()
    if database is None:
        return {"success": True, "chats": [], "conversations": [], "recentChats": [], "sessions": []}

    try:
        chats = _query_user_conversations_py(database, clean_email=clean_email, user_id=clean_uid)
        return {
            "success": True,
            "chats": chats,
            "conversations": chats,
            "recentChats": chats,
            "sessions": chats,
        }
    except Exception as e:
        logger.warning(f"Error fetching chat list: {e}")
        return {"success": False, "chats": [], "conversations": [], "recentChats": [], "sessions": []}


@app.get("/api/chats/detail/{conversation_id}")
@app.get("/api/chats/conversation/{conversation_id}")
async def get_single_conversation(conversation_id: str):
    database = get_db()
    if database is None:
        return {"success": False, "messages": []}

    try:
        query = _build_conversation_id_query(conversation_id)
        doc = database["conversations"].find_one(query)
        if not doc:
            return {"success": False, "messages": []}

        conv_id = str(doc["_id"]) if doc.get("_id") is not None else str(doc.get("id") or conversation_id)
        messages = _json_safe_py(doc.get("messages", []))
        title = doc.get("title") or "Chat"
        session_obj = {
            "id": conv_id,
            "_id": conv_id,
            "conversationId": conv_id,
            "sessionId": str(doc.get("id") or conv_id),
            "title": title,
            "currentPersona": doc.get("currentPersona") or "companion",
            "pinned": bool(doc.get("pinned", False)),
            "createdAt": _iso_str_py(doc.get("createdAt")),
            "updatedAt": _iso_str_py(doc.get("updatedAt") or doc.get("createdAt")),
            "messages": messages,
        }
        return {
            "success": True,
            "id": conv_id,
            "title": title,
            "messages": messages,
            "conversation": session_obj,
            "session": session_obj,
        }
    except Exception as e:
        logger.warning(f"Error fetching single conversation: {e}")
        return {"success": False, "messages": []}


@app.post("/api/chats")
@app.post("/api/sessions")
async def create_or_update_conversation(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}

    session_data = body.get("session") if isinstance(body.get("session"), dict) else body
    raw_id = str(session_data.get("id") or session_data.get("conversationId") or "").strip()
    if not raw_id:
        raw_id = f"sess_{int(time.time())}_{secrets.token_hex(4)}"

    database = get_db()
    if database is None:
        return {"success": True, "mode": "local_fallback", "session": session_data}

    try:
        clean_email = _extract_email_from_request(request, body.get("userEmail") or session_data.get("userEmail"))
        user_id = str(body.get("userId") or session_data.get("userId") or clean_email or "guest").strip()
        now = datetime.now(timezone.utc)
        update_doc = {
            "id": raw_id,
            "userId": user_id,
            "userEmail": clean_email,
            "title": (session_data.get("title") or "New Conversation").strip() or "New Conversation",
            "currentPersona": session_data.get("currentPersona") or "companion",
            "pinned": bool(session_data.get("pinned", False)),
            "messages": session_data.get("messages") if isinstance(session_data.get("messages"), list) else [],
            "updatedAt": now,
        }
        res_doc = database["conversations"].find_one_and_update(
            _build_conversation_id_query(raw_id),
            {"$set": update_doc, "$setOnInsert": {"createdAt": now}},
            upsert=True,
            return_document=True,
        )
        conv_id = str(res_doc["_id"]) if res_doc and res_doc.get("_id") else raw_id
        return {"success": True, "mode": "mongodb", "conversationId": conv_id, "id": conv_id}
    except Exception as e:
        logger.warning(f"Error saving conversation: {e}")
        return {"success": False, "error": str(e)}


@app.post("/api/chats/message")
async def save_chat_message_py(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}

    raw_id = str(body.get("conversationId") or body.get("sessionId") or "").strip()
    message = body.get("message") if isinstance(body.get("message"), dict) else body
    clean_email = _extract_email_from_request(request, body.get("userEmail"))
    user_id = str(body.get("userId") or clean_email or "guest").strip()

    database = get_db()
    if database is None:
        return {"success": True, "mode": "local_fallback", "conversationId": raw_id, "sessionId": raw_id}

    try:
        now = datetime.now(timezone.utc)
        if raw_id.startswith("temp_") or raw_id in ("", "null", "undefined"):
            raw_id = f"sess_{int(time.time())}_{secrets.token_hex(4)}"

        formatted_msg = {
            "id": message.get("id") or f"msg_{int(time.time() * 1000)}_{secrets.token_hex(3)}",
            "sessionId": raw_id,
            "userId": user_id,
            "role": message.get("role") or "user",
            "content": message.get("content") or "",
            "timestamp": message.get("timestamp") or now.isoformat(),
            "attachments": message.get("attachments") if isinstance(message.get("attachments"), list) else [],
            "type": message.get("type") or "text",
        }
        req_title = str(body.get("title") or "").strip()
        fallback_title = str(formatted_msg["content"]).strip()[:40] if formatted_msg["role"] == "user" and formatted_msg["content"] else "New Conversation"
        set_fields: Dict[str, Any] = {"updatedAt": now}
        if req_title and req_title not in ("New Conversation", "Untitled Chat"):
            set_fields["title"] = req_title

        doc = database["conversations"].find_one_and_update(
            _build_conversation_id_query(raw_id),
            {
                "$push": {"messages": formatted_msg},
                "$set": set_fields,
                "$setOnInsert": {
                    "id": raw_id,
                    "userId": user_id,
                    "userEmail": clean_email,
                    "title": req_title or fallback_title or "New Conversation",
                    "createdAt": now,
                },
            },
            upsert=True,
            return_document=True,
        )
        confirmed_id = str(doc["_id"]) if doc and doc.get("_id") else raw_id
        return {
            "success": True,
            "mode": "mongodb",
            "conversationId": confirmed_id,
            "sessionId": confirmed_id,
        }
    except Exception as e:
        logger.warning(f"Error persisting chat message: {e}")
        return {"success": False, "error": str(e)}


@app.get("/api/chats/{param}")
async def get_chats_or_single(param: str, request: Request):
    decoded = urllib.parse.unquote(param).strip()
    database = get_db()
    if database is None:
        return {"success": True, "chats": [], "conversations": [], "recentChats": [], "sessions": []}

    try:
        if "@" in decoded or decoded.startswith(("guest_", "direct_", "usr_")):
            clean_email = decoded.lower() if "@" in decoded else ""
            chats = _query_user_conversations_py(database, clean_email=clean_email, user_id=decoded)
            return {
                "success": True,
                "chats": chats,
                "conversations": chats,
                "recentChats": chats,
                "sessions": chats,
            }

        single = await get_single_conversation(decoded)
        if single.get("success"):
            return single

        chats = _query_user_conversations_py(database, user_id=decoded)
        return {
            "success": True,
            "chats": chats,
            "conversations": chats,
            "recentChats": chats,
            "sessions": chats,
        }
    except Exception as e:
        logger.warning(f"Error resolving /api/chats/{decoded}: {e}")
        return {"success": False, "chats": [], "conversations": []}


@app.delete("/api/chats/{conversation_id}")
async def delete_single_conversation(conversation_id: str, request: Request):
    database = get_db()
    if database is None:
        return {"success": True, "mode": "local_fallback"}

    try:
        clean_email = _extract_email_from_request(request)
        query = _build_conversation_id_query(urllib.parse.unquote(conversation_id))
        if clean_email:
            query = {"$and": [query, {"$or": [{"userEmail": clean_email}, {"userId": clean_email}]}]}
        database["conversations"].delete_one(query)
        return {"success": True, "mode": "mongodb"}
    except Exception as e:
        logger.warning(f"Error deleting conversation: {e}")
        return {"success": False, "error": str(e)}


# ---------------------------------------------------------------------------
# Static File Handlers & SPA Fallback (Optimized for Vercel Edge CDN & Local)
# ---------------------------------------------------------------------------
# Explicit route for generated images without fragile StaticFiles mounts
@app.get("/generated_images/{filename}")
async def serve_generated_image(filename: str):
    candidates = [
        IMAGES_DIR / filename,
        ROOT_DIR / "public" / "generated_images" / filename,
        ROOT_DIR / "generated_images" / filename
    ]
    for p in candidates:
        if p.is_file():
            return FileResponse(str(p))
    raise HTTPException(status_code=404, detail="Image not found")

# Explicit favicon route - returns icon if present, otherwise 204 (No Content)
@app.get("/favicon.ico")
async def favicon():
    candidates = [
        os.path.join(BASE_DIR, "public", "favicon.ico"),
        os.path.join(BASE_DIR, "favicon.ico")
    ]
    for fav in candidates:
        if os.path.exists(fav) and os.path.isfile(fav):
            return FileResponse(fav, media_type="image/x-icon")
    return Response(status_code=204)

# Serve index.html at root (checks public/ first, then root)
@app.get("/")
async def serve_index():
    try:
        index_candidates = [
            os.path.join(BASE_DIR, "public", "index.html"),
            os.path.join(BASE_DIR, "index.html")
        ]
        for idx in index_candidates:
            if os.path.exists(idx) and os.path.isfile(idx):
                return FileResponse(idx, media_type="text/html")
        return JSONResponse({"status": "healthy", "service": "Shivi AI Backend", "notice": "index.html not found"}, status_code=200)
    except Exception as e:
        logger.error(f"[Frontend Serve Error]: {e}")
        return JSONResponse({"status": "error", "message": str(e)}, status_code=500)

# Static file handler for application assets (style.css, app.js, brain.js, knowledge.json, etc.)
@app.get("/{file_path:path}")
async def serve_static(file_path: str):
    try:
        if file_path == "favicon.ico":
            return Response(status_code=204)

        # Check public/ directory first (Vercel CDN layout), then ROOT_DIR
        target = (ROOT_DIR / "public" / file_path).resolve()
        if not target.is_file():
            target = (ROOT_DIR / file_path).resolve()

        # Check /tmp for generated downloads/images if running on Vercel
        if IS_VERCEL and not target.is_file():
            tmp_target = (Path("/tmp") / file_path).resolve()
            if str(tmp_target).startswith("/tmp") and tmp_target.is_file():
                target = tmp_target

        # Path traversal protection
        public_dir = ROOT_DIR / "public"
        if not str(target).startswith(str(ROOT_DIR)) and not str(target).startswith(str(public_dir)) and not (IS_VERCEL and str(target).startswith("/tmp")):
            raise HTTPException(status_code=403, detail="Access forbidden")

        if target.is_file():
            mime_types = {
                ".html": "text/html; charset=utf-8",
                ".css": "text/css; charset=utf-8",
                ".js": "application/javascript; charset=utf-8",
                ".json": "application/json; charset=utf-8",
                ".svg": "image/svg+xml",
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".ico": "image/x-icon",
                ".webp": "image/webp",
                ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation"
            }
            media_type = mime_types.get(target.suffix.lower(), "application/octet-stream")
            return FileResponse(str(target), media_type=media_type)

        raise HTTPException(status_code=404, detail="File not found")
    except HTTPException:
        raise
    except Exception as e:
        logger.warning(f"[Static Serve Error] {file_path}: {e}")
        raise HTTPException(status_code=404, detail="File not found")

# ---------------------------------------------------------------------------
# Server Entrypoint
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    port = get_port()
    print(f"🚀 Starting Shivi AI Python Backend on http://0.0.0.0:{port} ...")
    uvicorn.run("python_server:app", host="0.0.0.0", port=port, reload=True)

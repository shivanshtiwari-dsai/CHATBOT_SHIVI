# 🌟 Shivi AI — Intelligent Assistant, Study Tutor & Multi-Modal AI Workspace

<div align="center">

![Shivi AI Banner](https://img.shields.io/badge/Shivi%20AI-v2.5.0-6366f1?style=for-the-badge)
![License](https://img.shields.io/badge/License-MIT-emerald?style=for-the-badge)
![Node.js](https://img.shields.io/badge/Node.js-18+-339933?style=for-the-badge&logo=nodedotjs&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10+-3776ab?style=for-the-badge&logo=python&logoColor=white)
![Vercel](https://img.shields.io/badge/Vercel-FastAPI%20%2B%20Edge-000000?style=for-the-badge&logo=vercel&logoColor=white)

**A full-stack conversational AI assistant, dedicated Study & Exam Tutor reader, hands-free Live Voice Calling assistant, AI Image Studio, and 16:9 Presentation Generator — backed by both Python FastAPI and Node.js with MongoDB persistence.**

[Features](#-features) • [Workspace Pages](#-workspace-pages) • [Quick Start](#-quick-start) • [Environment Setup](#-environment-setup-env) • [API Endpoints](#-api-endpoints) • [Vercel Deployment](#-vercel-deployment) • [Project Structure](#-project-structure)

</div>

---

## ✨ Features

- 🧠 **Multi-Provider AI Cascade**: Routes across **Groq Cloud**, **Google Gemini**, **OpenAI**, and **OpenRouter**, with automatic fallback cascade and an offline built-in engine.
- 📚 **Study & Exam Tutor Engine**: Switch operating mode to **📚 Study & Exam Tutor** in the sidebar or trigger automatic academic intent detection (`explain`, `notes`, `derive`, `theorem`, `solve`, `quiz`, `viva`, `exam`, etc.) for intuitive breakdowns, Markdown tables, LaTeX math (`$...$` / `$$...$$` via KaTeX), commented code, and viva Q&A.
- 🗂️ **Fresh New Chat + Full MongoDB Sidebar History**: Always opens on a clean Hero Welcome workspace on login or page reload (`activeConversationId = null`), while fetching all prior MongoDB conversations into the sidebar grouped by **Today** and **Previous Days** (newest-first).
- 🔐 **Gmail Authentication, Live Strength Meter & Persistent Device Sessions**: Enforces valid `@gmail.com` addresses, displays a live `Low` / `Medium` / `Strong` password bar, supports Google & GitHub OAuth or Guest access, and saves device sessions persistently in `localStorage` (`shiviai_active_session`) until explicit Logout.
- 🎨 **AI Image Studio**: Generate images via `/image` commands or the dedicated visual workspace with **Pollinations (Flux)** or **OpenAI DALL-E** plus style remix chips.
- 📊 **Presentation Studio & `.pptx` Export**: Generate multi-slide decks with live 16:9 slide preview, speaker notes, and native PowerPoint `.pptx` downloads (`pptxgenjs`).
- 🧬 **Brain Knowledge System**: Custom RAG knowledge memory (`knowledge.json`) and custom user instructions stored alongside preferences.

---

## 🖥️ Workspace Pages

Accessible directly from the single-line top navigation bar:

1. **`💬 Chat`**: Centered (`780px`) editorial chat stream with Hero starter cards, single-row floating composer, file/image/Google Drive attachments, KaTeX formulas, and copyable code blocks.
2. **`📚 Study Tutor`**: Dedicated distraction-free reading portal powered by `POST /api/study/material`:
   - Topic search bar, study level selector (`B.Tech / Exam Prep`, `Class 11-12 / Boards`, `Competitive / GATE`, `Beginner Friendly`), and quick subject pills (`Data Structures & C`, `Discrete Math`, `Operating Systems`, `Python & AI`, `Physics`, `General Knowledge`).
   - Chapter header with reading-time estimate, **Table of Contents** section jump links, LaTeX equations, code blocks, **5-question graded inline MCQ quiz**, **Audio Reader** (`SpeechSynthesis`), `.md` download / clean `@media print` notes view, and an inline chapter doubt drawer.
3. **`📞 Live Voice`**: Full-screen hands-free two-way calling interface:
   - Call timer, status badge (`Listening...`, `Thinking...`, `Speaking...`, `Muted`, `Paused`), interactive orb, and Web Audio API (`AudioContext` + `AnalyserNode`) microphone waveform.
   - Continuous Web Speech `SpeechRecognition` -> `POST /api/chat` (`voice_mode: true`) -> natural `SpeechSynthesis` playback -> automatic mic re-arm on completion, plus **English (IN) / Hindi** toggle, Mute, Pause/Resume, tap-to-interrupt barge-in, and **End Call**.
4. **`🎨 Images`**: Full-view AI artwork studio with style presets and instant lightbox preview/download.
5. **`📊 Presentations`**: Interactive 16:9 slide stage with slide navigator dots, presenter notes, fullscreen presentation mode, and `.pptx` export.

---

## 🚀 Quick Start

### 1. Clone the Repository

```bash
git clone https://github.com/shivanshtiwari-dsai/CHATBOT_SHIVI.git
cd CHATBOT_SHIVI
```

### 2. Configure Environment Variables

```bash
# On Windows
copy .env.example .env

# On macOS/Linux
cp .env.example .env
```

Edit `.env` to add at least one AI provider key (`GROQ_API_KEY` or `GEMINI_API_KEY` recommended for free tier) and optional `MONGO_URI` / `MONGODB_URI`.

### 3. Install Dependencies

```bash
# Node.js dependencies
npm install

# Python FastAPI dependencies
pip install -r requirements.txt
```

### 4. Run the Application Locally

- **Windows Launchers:**
  - Double-click `launch_shivi_ai.bat` or run `run.bat`
  - Node.js server specifically: `run_node.bat` (or `npm start` / `node server.js`)
  - Python FastAPI server specifically: `run_python.bat` (or `npm run py` / `python python_server.py`)
- Open **`http://localhost:5500`** in your browser (Chrome/Edge recommended for Web Speech `Live Voice`).

---

## ⚙️ Environment Setup (`.env`)

| Variable | Description | Notes |
| :--- | :--- | :--- |
| `PORT` | Local web server port | Default: `5500` |
| `MONGO_URI` / `MONGODB_URI` | MongoDB connection string | Local or MongoDB Atlas (`users.json` fallback when offline) |
| `GROQ_API_KEY` | Groq Cloud inference key | Free tier at console.groq.com |
| `GEMINI_API_KEY` | Google Gemini API key | Free tier at aistudio.google.com |
| `OPENAI_API_KEY` | OpenAI chat, TTS, and DALL-E key | Optional paid provider |
| `OPENROUTER_API_KEY` | OpenRouter multi-model gateway | Optional |
| `IMAGE_PROVIDER` | Image backend (`pollinations` or `openai`) | Default: `pollinations` |
| `IMAGE_API_KEY` | Dedicated image provider API key | Optional |
| `DEFAULT_PROVIDER` | `auto`, `groq`, `gemini`, `openai`, `openrouter`, or `builtin` | Default: `auto` |
| `GOOGLE_CLIENT_ID` / `GITHUB_CLIENT_ID` | Optional OAuth client IDs | Optional |

---

## 🔌 API Endpoints

Both `python_server.py` (FastAPI) and `server.js` (Node.js) provide parity across core endpoints:

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/health`, `/api/health` | Service & configured provider status |
| `POST` | `/api/chat` | Multi-provider chat, Study Tutor auto-detection, and `voice_mode: true` spoken replies |
| `POST` | `/api/chat/stream` | Server-Sent Events (SSE) streaming chat responses (`python_server.py`) |
| `POST` | `/api/study/material` | Structured study chapter Markdown + LaTeX + 5 graded MCQ questions |
| `GET` | `/api/chats?email=...` | Fetch user conversations from MongoDB sorted newest-first |
| `GET` | `/api/chats/detail/{id}` | Fetch full conversation thread (`id` or MongoDB `ObjectId`) |
| `POST` | `/api/chats/message` | Persist user/assistant turns into MongoDB `conversations` |
| `DELETE` | `/api/chats/{id}` | Delete a saved conversation |
| `POST` | `/api/generate-image` | Generate AI artwork via Flux / DALL-E |
| `POST` | `/api/generate-presentation` | Generate structured slide deck + downloadable `.pptx` |
| `POST` | `/api/auth/signup`, `/api/auth/login` | Account registration & login with `@gmail.com` and password checks |
| `POST` | `/api/tts` | Cloud / fallback speech synthesis |

---

## ☁️ Vercel Deployment

This repository is pre-configured for **Vercel**:

- `vercel.json` rewrites `/api/(.*)` traffic to `/python_server.py`.
- `pyproject.toml` configures `[tool.vercel] entrypoint = "python_server:app"`.
- `public/` stores synchronized static frontend assets (`public/index.html`, `public/style.css`, `public/app.js`, etc.) served via Vercel Edge CDN alongside root copies for local development.

> Whenever updating `index.html`, `style.css`, or `app.js` locally, sync them to `public/` before committing so Vercel serves the latest frontend assets.

---

## 📁 Project Structure

```text
├── index.html                  # Main single-page workspace (Chat, Study Tutor, Live Voice, Images, Presentations)
├── style.css                   # Application stylesheet & print styles
├── app.js                      # Frontend state, Auth controller, StudyTutorPage & LiveVoicePage
├── voiceService.js             # Dual-pipeline TTS + continuous SpeechRecognition utilities
├── brain.js                    # RAG knowledge retrieval & offline reasoning helper
├── imageService.js             # Frontend/Node image prompt & URL helper
├── knowledge.json              # Default Brain knowledge base & system instructions
├── public/                     # Synchronized static assets for Vercel Edge CDN
├── python_server.py            # FastAPI backend & Vercel serverless entrypoint
├── server.js                   # Local Node.js backend server
├── config/db.js                # Mongoose / MongoDB connection manager
├── models/                     # Mongoose schemas (User, ChatSession/Conversation, PptDeck)
├── services/                   # Storage fallback, live search, slide & image engines
├── vercel.json                 # Vercel API rewrite configuration
├── pyproject.toml              # Vercel Python FastAPI entrypoint config
├── requirements.txt            # Python dependencies
├── package.json                # Node dependencies & scripts
├── run_node.bat / run_python.bat / run.bat  # Windows launch scripts
└── .env.example                # Environment variables template
```

---

## 🔒 Security & Privacy

- API keys, OAuth secrets, and MongoDB URIs are loaded via `.env` and excluded in `.gitignore`.
- User passwords are salted (`16` random bytes) and hashed with PBKDF2-SHA512 (`10,000` iterations) across both backends.
- Database conversation queries isolate records by authenticated `userEmail` / `userId`.

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).

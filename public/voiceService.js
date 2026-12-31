/**
 * ShiviAI Real-Time Voice Companion Service
 * Dual Pipeline Speech Architecture:
 * - PIPELINE A: High-Definition Natural Browser Neural Voices (Edge / Google / Apple Natural - 100% Free)
 * - PIPELINE B: Studio Neural Cloud AI TTS (OpenAI / ChatGPT Quality with Seamless Zero-Latency Fallback)
 * 
 * Features: Hands-Free Two-Way Continuous Conversation Mode (Gemini / ChatGPT Style)
 */

/**
 * PIPELINE A: NATURAL BROWSER NEURAL VOICE FALLBACK (100% Free)
 * Strictly picks Edge/Google/Apple high-definition neural voices instead of generic default robotic voices.
 * @param {SpeechSynthesis} synth
 * @param {string} [targetLang]
 * @returns {SpeechSynthesisVoice|null}
 */
const SHIVI_VOICE_LANGUAGES = {
    English: {
        id: 'English',
        label: 'English (India)',
        sttCode: 'en-IN',
        ttsFallbacks: ['en-IN', 'en-GB', 'en-US']
    },
    Hinglish: {
        id: 'Hinglish',
        label: 'Hinglish',
        sttCode: 'hi-IN',
        ttsFallbacks: ['hi-IN', 'en-IN']
    },
    Hindi: {
        id: 'Hindi',
        label: 'Hindi',
        sttCode: 'hi-IN',
        ttsFallbacks: ['hi-IN']
    },
    Marathi: {
        id: 'Marathi',
        label: 'Marathi',
        sttCode: 'mr-IN',
        ttsFallbacks: ['mr-IN', 'hi-IN']
    },
    Bengali: {
        id: 'Bengali',
        label: 'Bengali',
        sttCode: 'bn-IN',
        ttsFallbacks: ['bn-IN', 'bn-BD']
    },
    Tamil: {
        id: 'Tamil',
        label: 'Tamil',
        sttCode: 'ta-IN',
        ttsFallbacks: ['ta-IN']
    }
};

function resolveVoiceLanguageConfig(langOrKey = 'English') {
    const raw = String(langOrKey || 'English').trim();
    if (SHIVI_VOICE_LANGUAGES[raw]) return SHIVI_VOICE_LANGUAGES[raw];
    const lower = raw.toLowerCase();
    for (const cfg of Object.values(SHIVI_VOICE_LANGUAGES)) {
        if (cfg.id.toLowerCase() === lower || cfg.label.toLowerCase() === lower || cfg.sttCode.toLowerCase() === lower) {
            return cfg;
        }
    }
    if (lower.startsWith('en-')) return SHIVI_VOICE_LANGUAGES.English;
    if (lower.startsWith('hi')) return SHIVI_VOICE_LANGUAGES.Hindi;
    if (lower.startsWith('mr')) return SHIVI_VOICE_LANGUAGES.Marathi;
    if (lower.startsWith('bn')) return SHIVI_VOICE_LANGUAGES.Bengali;
    if (lower.startsWith('ta')) return SHIVI_VOICE_LANGUAGES.Tamil;
    return SHIVI_VOICE_LANGUAGES.English;
}

function pickBestRecognitionAlternative(resultItem) {
    if (!resultItem || typeof resultItem.length !== 'number') return '';
    let best = resultItem[0] ? (resultItem[0].transcript || '') : '';
    let bestConf = (resultItem[0] && typeof resultItem[0].confidence === 'number') ? resultItem[0].confidence : -1;
    for (let j = 1; j < resultItem.length; j++) {
        const alt = resultItem[j];
        if (!alt || !alt.transcript || !alt.transcript.trim()) continue;
        const conf = typeof alt.confidence === 'number' ? alt.confidence : 0;
        if (conf > bestConf && alt.transcript.trim().length >= best.trim().length * 0.6) {
            best = alt.transcript;
            bestConf = conf;
        }
    }
    return best;
}

function splitTextIntoSpeechChunks(text, maxLen = 150) {
    const clean = String(text || '').replace(/\s+/g, ' ').trim();
    if (!clean) return [];
    if (clean.length <= maxLen) return [clean];

    const sentences = clean.split(/(?<=[.!?।])\s+|\n+/).filter(Boolean);
    const chunks = [];
    let current = '';

    for (const sentence of sentences) {
        const s = sentence.trim();
        if (!s) continue;
        if (s.length > maxLen) {
            if (current) {
                chunks.push(current.trim());
                current = '';
            }
            const words = s.split(/\s+/);
            let piece = '';
            for (const word of words) {
                if (piece && (piece.length + 1 + word.length) > maxLen) {
                    chunks.push(piece.trim());
                    piece = word;
                } else {
                    piece = piece ? `${piece} ${word}` : word;
                }
            }
            if (piece) chunks.push(piece.trim());
            continue;
        }

        if (current && (current.length + 1 + s.length) > maxLen) {
            chunks.push(current.trim());
            current = s;
        } else {
            current = current ? `${current} ${s}` : s;
        }
    }
    if (current) chunks.push(current.trim());
    return chunks;
}

/**
 * PIPELINE A: NATURAL BROWSER NEURAL VOICE FALLBACK (100% Free)
 * Picks best Edge / Google / Apple voice across language fallback chain.
 * @param {SpeechSynthesis} synth
 * @param {string|string[]} [targetLangOrFallbacks]
 * @param {SpeechSynthesisVoice[]} [cachedVoices]
 * @returns {SpeechSynthesisVoice|null}
 */
function getBestNaturalVoice(synth, targetLangOrFallbacks = 'en-IN', cachedVoices = null) {
    let rawVoices = Array.isArray(cachedVoices) && cachedVoices.length > 0 ? cachedVoices : [];
    if (rawVoices.length === 0 && synth && typeof synth.getVoices === 'function') {
        rawVoices = synth.getVoices() || [];
    }
    if (!Array.isArray(rawVoices) || rawVoices.length === 0) return null;
    const voices = rawVoices.filter(v => v && typeof v === 'object');
    if (voices.length === 0) return null;

    let fallbacks = [];
    if (Array.isArray(targetLangOrFallbacks)) {
        fallbacks = targetLangOrFallbacks.map(x => String(x).toLowerCase());
    } else {
        const cfg = resolveVoiceLanguageConfig(targetLangOrFallbacks);
        fallbacks = cfg.ttsFallbacks.map(x => x.toLowerCase());
        const rawLower = String(targetLangOrFallbacks || '').toLowerCase();
        if (rawLower && !fallbacks.includes(rawLower) && /^[a-z]{2}(-[a-z]{2})?$/.test(rawLower)) {
            fallbacks.unshift(rawLower);
        }
    }

    const preferredByLocale = {
        'en-in': ['Microsoft Neerja Online (Natural)', 'Microsoft Prabhat Online (Natural)', 'Google English (India)', 'Neerja', 'Ravi'],
        'en-gb': ['Google UK English Female', 'Google UK English Male', 'Microsoft Sonia Online (Natural)', 'Microsoft Ryan Online (Natural)', 'Daniel'],
        'en-us': ['Microsoft Jenny Online (Natural)', 'Microsoft Aria Online (Natural)', 'Microsoft Guy Online (Natural)', 'Google US English', 'Samantha'],
        'hi-in': ['Microsoft Swara Online (Natural)', 'Microsoft Madhur Online (Natural)', 'Google हिन्दी', 'Swara', 'Madhur', 'Heera'],
        'mr-in': ['Microsoft Aarohi Online (Natural)', 'Microsoft Manohar Online (Natural)', 'Google मराठी', 'Aarohi', 'Manohar'],
        'bn-in': ['Microsoft Tanishaa Online (Natural)', 'Microsoft Bashkar Online (Natural)', 'Google বাংলা', 'Tanishaa', 'Bashkar'],
        'bn-bd': ['Microsoft Nabanita Online (Natural)', 'Microsoft Pradeep Online (Natural)', 'Nabanita', 'Pradeep'],
        'ta-in': ['Microsoft Pallavi Online (Natural)', 'Microsoft Valluvar Online (Natural)', 'Google தமிழ்', 'Pallavi', 'Valluvar']
    };

    const isNotRobotic = (v) => {
        const name = (v.name || '');
        return !name.includes('Desktop') && !name.includes('eSpeak') && !name.includes('Sample');
    };

    for (const loc of fallbacks) {
        const patterns = preferredByLocale[loc] || [];
        for (const p of patterns) {
            const m = voices.find(v => (v.name || '').includes(p));
            if (m) return m;
        }
        const naturalExact = voices.find(v => (v.lang || '').toLowerCase() === loc && ((v.name || '').includes('Natural') || (v.name || '').includes('Online') || (v.name || '').includes('Google')));
        if (naturalExact) return naturalExact;
        const exactClean = voices.find(v => (v.lang || '').toLowerCase() === loc && isNotRobotic(v));
        if (exactClean) return exactClean;
        const exactAny = voices.find(v => (v.lang || '').toLowerCase() === loc);
        if (exactAny) return exactAny;
        const prefix = loc.slice(0, 2);
        const prefixMatch = voices.find(v => (v.lang || '').toLowerCase().startsWith(prefix) && isNotRobotic(v))
            || voices.find(v => (v.lang || '').toLowerCase().startsWith(prefix));
        if (prefixMatch) return prefixMatch;
    }

    return voices.find(v => (v.lang || '').toLowerCase().startsWith('en') && isNotRobotic(v)) || voices[0] || null;
}

/**
 * Continuous Voice Call Engine (Gemini / ChatGPT Live Voice Architecture)
 * - Zero listening time limits
 * - continuous = true & interimResults = true
 * - 2.8s Smart Silence Debouncer + Manual Instant Send
 */
class ContinuousVoiceCallEngine {
    constructor() {
        const SpeechRecognition = typeof window !== 'undefined' ? (window.SpeechRecognition || window.webkitSpeechRecognition) : null;
        this.SpeechRecognitionCtor = SpeechRecognition;
        this.recognition = SpeechRecognition ? new SpeechRecognition() : null;
        this.synth = typeof window !== 'undefined' ? window.speechSynthesis : null;
        this.silenceTimer = null;
        this.restartTimer = null;
        this.echoDelayTimer = null;
        this.committedTranscript = '';
        this.fullTranscript = '';
        this.isCallActive = false;
        this.isMuted = false;
        this.isAIProcessing = false;
        this.isAiSpeaking = false;
        this.langConfig = resolveVoiceLanguageConfig('English');
        this.lang = this.langConfig.sttCode;
        this.onLiveTranscript = null;
        this.onFinalSubmit = null;
        this.onErrorCallback = null;
    }

    setLanguage(langOrKey) {
        this.langConfig = resolveVoiceLanguageConfig(langOrKey);
        this.lang = this.langConfig.sttCode;
        if (this.recognition) {
            this.recognition.lang = this.langConfig.sttCode;
        }
        if (this.isCallActive && !this.isMuted && !this.isAIProcessing && !this.isAiSpeaking) {
            this.abortListening();
            this.startListening(this.onLiveTranscript, this.onFinalSubmit, this.onErrorCallback);
        }
    }

    abortListening() {
        if (this.silenceTimer) { clearTimeout(this.silenceTimer); this.silenceTimer = null; }
        if (this.restartTimer) { clearTimeout(this.restartTimer); this.restartTimer = null; }
        if (this.recognition) {
            try {
                if (typeof this.recognition.abort === 'function') this.recognition.abort();
                else this.recognition.stop();
            } catch (e) {}
        }
    }

    startListening(onLiveTranscript, onFinalSubmit, onErrorCallback = null) {
        if ((!this.recognition && !this.SpeechRecognitionCtor) || this.isAIProcessing || this.isAiSpeaking || this.isMuted) return;

        if (!this.recognition && this.SpeechRecognitionCtor) {
            this.recognition = new this.SpeechRecognitionCtor();
        }
        this.onLiveTranscript = onLiveTranscript;
        this.onFinalSubmit = onFinalSubmit;
        this.onErrorCallback = onErrorCallback;
        this.fullTranscript = this.committedTranscript || '';
        this.isCallActive = true;
        this.isAIProcessing = false;

        this.recognition.continuous = true;
        this.recognition.interimResults = true;
        this.recognition.maxAlternatives = 3;
        this.recognition.lang = this.langConfig.sttCode;

        this.recognition.onstart = () => {
            this.isCallActive = true;
        };

        this.recognition.onresult = (event) => {
            if (this.isAIProcessing || this.isAiSpeaking || this.isMuted) return;
            if (this.silenceTimer) clearTimeout(this.silenceTimer);

            let finalChunk = '';
            let interimChunk = '';

            for (let i = 0; i < event.results.length; i++) {
                const piece = pickBestRecognitionAlternative(event.results[i]);
                if (event.results[i].isFinal) {
                    finalChunk += piece + ' ';
                } else {
                    interimChunk += piece;
                }
            }

            const merged = `${this.committedTranscript} ${finalChunk} ${interimChunk}`.replace(/\s+/g, ' ').trim();
            if (!merged) return;

            this.fullTranscript = merged;
            if (this.onLiveTranscript) {
                this.onLiveTranscript(this.fullTranscript);
            }

            this.silenceTimer = setTimeout(() => {
                const finalSpokenText = (this.fullTranscript || '').trim();
                if (finalSpokenText && this.isCallActive && !this.isMuted && !this.isAIProcessing && !this.isAiSpeaking) {
                    this.commitNow();
                }
            }, 1500);
        };

        this.recognition.onerror = (e) => {
            const errType = e && e.error;
            if (errType === 'not-allowed' || errType === 'service-not-allowed') {
                this.isMuted = true;
                if (this.onErrorCallback) {
                    this.onErrorCallback(new Error('Microphone access blocked. Allow Microphone permission in browser settings.'));
                }
                return;
            }
            if (errType === 'no-speech' || errType === 'aborted') {
                return;
            }
        };

        this.recognition.onend = () => {
            if (this.fullTranscript && !this.isAIProcessing && !this.isAiSpeaking) {
                this.committedTranscript = this.fullTranscript;
            }
            if (this.isCallActive && !this.isMuted && !this.isAIProcessing && !this.isAiSpeaking) {
                if (this.restartTimer) clearTimeout(this.restartTimer);
                this.restartTimer = setTimeout(() => {
                    if (this.isCallActive && !this.isMuted && !this.isAIProcessing && !this.isAiSpeaking) {
                        try { this.recognition.start(); } catch {}
                    }
                }, 250);
            }
        };

        try {
            this.recognition.start();
        } catch (e) {}
    }

    commitNow() {
        if (this.silenceTimer) { clearTimeout(this.silenceTimer); this.silenceTimer = null; }
        if (this.isAIProcessing || this.isAiSpeaking) return;

        const finalSpokenText = (this.fullTranscript || '').trim();
        if (!finalSpokenText) return;

        this.isAIProcessing = true;
        this.committedTranscript = '';
        this.fullTranscript = '';
        this.abortListening();

        if (this.onFinalSubmit) {
            this.onFinalSubmit(finalSpokenText);
        }
    }

    onAiResponseFinished() {
        this.isAIProcessing = false;
        this.isAiSpeaking = false;
        this.committedTranscript = '';
        this.fullTranscript = '';
        if (this.echoDelayTimer) clearTimeout(this.echoDelayTimer);
        if (this.isCallActive && !this.isMuted) {
            this.echoDelayTimer = setTimeout(() => {
                if (this.isCallActive && !this.isMuted && !this.isAIProcessing && !this.isAiSpeaking) {
                    this.startListening(this.onLiveTranscript, this.onFinalSubmit, this.onErrorCallback);
                }
            }, 350);
        }
    }

    stopListening() {
        this.abortListening();
    }

    endCall() {
        this.isCallActive = false;
        this.isAIProcessing = false;
        this.isAiSpeaking = false;
        this.committedTranscript = '';
        this.fullTranscript = '';
        if (this.echoDelayTimer) { clearTimeout(this.echoDelayTimer); this.echoDelayTimer = null; }
        this.abortListening();
    }
}

class VoiceService {
    constructor() {
        this.synth = typeof window !== 'undefined' ? window.speechSynthesis : null;
        this.audioPlayer = typeof Audio !== 'undefined' ? new Audio() : null;
        this.currentAudioUrl = null;
        this.activeTtsAbortController = null;
        
        // Pure in-memory voice state initialized to enabled; synced strictly with MongoDB (Zero client-side localStorage)
        this.isVoiceEnabled = true;
        
        this.isSpeaking = false;
        this.isAiSpeaking = false;
        this.speechSessionToken = 0;
        this.cachedVoices = [];
        this.isListening = false;
        this.selectedVoice = null;
        this.selectedVoiceKey = 'auto'; // 'auto' | 'neural_nova' | 'neural_shimmer' | 'neural_alloy' | 'neural_echo' | or browser voiceURI
        this.ttsPipeline = 'dual';      // 'dual' (tries Cloud Neural AI, falls back to Browser Natural) | 'browser'
        this.currentUtterance = null;
        this.currentlySpeakingMsgId = null;
        this.recognition = null;
        this.silenceTimer = null;
        this.keepAliveTimer = null;
        this.echoDelayTimer = null;
        this.stateListeners = new Set();

        // 🌟 Continuous Voice Conversation Engine State
        this.isContinuousMode = false;
        this.conversationState = 'idle'; // 'idle' | 'listening' | 'thinking' | 'speaking' | 'paused'
        this.activeLanguageConfig = resolveVoiceLanguageConfig('English');
        this.currentLanguage = this.activeLanguageConfig.sttCode;
        this.isMicMuted = false;
        this.continuousCallbacks = null;
        this.committedTranscript = '';
        this.fullTranscript = '';
        this.isAIProcessing = false;
        this.continuousEngine = new ContinuousVoiceCallEngine();
        this.restartRecognitionTimeout = null;

        this.initVoice();
        this.initRecognition();
    }

    /**
     * Pre-load and cache browser voices cleanly (Chrome/Edge async fix)
     */
    initVoice() {
        if (!this.synth) return;

        const loadVoices = () => {
            try {
                if (typeof this.synth.getVoices === 'function') {
                    this.cachedVoices = this.synth.getVoices() || [];
                }
                this.updateSelectedVoiceForLang(this.activeLanguageConfig);
                this.notifyState();
            } catch (err) {
                console.warn('[VoiceService] Voice loading warning:', err);
            }
        };

        loadVoices();
        if (typeof this.synth.onvoiceschanged !== 'undefined') {
            this.synth.onvoiceschanged = loadVoices;
        }
    }

    /**
     * Auto-select best conversational voice matching target language or fallback chain
     */
    updateSelectedVoiceForLang(langOrCfg) {
        if (!this.synth) return;
        const cfg = resolveVoiceLanguageConfig(langOrCfg || this.activeLanguageConfig);
        this.selectedVoice = getBestNaturalVoice(this.synth, cfg.ttsFallbacks, this.cachedVoices);
    }

    /**
     * Set active voice language by ID ("English", "Hinglish", "Hindi", "Marathi", "Bengali", "Tamil") or BCP-47 code
     */
    setLanguage(langOrKey) {
        if (!langOrKey) return;
        const cfg = resolveVoiceLanguageConfig(langOrKey);
        this.activeLanguageConfig = cfg;
        this.currentLanguage = cfg.sttCode;
        if (this.continuousEngine) {
            this.continuousEngine.setLanguage(cfg.id);
        }
        if (this.recognition) {
            this.recognition.lang = cfg.sttCode;
        }
        this.updateSelectedVoiceForLang(cfg);
        this.notifyState();

        if (this.isContinuousMode && !this.isMicMuted && !this.isAiSpeaking && !this.isAIProcessing) {
            this.abortListening();
            this.startContinuousListening();
        }
    }

    /**
     * Explicitly choose a speaker voice by name or neural voice key
     */
    setSpeakerVoice(voiceKey) {
        if (!voiceKey) return;
        this.selectedVoiceKey = voiceKey;

        // If user picked a Cloud Neural voice
        if (voiceKey.startsWith('neural_')) {
            this.ttsPipeline = 'dual';
            this.notifyState();
            return;
        }

        // If user picked a Browser voice
        if (this.synth) {
            const voices = this.synth.getVoices ? this.synth.getVoices() : [];
            const found = voices.find(v => (v.voiceURI === voiceKey || v.name === voiceKey));
            if (found) {
                this.selectedVoice = found;
                this.ttsPipeline = 'browser';
                this.notifyState();
            }
        }
    }

    setVoice(voiceObj) {
        if (!voiceObj) return;
        this.selectedVoice = voiceObj;
        this.selectedVoiceKey = voiceObj.voiceURI || voiceObj.name;
        this.ttsPipeline = 'browser';
        this.notifyState();
    }

    /**
     * Get all available system voices including Studio Neural AI options
     */
    getAvailableVoices(targetLang = null) {
        const list = [];

        // 1. Studio Neural AI Voices (ChatGPT / Gemini Quality)
        list.push(
            { name: '✨ Shivi Neural - Nova (Ultra-Realistic AI)', voiceURI: 'neural_nova', lang: 'en-US', isNeural: true },
            { name: '✨ Shivi Neural - Shimmer (Warm Conversational AI)', voiceURI: 'neural_shimmer', lang: 'en-US', isNeural: true },
            { name: '✨ Shivi Neural - Alloy (Balanced Natural AI)', voiceURI: 'neural_alloy', lang: 'en-US', isNeural: true },
            { name: '✨ Shivi Neural - Echo (Expressive Studio AI)', voiceURI: 'neural_echo', lang: 'en-US', isNeural: true }
        );

        // 2. High-Definition Natural Web Voices from Browser (Pipeline A)
        if (this.synth) {
            const rawVoices = this.synth.getVoices ? this.synth.getVoices() : [];
            const sorted = [...rawVoices].sort((a, b) => {
                const aNat = (a.name.includes('Natural') || a.name.includes('Online') || a.name.includes('Enhanced') || a.name.includes('Google')) ? 1 : 0;
                const bNat = (b.name.includes('Natural') || b.name.includes('Online') || b.name.includes('Enhanced') || b.name.includes('Google')) ? 1 : 0;
                return bNat - aNat;
            });
            list.push(...sorted);
        }

        return list;
    }

    /**
     * Speech-to-Text Recognition setup
     */
    initRecognition() {
        if (typeof window === 'undefined') return;
        const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (!SpeechRec) return;

        try {
            this.recognition = new SpeechRec();
            this.recognition.continuous = true;
            this.recognition.interimResults = true;
            this.recognition.maxAlternatives = 3;
            this.recognition.lang = (this.activeLanguageConfig && this.activeLanguageConfig.sttCode) || 'en-IN';
        } catch (err) {
            console.warn('[VoiceService] SpeechRecognition init warning:', err);
        }
    }

    /**
     * Subscribe to voice state updates
     */
    subscribe(callback) {
        if (typeof callback === 'function') {
            this.stateListeners.add(callback);
            callback(this.getState());
            return () => this.stateListeners.delete(callback);
        }
        return () => {};
    }

    notifyState() {
        const state = this.getState();
        this.stateListeners.forEach(cb => {
            try { cb(state); } catch (e) { console.error(e); }
        });
        if (this.isContinuousMode && this.continuousCallbacks && this.continuousCallbacks.onStateChange) {
            try { this.continuousCallbacks.onStateChange(this.conversationState, state); } catch (e) { console.error(e); }
        }
    }

    getState() {
        return {
            isVoiceEnabled: this.isVoiceEnabled,
            isSpeaking: this.isSpeaking,
            isListening: this.isListening,
            isContinuousMode: this.isContinuousMode,
            conversationState: this.conversationState,
            currentLanguage: this.currentLanguage,
            isMicMuted: this.isMicMuted,
            currentlySpeakingMsgId: this.currentlySpeakingMsgId,
            selectedVoice: this.selectedVoice ? this.selectedVoice.name : null,
            selectedVoiceKey: this.selectedVoiceKey,
            hasVoiceSupport: !!this.synth,
            hasRecognitionSupport: !!(typeof window !== 'undefined' && (window.SpeechRecognition || window.webkitSpeechRecognition))
        };
    }

    setConversationState(state) {
        this.conversationState = state;
        this.notifyState();
    }

    /**
     * Clean markdown, code snippets, symbols & URLs for natural conversational speech
     */
    cleanTextForSpeech(text) {
        if (!text) return '';
        return String(text)
            // Replace fenced code blocks
            .replace(/```[\s\S]*?```/g, ' I have shared the code snippet in your chat. ')
            // Inline code
            .replace(/`([^`]+)`/g, '$1')
            // Markdown links & images: keep readable label only
            .replace(/!\[([^\]]*)\]\([^)]+\)/g, '$1')
            .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
            // Plain URLs
            .replace(/https?:\/\/\S+/g, '')
            // Tables and pipes
            .replace(/\|+/g, ' ')
            // Strip emojis & pictographs
            .replace(/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\uFE0F\u200D]/gu, '')
            // Strip Markdown punctuation markers (*, #, _, ~, `, >, [ , ])
            .replace(/[\*#_~`>\[\]]/g, ' ')
            // Bullet prefixes
            .replace(/^\s*[-+•✦■►]\s+/gm, ' ')
            .replace(/[•✦■►]/g, ' ')
            // Normalize spacing
            .replace(/\s*--\s*/g, ', ')
            .replace(/\s+/g, ' ')
            .trim();
    }

    /**
     * DUAL-PIPELINE SPEAK CONTROLLER:
     * Attempts Studio Neural Cloud AI TTS first; if unavailable/times out, seamlessly falls back to Pipeline A (Browser Natural)
     */
    async speak(text, onEndCallback, msgId = null) {
        if (!this.isVoiceEnabled || !text) {
            if (onEndCallback) onEndCallback();
            return;
        }

        this.stop(); // Stop any previous speech

        const plainText = this.cleanTextForSpeech(text);
        if (!plainText) {
            if (onEndCallback) onEndCallback();
            return;
        }

        this.currentlySpeakingMsgId = msgId;

        // Determine if Cloud Neural AI should be used
        const isNeuralCloud = this.selectedVoiceKey && this.selectedVoiceKey.startsWith('neural_');
        const shouldAttemptCloud = isNeuralCloud || this.ttsPipeline === 'dual';

        if (shouldAttemptCloud) {
            const neuralVoiceName = isNeuralCloud ? this.selectedVoiceKey.replace('neural_', '') : 'nova';
            const cloudSuccess = await this.speakNeuralCloud(plainText, neuralVoiceName, onEndCallback, msgId);
            if (cloudSuccess) {
                return;
            }
            // Seamless zero-latency fallback to Pipeline A
        }

        // PIPELINE A: NATURAL BROWSER NEURAL VOICE FALLBACK (100% Free)
        this.speakBrowserNatural(plainText, onEndCallback, msgId);
    }

    /**
     * PIPELINE B: Studio Neural Cloud AI Audio Synthesis
     */
    async speakNeuralCloud(text, voiceName, onEndCallback, msgId) {
        if (typeof fetch === 'undefined') return false;

        const controller = new AbortController();
        this.activeTtsAbortController = controller;
        const timeoutId = setTimeout(() => controller.abort(), 3500); // 3.5s fast timeout to prevent waiting

        try {
            const res = await fetch('/api/tts', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    text: text,
                    voice: voiceName || 'nova',
                    speed: 1.02
                }),
                signal: controller.signal
            });

            clearTimeout(timeoutId);
            this.activeTtsAbortController = null;

            if (!res.ok) return false;

            const contentType = res.headers.get('content-type') || '';
            if (contentType.includes('application/json')) {
                const data = await res.json().catch(() => ({}));
                if (data.fallback) {
                    return false; // Server signaled to use Pipeline A
                }
            }

            if (!contentType.includes('audio')) {
                return false;
            }

            const blob = await res.blob();
            if (!blob || blob.size < 100) return false;

            if (!this.audioPlayer) {
                this.audioPlayer = new Audio();
            }

            if (this.currentAudioUrl) {
                URL.revokeObjectURL(this.currentAudioUrl);
            }
            this.currentAudioUrl = URL.createObjectURL(blob);
            this.audioPlayer.src = this.currentAudioUrl;

            return new Promise((resolve) => {
                this.isSpeaking = true;
                this.setConversationState('speaking');

                this.audioPlayer.onplay = () => {
                    this.isSpeaking = true;
                    this.setConversationState('speaking');
                    this.notifyState();
                };

                this.audioPlayer.onended = () => {
                    this.isSpeaking = false;
                    this.currentlySpeakingMsgId = null;
                    if (this.currentAudioUrl) {
                        URL.revokeObjectURL(this.currentAudioUrl);
                        this.currentAudioUrl = null;
                    }
                    this.notifyState();
                    if (onEndCallback) onEndCallback();
                    resolve(true);
                };

                this.audioPlayer.onerror = (e) => {
                    console.warn('[VoiceService] Cloud audio playback notice, switching to Pipeline A:', e);
                    this.isSpeaking = false;
                    this.currentlySpeakingMsgId = null;
                    if (this.currentAudioUrl) {
                        URL.revokeObjectURL(this.currentAudioUrl);
                        this.currentAudioUrl = null;
                    }
                    this.notifyState();
                    resolve(false);
                };

                this.audioPlayer.play().catch(playErr => {
                    console.warn('[VoiceService] Audio playback start notice:', playErr);
                    resolve(false);
                });
            });

        } catch (err) {
            clearTimeout(timeoutId);
            this.activeTtsAbortController = null;
            return false;
        }
    }

    /**
     * PIPELINE A: NATURAL BROWSER NEURAL VOICE SYNTHESIS (100% Free)
     */
    speakBrowserNatural(plainText, onEndCallback, msgId) {
        if (!this.synth) {
            if (onEndCallback) onEndCallback();
            return;
        }

        const chunks = splitTextIntoSpeechChunks(plainText, 150);
        if (chunks.length === 0) {
            if (onEndCallback) onEndCallback();
            return;
        }

        // Strict turn-taking: abort recognition BEFORE calling speechSynthesis.speak()
        this.isAiSpeaking = true;
        this.isSpeaking = true;
        this.abortListening();

        const token = ++this.speechSessionToken;
        const cfg = this.activeLanguageConfig || resolveVoiceLanguageConfig(this.currentLanguage);
        const bestVoice = (this.selectedVoice && !String(this.selectedVoiceKey).startsWith('neural_'))
            ? this.selectedVoice
            : getBestNaturalVoice(this.synth, cfg.ttsFallbacks, this.cachedVoices);

        this.currentlySpeakingMsgId = msgId;
        this.setConversationState('speaking');
        this.startKeepAlive();

        const speakChunkAt = (chunkIdx) => {
            if (token !== this.speechSessionToken) return;
            if (chunkIdx >= chunks.length) {
                this.clearKeepAlive();
                this.currentUtterance = null;
                this.currentlySpeakingMsgId = null;
                this.isSpeaking = false;
                this.isAiSpeaking = false;
                this.notifyState();
                if (onEndCallback) onEndCallback();
                return;
            }

            try {
                const utterance = new SpeechSynthesisUtterance(chunks[chunkIdx]);
                if (bestVoice) utterance.voice = bestVoice;
                utterance.lang = cfg.sttCode || this.currentLanguage || 'en-IN';
                utterance.rate = 1.0;
                utterance.pitch = 1.0;
                this.currentUtterance = utterance;

                utterance.onstart = () => {
                    if (token !== this.speechSessionToken) return;
                    this.isSpeaking = true;
                    this.isAiSpeaking = true;
                    this.setConversationState('speaking');
                    this.notifyState();
                };

                const advance = () => {
                    if (token !== this.speechSessionToken) return;
                    speakChunkAt(chunkIdx + 1);
                };

                utterance.onend = advance;
                utterance.onerror = advance;
                this.synth.speak(utterance);
            } catch (err) {
                console.warn('[VoiceService] Browser speech chunk error:', err);
                this.clearKeepAlive();
                this.isSpeaking = false;
                this.isAiSpeaking = false;
                this.currentlySpeakingMsgId = null;
                this.notifyState();
                if (onEndCallback) onEndCallback(err);
            }
        };

        speakChunkAt(0);
    }

    startKeepAlive() {
        this.clearKeepAlive();
        this.keepAliveTimer = setInterval(() => {
            if (this.isSpeaking && this.synth && this.synth.speaking) {
                this.synth.pause();
                this.synth.resume();
            } else {
                this.clearKeepAlive();
            }
        }, 10000);
    }

    clearKeepAlive() {
        if (this.keepAliveTimer) {
            clearInterval(this.keepAliveTimer);
            this.keepAliveTimer = null;
        }
    }

    /**
     * Stop active audio playback immediately across both pipelines
     */
    stop() {
        this.speechSessionToken++;
        this.clearKeepAlive();

        // 1. Stop Cloud Audio Player
        if (this.audioPlayer) {
            try {
                this.audioPlayer.pause();
                this.audioPlayer.currentTime = 0;
                this.audioPlayer.removeAttribute('src');
            } catch (e) {}
        }
        if (this.currentAudioUrl) {
            try {
                URL.revokeObjectURL(this.currentAudioUrl);
            } catch (e) {}
            this.currentAudioUrl = null;
        }
        if (this.activeTtsAbortController) {
            try {
                this.activeTtsAbortController.abort();
            } catch (e) {}
            this.activeTtsAbortController = null;
        }

        // 2. Stop Browser SpeechSynthesis
        if (this.synth && typeof this.synth.cancel === 'function') {
            try {
                this.synth.cancel();
            } catch (err) {
                console.warn('[VoiceService] Cancel warning:', err);
            }
        }

        this.isSpeaking = false;
        this.isAiSpeaking = false;
        this.currentlySpeakingMsgId = null;
        this.currentUtterance = null;
        this.notifyState();
    }

    /**
     * User interruption / barge-in: Stops Shivi immediately and arms listening
     */
    interruptBotSpeech() {
        this.stop();
        this.isAIProcessing = false;
        if (this.isContinuousMode && !this.isMicMuted) {
            this.setConversationState('listening');
            this.startContinuousListening();
        }
    }

    /**
     * Toggle voice read aloud state
     */
    toggleVoice(state) {
        this.isVoiceEnabled = state !== undefined ? !!state : !this.isVoiceEnabled;
        if (!this.isVoiceEnabled) {
            this.stop();
        }
        // Persist strictly to MongoDB via API (Zero client-side localStorage)
        try {
            fetch('/api/users/preferences', {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ voiceEnabled: this.isVoiceEnabled })
            }).catch(() => {});
        } catch (e) {}
        this.notifyState();
        return this.isVoiceEnabled;
    }

    // =========================================================================
    // 🎙️ GEMINI / CHATGPT STYLE CONTINUOUS LIVE VOICE CONVERSATION MODE
    // =========================================================================

    /**
     * Start the hands-free two-way conversation mode
     */
    startContinuousMode(callbacks = {}) {
        this.isContinuousMode = true;
        this.isMicMuted = false;
        this.continuousCallbacks = callbacks;
        this.stop(); // Stop any pending speech

        this.startContinuousListening();
    }

    /**
     * Arm the microphone listener for continuous conversation
     * Never cuts off mid-sentence; uses 2.8s silence debouncer
     */
    startContinuousListening() {
        if (!this.isContinuousMode || this.isMicMuted || this.isAiSpeaking || this.isAIProcessing) return;

        if (this.restartRecognitionTimeout) {
            clearTimeout(this.restartRecognitionTimeout);
            this.restartRecognitionTimeout = null;
        }

        if (!this.recognition) {
            this.initRecognition();
        }

        if (!this.recognition) {
            if (this.continuousCallbacks && this.continuousCallbacks.onError) {
                this.continuousCallbacks.onError(new Error('Speech recognition is not supported in this browser.'));
            }
            return;
        }

        const cfg = this.activeLanguageConfig || resolveVoiceLanguageConfig(this.currentLanguage);
        this.fullTranscript = this.committedTranscript || '';
        this.isAIProcessing = false;
        this.setConversationState('listening');

        this.recognition.continuous = true;
        this.recognition.interimResults = true;
        this.recognition.maxAlternatives = 3;
        this.recognition.lang = cfg.sttCode;

        this.recognition.onstart = () => {
            this.isListening = true;
            this.setConversationState('listening');
        };

        this.recognition.onresult = (event) => {
            if (this.isAIProcessing || this.isAiSpeaking || this.isMuted || this.isMicMuted) return;

            if (this.silenceTimer) clearTimeout(this.silenceTimer);

            let finalChunk = '';
            let interimChunk = '';

            for (let i = 0; i < event.results.length; i++) {
                const piece = pickBestRecognitionAlternative(event.results[i]);
                if (event.results[i].isFinal) {
                    finalChunk += piece + ' ';
                } else {
                    interimChunk += piece;
                }
            }

            const combined = `${this.committedTranscript} ${finalChunk} ${interimChunk}`.replace(/\s+/g, ' ').trim();
            if (!combined) return;

            this.fullTranscript = combined;

            if (this.continuousCallbacks && this.continuousCallbacks.onTranscriptUpdate) {
                this.continuousCallbacks.onTranscriptUpdate(this.fullTranscript, false);
            }

            this.silenceTimer = setTimeout(() => {
                const finalSpokenText = (this.fullTranscript || '').trim();
                if (finalSpokenText && this.isContinuousMode && !this.isMicMuted && !this.isAIProcessing && !this.isAiSpeaking) {
                    this.commitCurrentTranscriptNow(finalSpokenText);
                }
            }, 1500);
        };

        this.recognition.onerror = (event) => {
            const errType = event && event.error;
            if (errType === 'not-allowed' || errType === 'service-not-allowed') {
                this.isMicMuted = true;
                this.isListening = false;
                this.setConversationState('paused');
                if (this.continuousCallbacks && this.continuousCallbacks.onError) {
                    this.continuousCallbacks.onError(new Error('Microphone access blocked. Allow Microphone permission in browser settings.'));
                }
                return;
            }
            if (errType === 'no-speech' || errType === 'aborted') {
                return;
            }
            console.warn('[Continuous Voice] Recognition notice:', errType);
        };

        this.recognition.onend = () => {
            if (this.silenceTimer) clearTimeout(this.silenceTimer);
            this.isListening = false;
            if (this.fullTranscript && !this.isAIProcessing && !this.isAiSpeaking) {
                this.committedTranscript = this.fullTranscript;
            }

            if (this.isContinuousMode && !this.isMicMuted && !this.isAIProcessing && !this.isAiSpeaking) {
                this.scheduleContinuousRestart(250);
            }
        };

        try {
            this.recognition.start();
        } catch (err) {
            console.warn('[Continuous Voice] Start notice:', err);
            if (this.isContinuousMode && !this.isMicMuted && !this.isAIProcessing && !this.isAiSpeaking) {
                this.scheduleContinuousRestart(250);
            }
        }
    }

    scheduleContinuousRestart(delayMs = 250) {
        if (!this.isContinuousMode || this.isMicMuted || this.isAIProcessing || this.isAiSpeaking) return;
        if (this.restartRecognitionTimeout) clearTimeout(this.restartRecognitionTimeout);

        this.restartRecognitionTimeout = setTimeout(() => {
            if (this.isContinuousMode && !this.isMicMuted && !this.isSpeaking && !this.isAiSpeaking && !this.isAIProcessing) {
                this.startContinuousListening();
            }
        }, delayMs);
    }

    abortListening() {
        if (this.silenceTimer) { clearTimeout(this.silenceTimer); this.silenceTimer = null; }
        if (this.restartRecognitionTimeout) { clearTimeout(this.restartRecognitionTimeout); this.restartRecognitionTimeout = null; }
        if (this.recognition) {
            try {
                if (typeof this.recognition.abort === 'function') this.recognition.abort();
                else this.recognition.stop();
            } catch (err) {}
        }
        this.isListening = false;
        this.notifyState();
    }

    /**
     * Instantly commit user speech after silence debounce or manual trigger
     */
    commitCurrentTranscriptNow(forcedText = null) {
        if (this.silenceTimer) {
            clearTimeout(this.silenceTimer);
            this.silenceTimer = null;
        }
        if (this.isAIProcessing || this.isAiSpeaking) return;

        const textToSubmit = (forcedText || this.fullTranscript || '').trim();
        if (!textToSubmit) return;

        this.isAIProcessing = true;
        this.committedTranscript = '';
        this.fullTranscript = '';
        this.abortListening();
        this.setConversationState('thinking');

        if (this.continuousCallbacks && this.continuousCallbacks.onUserMessage) {
            this.continuousCallbacks.onUserMessage(textToSubmit);
        }
    }

    handleContinuousSpeechCommitted(finalSpeech) {
        this.commitCurrentTranscriptNow(finalSpeech);
    }

    /**
     * Called when Shivi finishes speaking her answer in continuous mode
     */
    onAiResponseFinished() {
        this.isAIProcessing = false;
        this.isAiSpeaking = false;
        this.committedTranscript = '';
        this.fullTranscript = '';
        if (this.echoDelayTimer) clearTimeout(this.echoDelayTimer);
        if (!this.isContinuousMode || this.isMicMuted) return;

        // 350ms echo-prevention delay so speaker output fades before mic reopens
        this.echoDelayTimer = setTimeout(() => {
            if (this.isContinuousMode && !this.isMicMuted && !this.isAIProcessing && !this.isAiSpeaking) {
                this.setConversationState('listening');
                this.startContinuousListening();
            }
        }, 350);
    }

    /**
     * Toggle Mute / Pause in Continuous Mode
     */
    toggleMute() {
        this.isMicMuted = !this.isMicMuted;
        if (this.isMicMuted) {
            this.stopListening();
            this.setConversationState('paused');
        } else {
            this.setConversationState('listening');
            this.startContinuousListening();
        }
        return this.isMicMuted;
    }

    toggleMicMute() {
        return this.toggleMute();
    }

    pauseContinuousMode() {
        this.isMicMuted = true;
        this.stopListening();
        this.stop();
        this.setConversationState('paused');
    }

    resumeContinuousListening() {
        this.isMicMuted = false;
        this.setConversationState('listening');
        this.startContinuousListening();
    }

    /**
     * End continuous voice conversation mode
     */
    stopContinuousMode() {
        this.isContinuousMode = false;
        this.isMicMuted = false;
        if (this.silenceTimer) {
            clearTimeout(this.silenceTimer);
            this.silenceTimer = null;
        }
        if (this.restartRecognitionTimeout) {
            clearTimeout(this.restartRecognitionTimeout);
            this.restartRecognitionTimeout = null;
        }
        this.stopListening();
        this.stop();
        this.setConversationState('idle');
        this.continuousCallbacks = null;
    }

    // =========================================================================
    // 🎤 SINGLE-SHOT LISTENING (For standard chat input mic button)
    // =========================================================================

    startListening({ onResult, onFinal, onStart, onEnd, onError, autoSendOnPause = true } = {}) {
        this.stop();

        if (!this.recognition) {
            this.initRecognition();
        }

        if (!this.recognition) {
            if (onError) onError(new Error('Speech recognition not supported in this browser.'));
            return;
        }

        let accumulatedTranscript = '';
        this.recognition.lang = this.currentLanguage || 'en-US';

        this.recognition.onstart = () => {
            this.isListening = true;
            this.notifyState();
            if (onStart) onStart();
        };

        this.recognition.onresult = (event) => {
            let interimTranscript = '';
            for (let i = event.resultIndex; i < event.results.length; i++) {
                const part = event.results[i][0].transcript;
                if (event.results[i].isFinal) {
                    accumulatedTranscript += (accumulatedTranscript ? ' ' : '') + part;
                } else {
                    interimTranscript += part;
                }
            }

            const currentTotal = (accumulatedTranscript + (interimTranscript ? ' ' + interimTranscript : '')).trim();

            if (onResult) {
                onResult(currentTotal, interimTranscript);
            }

            if (autoSendOnPause && currentTotal.length > 2) {
                if (this.silenceTimer) clearTimeout(this.silenceTimer);
                this.silenceTimer = setTimeout(() => {
                    if (this.isListening && onFinal) {
                        this.stopListening();
                        onFinal(currentTotal);
                    }
                }, 1800);
            }
        };

        this.recognition.onerror = (event) => {
            if (this.silenceTimer) clearTimeout(this.silenceTimer);
            this.isListening = false;
            this.notifyState();
            if (onError) onError(event);
        };

        this.recognition.onend = () => {
            if (this.silenceTimer) clearTimeout(this.silenceTimer);
            this.isListening = false;
            this.notifyState();
            if (onEnd) onEnd(accumulatedTranscript.trim());
        };

        try {
            this.recognition.start();
        } catch (err) {
            console.warn('[VoiceService] Recognition start warning:', err);
        }
    }

    stopListening() {
        if (this.silenceTimer) {
            clearTimeout(this.silenceTimer);
            this.silenceTimer = null;
        }
        if (this.recognition && this.isListening) {
            try {
                this.recognition.stop();
            } catch (err) {}
        }
        this.isListening = false;
        this.notifyState();
    }
}

// Universal instantiation
const voiceService = new VoiceService();

if (typeof window !== 'undefined') {
    window.SHIVI_VOICE_LANGUAGES = SHIVI_VOICE_LANGUAGES;
    window.resolveVoiceLanguageConfig = resolveVoiceLanguageConfig;
    window.splitTextIntoSpeechChunks = splitTextIntoSpeechChunks;
    window.pickBestRecognitionAlternative = pickBestRecognitionAlternative;
    window.ContinuousVoiceCallEngine = ContinuousVoiceCallEngine;
    window.getBestNaturalVoice = getBestNaturalVoice;
    window.VoiceService = VoiceService;
    window.voiceService = voiceService;
}

if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        SHIVI_VOICE_LANGUAGES,
        resolveVoiceLanguageConfig,
        splitTextIntoSpeechChunks,
        pickBestRecognitionAlternative,
        ContinuousVoiceCallEngine,
        VoiceService,
        voiceService,
        getBestNaturalVoice
    };
}

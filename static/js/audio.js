// Audio capture (MediaRecorder + SpeechRecognition + AnalyserNode) & TTS playback

export function formatDuration(seconds) {
  if (!Number.isFinite(seconds) || seconds < 0) return "0:00";
  const total = Math.floor(seconds);
  const m = Math.floor(total / 60);
  const s = total % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
}

export class VoiceRecorder {
  constructor({ onLevel, onTick, onTranscript, onComplete, onBlocked }) {
    this.onLevel = onLevel;
    this.onTick = onTick;
    this.onTranscript = onTranscript;
    this.onComplete = onComplete;
    this.onBlocked = onBlocked;

    this.isRecording = false;
    this.mediaRecorder = null;
    this.recognition = null;
    this.stream = null;
    this.audioCtx = null;
    this.analyser = null;
    this.micData = null;
    this.rafId = null;
    this.timerId = null;
    this.startTime = 0;
    this.recordedChunks = [];
    this.liveTranscript = "";
    this.usingSpeechOnly = false;
  }

  async start(lang = "") {
    if (this.isRecording) return;
    this.liveTranscript = "";
    this.recordedChunks = [];
    this.usingSpeechOnly = false;

    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRec) {
      try {
        this.recognition = new SpeechRec();
        this.recognition.lang = lang || "en-IN";
        this.recognition.interimResults = true;
        this.recognition.onresult = (evt) => {
          this.liveTranscript = Array.from(evt.results)
            .map((r) => r[0].transcript)
            .join(" ")
            .trim();
          this.onTranscript?.(this.liveTranscript);
        };
        this.recognition.start();
      } catch (_) {
        this.recognition = null;
      }
    }

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      if (this.recognition) {
        this.usingSpeechOnly = true;
        this.isRecording = true;
        this._startTimer();
        this.recognition.onend = () => {
          if (!this.isRecording) return;
          this._cleanup();
          this.onComplete?.({ audioBlob: null, transcriptHint: this.liveTranscript });
        };
        return;
      }
      this.onBlocked?.(new Error("Microphone API unavailable"));
      return;
    }

    try {
      this.stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      try {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        this.audioCtx = new AudioCtx();
        const source = this.audioCtx.createMediaStreamSource(this.stream);
        this.analyser = this.audioCtx.createAnalyser();
        this.analyser.fftSize = 128;
        source.connect(this.analyser);
        this.micData = new Uint8Array(this.analyser.frequencyBinCount);
      } catch (_) {
        this.analyser = null;
      }

      this.mediaRecorder = new MediaRecorder(this.stream);
      this.mediaRecorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) this.recordedChunks.push(e.data);
      };
      this.mediaRecorder.onstop = () => {
        const blob = this.recordedChunks.length
          ? new Blob(this.recordedChunks, { type: "audio/webm" })
          : null;
        const transcriptHint = this.liveTranscript;
        this._cleanup();
        this.onComplete?.({ audioBlob: blob, transcriptHint });
      };

      this.mediaRecorder.start();
      this.isRecording = true;
      this._startTimer();
      this._startMeter();
    } catch (err) {
      this._cleanup();
      this.onBlocked?.(err);
    }
  }

  stop() {
    if (!this.isRecording) return;
    this.isRecording = false;
    this._stopTimersAndMeter();

    if (this.recognition) {
      try {
        this.recognition.stop();
      } catch (_) {}
    }

    if (this.usingSpeechOnly) {
      const hint = this.liveTranscript;
      this._cleanup();
      this.onComplete?.({ audioBlob: null, transcriptHint: hint });
      return;
    }

    if (this.mediaRecorder && this.mediaRecorder.state !== "inactive") {
      try {
        this.mediaRecorder.stop();
      } catch (_) {
        this._cleanup();
        this.onComplete?.({ audioBlob: null, transcriptHint: this.liveTranscript });
      }
    } else {
      this._cleanup();
      this.onComplete?.({ audioBlob: null, transcriptHint: this.liveTranscript });
    }
  }

  cancel() {
    this.isRecording = false;
    this._stopTimersAndMeter();
    if (this.mediaRecorder) {
      this.mediaRecorder.onstop = null;
      if (this.mediaRecorder.state !== "inactive") {
        try {
          this.mediaRecorder.stop();
        } catch (_) {}
      }
    }
    this._cleanup();
  }

  _startTimer() {
    this.startTime = Date.now();
    this.onTick?.("0:00");
    this.timerId = window.setInterval(() => {
      const elapsed = Math.floor((Date.now() - this.startTime) / 1000);
      this.onTick?.(formatDuration(elapsed));
    }, 500);
  }

  _startMeter() {
    const prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReduced || !this.analyser || !this.micData) {
      this.onLevel?.(0);
      return;
    }
    const loop = () => {
      if (!this.isRecording || !this.analyser) return;
      this.analyser.getByteFrequencyData(this.micData);
      let sum = 0;
      for (let i = 0; i < this.micData.length; i += 1) {
        sum += this.micData[i];
      }
      const avg = sum / (this.micData.length * 255);
      const level = Math.min(1, Math.max(0, avg * 2.2));
      this.onLevel?.(level);
      this.rafId = window.requestAnimationFrame(loop);
    };
    this.rafId = window.requestAnimationFrame(loop);
  }

  _stopTimersAndMeter() {
    if (this.timerId) {
      window.clearInterval(this.timerId);
      this.timerId = null;
    }
    if (this.rafId) {
      window.cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
    this.onLevel?.(0);
  }

  _cleanup() {
    this.isRecording = false;
    this._stopTimersAndMeter();
    if (this.recognition) {
      try {
        this.recognition.onresult = null;
        this.recognition.onend = null;
        this.recognition.stop();
      } catch (_) {}
      this.recognition = null;
    }
    if (this.audioCtx) {
      try {
        this.audioCtx.close();
      } catch (_) {}
      this.audioCtx = null;
      this.analyser = null;
    }
    if (this.stream) {
      this.stream.getTracks().forEach((t) => t.stop());
      this.stream = null;
    }
    this.mediaRecorder = null;
  }
}

export class AnswerAudioController {
  constructor(audioEl, { onStateChange } = {}) {
    this.audio = audioEl;
    this.onStateChange = onStateChange;
    this.playbackRate = 1;
    this.fallbackText = "";
    this.fallbackLang = "en-IN";
    this.isSpeakingFallback = false;

    const notify = () => this._emit();
    this.audio.addEventListener("play", notify);
    this.audio.addEventListener("pause", notify);
    this.audio.addEventListener("ended", notify);
    this.audio.addEventListener("timeupdate", notify);
    this.audio.addEventListener("loadedmetadata", notify);
  }

  load({ audioUrl, text, lang, autoplay = true }) {
    this.stop();
    this.fallbackText = text || "";
    this.fallbackLang = lang || "en-IN";

    if (audioUrl) {
      this.audio.src = audioUrl;
      this.audio.playbackRate = this.playbackRate;
      this._emit();
      if (autoplay) {
        this.audio.play().catch(() => {
          this._emit();
        });
      }
    } else {
      this.audio.removeAttribute("src");
      this.audio.load();
      this._emit();
      if (autoplay && this.fallbackText) {
        this._speakFallback();
      }
    }
  }

  togglePlay() {
    if (this.audio.src) {
      if (this.audio.paused) {
        this.audio.playbackRate = this.playbackRate;
        this.audio.play().catch(() => {});
      } else {
        this.audio.pause();
      }
    } else if (this.fallbackText) {
      if (this.isSpeakingFallback) {
        this._stopFallback();
      } else {
        this._speakFallback();
      }
    }
  }

  replay() {
    if (this.audio.src) {
      this.audio.currentTime = 0;
      this.audio.playbackRate = this.playbackRate;
      this.audio.play().catch(() => {});
    } else if (this.fallbackText) {
      this._speakFallback();
    }
  }

  toggleSpeed() {
    this.playbackRate = this.playbackRate === 1 ? 0.75 : 1;
    this.audio.playbackRate = this.playbackRate;
    if (this.isSpeakingFallback) {
      this._speakFallback();
    }
    this._emit();
    return this.playbackRate;
  }

  seekRatio(ratio) {
    if (!this.audio.src || !Number.isFinite(this.audio.duration) || this.audio.duration <= 0) return;
    const clamped = Math.min(1, Math.max(0, ratio));
    this.audio.currentTime = clamped * this.audio.duration;
    this._emit();
  }

  stop() {
    if (this.audio.src) {
      this.audio.pause();
      this.audio.currentTime = 0;
    }
    this._stopFallback();
    this._emit();
  }

  _speakFallback() {
    if (!("speechSynthesis" in window) || !this.fallbackText) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(this.fallbackText);
    utter.lang = this.fallbackLang || "en-IN";
    utter.rate = this.playbackRate;
    this.isSpeakingFallback = true;
    utter.onend = () => {
      this.isSpeakingFallback = false;
      this._emit();
    };
    utter.onerror = () => {
      this.isSpeakingFallback = false;
      this._emit();
    };
    window.speechSynthesis.speak(utter);
    this._emit();
  }

  _stopFallback() {
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    this.isSpeakingFallback = false;
  }

  _emit() {
    const hasSrc = Boolean(this.audio.getAttribute("src"));
    const playing = hasSrc
      ? !this.audio.paused && !this.audio.ended
      : this.isSpeakingFallback;
    const duration = hasSrc && Number.isFinite(this.audio.duration) ? this.audio.duration : 0;
    const currentTime = hasSrc ? this.audio.currentTime || 0 : 0;
    this.onStateChange?.({
      hasSrc,
      playing,
      duration,
      currentTime,
      playbackRate: this.playbackRate,
    });
  }
}

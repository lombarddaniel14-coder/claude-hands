"""Speech to text for Claude Hands. Self-contained: Whisper on an Intel GPU through OpenVINO when there is
one (fast: about 0.3-0.7 s per command on an Arc iGPU), otherwise faster-whisper on the CPU (or an NVIDIA GPU).

Models live in CLAUDEHANDS_SPEECH_MODELS (default %USERPROFILE%\\.claudehands\\models) and download the
first time they are needed:
    GPU:  OpenVINO/whisper-large-v3-turbo-int8-ov   (about 1 GB, Hugging Face)
    CPU:  faster-whisper "base.en"                   (about 150 MB)

text(audio) takes 16 kHz mono float32 and returns what was said ("" for silence: Whisper invents words
on silence, so only the speech part, found by a voice detector, is ever transcribed).
"""
from __future__ import annotations

import os
import sys
import time
import types

import numpy as np

SR = 16000
GPU_REPOS = {
    "large-v3-turbo": "OpenVINO/whisper-large-v3-turbo-int8-ov",
    "distil-large-v3": "OpenVINO/distil-whisper-large-v3-int8-ov",
    "small.en": "OpenVINO/whisper-small.en-int8-ov",
    "base.en": "OpenVINO/whisper-base.en-int8-ov",
}
_REQUIRED = ("openvino_encoder_model.bin", "openvino_decoder_model.bin", "openvino_tokenizer.xml", "openvino_detokenizer.xml")


def log(msg: str):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", file=sys.stderr, flush=True)


def models_dir() -> str:
    d = os.environ.get("CLAUDEHANDS_SPEECH_MODELS") or os.path.join(os.path.expanduser("~"), ".claudehands", "models")
    os.makedirs(d, exist_ok=True)
    return d


def _stub_pyav():
    """faster-whisper imports PyAV even though only microphone arrays are fed to it; where PyAV's DLLs
    cannot load (Smart App Control), a never-called stand-in keeps the import alive."""
    if "av" in sys.modules:
        return
    try:
        import av  # noqa: F401
    except Exception:
        stub = types.ModuleType("av")
        stub.__getattr__ = lambda _n: (_ for _ in ()).throw(RuntimeError("PyAV unavailable (stubbed)"))
        sys.modules["av"] = stub


_vad = None


def speech_bounds(audio):
    """(start, end) sample indexes around the speech in `audio`, or None if there is none."""
    global _vad
    if _vad is None:
        _stub_pyav()
        from faster_whisper.vad import VadOptions, get_speech_timestamps
        _vad = (VadOptions(min_silence_duration_ms=500, speech_pad_ms=250), get_speech_timestamps)
    opts, fn = _vad
    ts = fn(audio, opts)
    if not ts:
        return None
    return int(ts[0]["start"]), int(ts[-1]["end"])


class GpuEngine:
    kind = "gpu"

    def __init__(self, model: str):
        import openvino
        import openvino_genai as ov_genai
        if "GPU" not in openvino.Core().available_devices:
            raise RuntimeError("no Intel GPU visible to OpenVINO")
        path = os.path.join(models_dir(), GPU_REPOS[model].split("/")[1])
        if not all(os.path.exists(os.path.join(path, f)) for f in _REQUIRED):
            log(f"downloading {GPU_REPOS[model]} (one time, about 1 GB)")
            from huggingface_hub import snapshot_download
            snapshot_download(GPU_REPOS[model], local_dir=path)
        self.pipe = ov_genai.WhisperPipeline(path, "GPU", CACHE_DIR=os.path.join(models_dir(), "_gpu_cache"))
        self._kw = {} if ".en" in model else {"language": "<|en|>", "task": "transcribe"}
        self.label = f"Intel GPU - {model}"
        self._gen(np.zeros(SR, dtype=np.float32))          # warm-up: the first real pass is not the slow one
        speech_bounds(np.zeros(SR, dtype=np.float32))

    def _gen(self, audio, **kw):
        audio = np.ascontiguousarray(audio, dtype=np.float32)
        try:
            return self.pipe.generate(audio, **self._kw, **kw)
        except TypeError:
            return self.pipe.generate(audio.tolist(), **self._kw, **kw)

    def warm(self):
        self._gen(np.zeros(SR, dtype=np.float32))

    def text(self, audio) -> str:
        b = speech_bounds(audio)
        if b is None:
            return ""
        seg = audio[b[0]:b[1]]
        res = self._gen(seg, return_timestamps=len(seg) > 28 * SR)
        return " ".join(t.strip() for t in res.texts).strip()


class CpuEngine:
    kind = "cpu"

    def __init__(self, model: str):
        _stub_pyav()
        from faster_whisper import WhisperModel
        nvidia = os.path.exists(os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvml.dll"))
        self.m = None
        if nvidia:
            try:
                self.m = WhisperModel(model, device="cuda", compute_type="float16", download_root=models_dir())
                self.label = f"NVIDIA GPU - {model}"
            except Exception as e:  # noqa
                log(f"NVIDIA GPU unavailable ({e}); using the processor")
        if self.m is None:
            self.m = WhisperModel(model, device="cpu", compute_type="int8", cpu_threads=max(1, min(4, os.cpu_count() or 4)),
                                  download_root=models_dir())
            self.label = f"Processor - {model}"
        list(self.m.transcribe(np.zeros(SR, dtype=np.float32), language="en", vad_filter=True)[0])

    def warm(self):
        pass

    def text(self, audio) -> str:
        segs, _ = self.m.transcribe(audio, language="en", beam_size=2, condition_on_previous_text=False, vad_filter=True)
        return "".join(s.text for s in segs).strip()


def load_engine(kind: str = "auto", gpu_model: str = "large-v3-turbo", cpu_model: str = "base.en"):
    """The Intel GPU first (unless kind is "cpu"), the processor otherwise."""
    errors = []
    if kind in ("auto", "gpu"):
        try:
            return GpuEngine(gpu_model)
        except Exception as e:  # noqa
            errors.append(f"GPU: {type(e).__name__}: {e}")
            log("GPU engine unavailable: " + errors[-1][:300])
            if kind == "gpu":
                raise
    try:
        return CpuEngine(cpu_model)
    except Exception as e:  # noqa
        errors.append(f"CPU: {type(e).__name__}: {e}")
        raise RuntimeError("; ".join(errors))

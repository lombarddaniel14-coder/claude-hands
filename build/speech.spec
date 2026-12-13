# PyInstaller recipe for the speech worker (asr\asr_worker.py) as its own program, so a release needs no
# Python at all. build\build.ps1 runs it with the build environment's PyInstaller and points SPEECH_SITE
# at a speech environment's site-packages (requirements-speech.txt, the same Python version).
# The app finds the result at <install folder>\speech\Claude Hands Speech.exe (app\paths.py).
import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

ROOT = Path(SPECPATH).resolve().parent
SITE = os.environ.get("SPEECH_SITE", "")
if not os.path.isdir(SITE):
    raise SystemExit("SPEECH_SITE must name the speech environment's site-packages folder")
sys.path.append(SITE)          # after the build environment's own packages, so its build tools win

datas = (collect_data_files("faster_whisper") + collect_data_files("openvino")
         + collect_data_files("openvino_genai") + collect_data_files("openvino_tokenizers"))
binaries = (collect_dynamic_libs("ctranslate2") + collect_dynamic_libs("onnxruntime") + collect_dynamic_libs("openvino")
            + collect_dynamic_libs("openvino_genai") + collect_dynamic_libs("openvino_tokenizers"))

a = Analysis(
    [str(ROOT / "asr" / "asr_worker.py")],
    pathex=[str(ROOT / "asr")],
    datas=datas,
    binaries=binaries,
    hiddenimports=["engine", "openvino", "openvino_genai", "openvino_tokenizers", "faster_whisper.vad",
                   "sounddevice", "_sounddevice_data"],
    excludes=["av", "torch", "tensorflow", "jax", "paddle", "matplotlib", "pandas", "scipy", "PySide6", "shiboken6",
              "tkinter", "PIL", "IPython", "pytest", "openvino.tools", "openvino.frontend.pytorch",
              "openvino.frontend.tensorflow", "openvino.frontend.jax", "openvino.frontend.paddle", "openvino.frontend.onnx",
              "openvino_telemetry", "hf_xet", "unittest", "pydoc", "doctest"],
    noarchive=False,
)

# Speech reads OpenVINO's own model format on the CPU and the GPU: converters for other frameworks, the NPU
# (an 87 MB compiler), headers and link libraries are dead weight.
DROP = ("openvino_tensorflow_frontend", "openvino_tensorflow_lite_frontend", "openvino_paddle_frontend",
        "openvino_pytorch_frontend", "openvino_onnx_frontend", "openvino_jax_frontend", "openvino_c.dll",
        "openvino_intel_npu")
DROP_DIRS = ("openvino/include/", "hf_xet/")


def name(entry):
    return entry[0].replace("\\", "/").lower()


def keep(entry):
    n = name(entry)
    base = n.rsplit("/", 1)[-1]
    return not (any(base.startswith(d) for d in DROP) or base.endswith(".lib") or any(n.startswith(d) for d in DROP_DIRS))


# A DLL that a package keeps in its own folder also turns up loose at the top as a dependency: keep one.
in_packages = {name(e).rsplit("/", 1)[-1] for e in a.binaries if "/" in name(e)}
a.binaries = [e for e in a.binaries if keep(e) and not ("/" not in name(e) and name(e) in in_packages)]
a.datas = [e for e in a.datas if keep(e)]

pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Claude Hands Speech",
    console=True,              # it talks over stdin/stdout; the app starts it with no window
    icon=str(ROOT / "app" / "assets" / "icon.ico"),
    version=str(ROOT / "build" / "version.txt"),
)
coll = COLLECT(exe, a.binaries, a.datas, name="Claude Hands Speech")

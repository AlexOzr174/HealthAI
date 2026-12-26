"""Локальный runtime моделей: портативный Ollama и веса внутри каталога приложения."""
from __future__ import annotations

import json
import logging
import os
import platform
import shutil
import stat
import subprocess
import tarfile
import time
import zipfile
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urlparse

import requests

from core.config import apply_default_ollama_env, get_ollama_settings

_log = logging.getLogger(__name__)

ProgressCb = Optional[Callable[[int, str], None]]

_ROOT = Path(__file__).resolve().parent.parent
RUNTIME_DIR = _ROOT / "runtime" / "ollama"
MODELS_DIR = _ROOT / "models" / "ollama"
VISION_DIR = _ROOT / "models" / "vision"
VISION_WEIGHTS = VISION_DIR / "resnet50.pth"
LOG_PATH = _ROOT / "models" / "ollama-serve.log"
_PINNED_RELEASE = "v0.40.26"
_GITHUB_LATEST = "https://api.github.com/repos/ollama/ollama/releases/latest"

_serve_proc: Optional[subprocess.Popen] = None
_started_by_app = False


def _progress(cb: ProgressCb, percent: int, message: str) -> None:
    if cb:
        cb(max(0, min(100, int(percent))), message)
    _log.info("%s (%s%%)", message, percent)


def _host_port(base_url: str) -> tuple[str, int]:
    parsed = urlparse(base_url if "://" in base_url else f"http://{base_url}")
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 11435
    return host, port


def ollama_http_ok(base_url: str, timeout: float = 2.0) -> bool:
    try:
        response = requests.get(base_url.rstrip("/") + "/api/tags", timeout=timeout)
        return response.status_code == 200
    except Exception:
        return False


def _binary_name() -> str:
    return "ollama.exe" if os.name == "nt" else "ollama"


def bundled_ollama_path() -> Path:
    direct = RUNTIME_DIR / _binary_name()
    if direct.is_file():
        return direct
    extracted = RUNTIME_DIR / "extract" / _binary_name()
    if extracted.is_file():
        return extracted
    return direct


def find_ollama_binary() -> Optional[Path]:
    bundled = bundled_ollama_path()
    if bundled.is_file():
        return bundled
    found = shutil.which("ollama")
    if found:
        return Path(found)
    if os.name == "nt":
        local = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
        if local.is_file():
            return local
    return None


def _asset_name() -> str:
    system = platform.system().lower()
    machine = platform.machine().lower()
    arm = machine in ("arm64", "aarch64")
    if system == "darwin":
        return "ollama-darwin.tgz"
    if system == "linux":
        return "ollama-linux-arm64.tar.zst" if arm else "ollama-linux-amd64.tar.zst"
    if system == "windows":
        return "ollama-windows-arm64.zip" if arm else "ollama-windows-amd64.zip"
    raise RuntimeError(f"Неподдерживаемая платформа для портативного Ollama: {system} {machine}")


def _release_download_url(asset_name: str) -> str:
    try:
        response = requests.get(
            _GITHUB_LATEST,
            timeout=20,
            headers={"Accept": "application/vnd.github+json", "User-Agent": "HealthAI"},
        )
        response.raise_for_status()
        data = response.json()
        for asset in data.get("assets") or []:
            if asset.get("name") == asset_name and asset.get("browser_download_url"):
                return str(asset["browser_download_url"])
        tag = data.get("tag_name") or _PINNED_RELEASE
    except Exception as exc:
        _log.warning("Не удалось получить latest Ollama release: %s", exc)
        tag = _PINNED_RELEASE
    return f"https://github.com/ollama/ollama/releases/download/{tag}/{asset_name}"


def _download_file(url: str, dest: Path, cb: ProgressCb, start: int, end: int) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with requests.get(url, stream=True, timeout=60, headers={"User-Agent": "HealthAI"}) as response:
        response.raise_for_status()
        total = int(response.headers.get("Content-Length") or 0)
        done = 0
        with open(tmp, "wb") as handle:
            for chunk in response.iter_content(chunk_size=1024 * 256):
                if not chunk:
                    continue
                handle.write(chunk)
                done += len(chunk)
                if total > 0:
                    frac = done / total
                    _progress(cb, start + int((end - start) * frac), f"Скачивание {dest.name}: {int(frac * 100)}%")
    tmp.replace(dest)


def _extract_archive(archive: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    name = archive.name.lower()
    if name.endswith(".zip"):
        with zipfile.ZipFile(archive) as zf:
            zf.extractall(dest)
        return
    if name.endswith(".tgz") or name.endswith(".tar.gz"):
        with tarfile.open(archive, "r:gz") as tf:
            tf.extractall(dest)
        return
    if name.endswith(".tar.zst") or name.endswith(".tzst"):
        subprocess.run(["tar", "-xf", str(archive), "-C", str(dest)], check=True)
        return
    raise RuntimeError(f"Неизвестный архив Ollama: {archive.name}")


def _locate_extracted_binary(root: Path) -> Optional[Path]:
    wanted = _binary_name()
    direct = root / wanted
    if direct.is_file():
        return direct
    for path in root.rglob(wanted):
        if path.is_file():
            return path
    return None


def ensure_ollama_binary(cb: ProgressCb = None) -> Path:
    existing = find_ollama_binary()
    if existing is not None:
        _progress(cb, 18, f"Ollama найдена: {existing}")
        return existing

    asset = _asset_name()
    url = _release_download_url(asset)
    archive = RUNTIME_DIR / asset
    _progress(cb, 5, "Скачивание портативного Ollama в каталог приложения...")
    _download_file(url, archive, cb, 5, 16)
    _progress(cb, 16, "Распаковка Ollama...")
    _extract_archive(archive, RUNTIME_DIR)
    extracted = _locate_extracted_binary(RUNTIME_DIR)
    if extracted is None:
        raise RuntimeError("В архиве Ollama не найден исполняемый файл")
    if os.name != "nt":
        extracted.chmod(extracted.stat().st_mode | stat.S_IEXEC)
    _progress(cb, 20, f"Портативный Ollama готов: {extracted}")
    return extracted


def _ollama_env(base_url: str) -> dict:
    apply_default_ollama_env()
    host, port = _host_port(base_url)
    env = os.environ.copy()
    env["OLLAMA_MODELS"] = str(MODELS_DIR)
    env["OLLAMA_HOST"] = f"{host}:{port}"
    lib_dirs = [str(RUNTIME_DIR)]
    extract_dir = RUNTIME_DIR / "extract"
    if extract_dir.is_dir():
        lib_dirs.append(str(extract_dir))
    lib_path = os.pathsep.join(lib_dirs)
    if os.name == "nt":
        env["PATH"] = lib_path + os.pathsep + env.get("PATH", "")
    else:
        env["DYLD_LIBRARY_PATH"] = lib_path + os.pathsep + env.get("DYLD_LIBRARY_PATH", "")
        env["LD_LIBRARY_PATH"] = lib_path + os.pathsep + env.get("LD_LIBRARY_PATH", "")
    return env


def start_ollama_server(binary: Path, base_url: str, cb: ProgressCb = None) -> None:
    global _serve_proc, _started_by_app
    if ollama_http_ok(base_url):
        _progress(cb, 35, "Локальный сервер моделей уже запущен")
        return

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    log_handle = open(LOG_PATH, "ab")
    kwargs = {
        "args": [str(binary), "serve"],
        "env": _ollama_env(base_url),
        "stdout": log_handle,
        "stderr": subprocess.STDOUT,
        "cwd": str(binary.parent),
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    _progress(cb, 28, "Запуск сервера моделей из приложения...")
    _serve_proc = subprocess.Popen(**kwargs)
    _started_by_app = True

    for _ in range(40):
        if ollama_http_ok(base_url):
            _progress(cb, 38, "Сервер моделей готов")
            return
        if _serve_proc.poll() is not None:
            raise RuntimeError(f"Ollama serve завершился с кодом {_serve_proc.returncode}. См. {LOG_PATH}")
        time.sleep(0.5)
    raise RuntimeError(f"Сервер моделей не ответил на {base_url}. См. {LOG_PATH}")


def model_is_present(base_url: str, model: str) -> bool:
    try:
        response = requests.get(base_url.rstrip("/") + "/api/tags", timeout=5)
        response.raise_for_status()
        names = []
        for item in response.json().get("models") or []:
            name = (item or {}).get("name") or ""
            names.append(name)
        if model in names:
            return True
        return any(name == model or name.startswith(model + ":") or model.startswith(name.split(":")[0] + ":") for name in names)
    except Exception:
        return False


def pull_ollama_model(base_url: str, model: str, cb: ProgressCb = None) -> None:
    if model_is_present(base_url, model):
        _progress(cb, 75, f"Модель {model} уже загружена")
        return

    last_error = None
    for attempt in range(1, 6):
        _progress(cb, 40, f"Загрузка модели {model} (попытка {attempt}/5)...")
        try:
            with requests.post(
                base_url.rstrip("/") + "/api/pull",
                json={"model": model, "stream": True},
                stream=True,
                timeout=(30, 300),
            ) as response:
                response.raise_for_status()
                last_percent = 40
                max_frac = 0.0
                for raw in response.iter_lines(decode_unicode=True):
                    if not raw:
                        continue
                    try:
                        payload = json.loads(raw)
                    except json.JSONDecodeError:
                        continue
                    if payload.get("error"):
                        raise RuntimeError(str(payload["error"]))
                    status = str(payload.get("status") or "")
                    total = payload.get("total")
                    completed = payload.get("completed")
                    if isinstance(total, int) and total > 0 and isinstance(completed, int):
                        frac = completed / total
                        if frac > max_frac:
                            max_frac = frac
                            percent = 40 + int(35 * max_frac)
                            if percent != last_percent:
                                last_percent = percent
                                _progress(cb, percent, f"{model}: {int(max_frac * 100)}%")
                    elif status in ("verifying sha256 digest", "writing manifest", "success"):
                        _progress(cb, max(last_percent, 74), f"{model}: {status}")
            if model_is_present(base_url, model):
                _progress(cb, 78, f"Модель {model} готова")
                return
            last_error = RuntimeError(f"Модель {model} не появилась после загрузки")
        except Exception as exc:
            last_error = exc
            _log.warning("Попытка %s загрузки %s не удалась: %s", attempt, model, exc)
            time.sleep(min(8, attempt * 2))
    raise RuntimeError(f"Не удалось скачать модель {model}: {last_error}")


def _cached_resnet_checkpoint() -> Optional[Path]:
    from torchvision.models import ResNet50_Weights

    filename = str(ResNet50_Weights.DEFAULT.url).rsplit("/", 1)[-1]
    cache = Path.home() / ".cache" / "torch" / "hub" / "checkpoints" / filename
    if cache.is_file() and cache.stat().st_size > 1000:
        return cache
    torch_home = os.environ.get("TORCH_HOME")
    if torch_home:
        alt = Path(torch_home) / "hub" / "checkpoints" / filename
        if alt.is_file() and alt.stat().st_size > 1000:
            return alt
    return None


def ensure_vision_weights(cb: ProgressCb = None) -> Path:
    """Кладёт официальные веса ResNet50 в models/vision внутри каталога приложения."""
    from torchvision.models import ResNet50_Weights

    VISION_DIR.mkdir(parents=True, exist_ok=True)
    if VISION_WEIGHTS.is_file() and VISION_WEIGHTS.stat().st_size > 1000:
        _progress(cb, 86, "Веса распознавания еды уже есть в каталоге приложения")
        return VISION_WEIGHTS

    cached = _cached_resnet_checkpoint()
    if cached is not None:
        shutil.copy2(cached, VISION_WEIGHTS)
        _progress(cb, 90, f"Веса ResNet50 скопированы в {VISION_WEIGHTS}")
        return VISION_WEIGHTS

    url = str(ResNet50_Weights.DEFAULT.url)
    _progress(cb, 84, "Скачивание модели распознавания еды в каталог приложения...")
    _download_file(url, VISION_WEIGHTS, cb, 84, 93)
    return VISION_WEIGHTS


def prefetch_vision_model(cb: ProgressCb = None) -> None:
    from core.food_recognition import FoodImageRecognizer

    _progress(cb, 82, "Подготовка модели распознавания еды...")
    weights_path = ensure_vision_weights(cb)
    recognizer = FoodImageRecognizer(model_path=str(weights_path))
    if recognizer.backend not in ("torch", "keras"):
        raise RuntimeError("Не удалось загрузить модель распознавания еды")
    _progress(cb, 95, "Модель распознавания еды готова")


def ensure_app_models(cb: ProgressCb = None) -> dict:
    """Скачивает runtime и веса при необходимости и поднимает локальный сервер."""
    cfg = get_ollama_settings()
    result = {"ollama": False, "vision": False, "model": cfg.get("model")}
    _progress(cb, 1, "Проверка моделей приложения...")

    if cfg.get("enabled"):
        binary = ensure_ollama_binary(cb)
        start_ollama_server(binary, str(cfg["base_url"]), cb)
        pull_ollama_model(str(cfg["base_url"]), str(cfg["model"]), cb)
        result["ollama"] = True
    else:
        _progress(cb, 75, "Локальная языковая модель отключена в настройках")

    prefetch_vision_model(cb)
    result["vision"] = True
    _progress(cb, 100, "Модели готовы")
    return result


def stop_ollama_server() -> None:
    """Останавливает сервер, только если его запустило это приложение."""
    global _serve_proc, _started_by_app
    if not _started_by_app or _serve_proc is None:
        return
    proc = _serve_proc
    _serve_proc = None
    _started_by_app = False
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=8)
    except subprocess.TimeoutExpired:
        proc.kill()

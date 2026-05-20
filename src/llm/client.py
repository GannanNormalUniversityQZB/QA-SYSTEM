import json
import requests
from config import OLLAMA_BASE_URL, DEFAULT_MODEL


def generate(prompt, model=None, system=None):
    """Call Ollama generate API. Returns dict with 'response' and optional 'thinking'."""
    model = model or DEFAULT_MODEL
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.7},
    }
    if system:
        payload["system"] = system

    try:
        resp = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json=payload,
            timeout=120,
        )
        resp.raise_for_status()
        data = resp.json()
        return {
            "response": data.get("response", ""),
            "thinking": data.get("thinking", ""),
        }
    except requests.exceptions.ConnectionError:
        return {"response": "[错误] 无法连接到 Ollama 服务，请确保 Ollama 已启动。", "thinking": ""}
    except requests.exceptions.Timeout:
        return {"response": "[错误] Ollama 请求超时，请重试。", "thinking": ""}
    except Exception as e:
        return {"response": f"[错误] 调用 Ollama 失败: {str(e)}", "thinking": ""}


def generate_stream(prompt, model=None, system=None):
    """Generator that yields dicts: {'thinking': '...', 'response': '...'} from Ollama stream."""
    model = model or DEFAULT_MODEL
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": True,
        "options": {"temperature": 0.7},
    }
    if system:
        payload["system"] = system

    try:
        resp = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json=payload,
            timeout=120,
            stream=True,
        )
        resp.raise_for_status()
        for line in resp.iter_lines(decode_unicode=True):
            if not line:
                continue
            try:
                data = json.loads(line)
            except Exception:
                continue
            if data.get("done"):
                break
            yield {
                "thinking": data.get("thinking", ""),
                "response": data.get("response", ""),
            }
    except requests.exceptions.ConnectionError:
        yield {"response": "[错误] 无法连接到 Ollama 服务，请确保 Ollama 已启动。", "thinking": ""}
    except requests.exceptions.Timeout:
        yield {"response": "[错误] Ollama 请求超时，请重试。", "thinking": ""}
    except Exception as e:
        yield {"response": f"[错误] 调用 Ollama 失败: {str(e)}", "thinking": ""}


def check_ollama():
    """Check if Ollama service is reachable."""
    try:
        resp = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        return resp.status_code == 200
    except Exception:
        return False

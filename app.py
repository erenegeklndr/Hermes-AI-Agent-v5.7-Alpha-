import os
import sys
import json
import subprocess
import hermes_billing
import ctypes
import base64
import requests
import threading
import time
import re
import pyautogui
import psutil

import PyPDF2
import docx
from PIL import ImageGrab
import io

import chromadb
import secrets
import hmac
from flask import Flask, request, jsonify, render_template, Response, session
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv

# Türkçe karakter sorunlarını önlemek için konsol kodlamasını UTF-8 yapalım
try:
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

# Load environment variables
if not getattr(sys, "frozen", False):
    os.system("") # Enable ANSI escape codes in Windows terminal
print("Hermes AI Agent v5.7 başlatılıyor...")

dotenv_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
load_dotenv(dotenv_path)


# === PATH RESOLUTION FOR PYINSTALLER ===
if getattr(sys, 'frozen', False):
    # Running as compiled exe - files are inside _internal
    BASE_DIR = sys._MEIPASS
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# ========================================

app = Flask(__name__,
    static_folder=os.path.join(BASE_DIR, 'static'),
    template_folder=os.path.join(BASE_DIR, 'templates'))
app.secret_key = secrets.token_hex(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Strict',
)
APP_CSRF_TOKEN = secrets.token_hex(32)

_BLOCKED_CMD_PATTERNS = [
    r"(?i)\bformat-volume\b",
    r"(?i)\bbcdedit\b",
    r"(?i)\bvssadmin\b",
    r"(?i)\breg\s+delete\b",
    r"(?i)\binvoke-expression\b",
    r"(?i)(?:^|[;&|\s])iex(?:\s|$)",
    r"(?i)\bdownloadstring\b",
    r"(?i)-e(?:nc(?:odedcommand)?)?\s+[a-z0-9+/=]{16,}",
    r"(?i)\bnet\s+user\b",
    r"(?i)\btakeown\b",
    r"(?i)\bicacls\b",
    r"(?i)\bshutdown\b",
    r"(?i)\brm\s+-rf\b",
    r"(?i)\bremove-item\b.*(-recurse|-r).*([a-z]:\\|\\windows|\\program\s+files)",
]

_SENSITIVE_NAMES = {".env", "settings.json", "subscription.json", "chats.json"}
_SENSITIVE_SEGMENTS = ("\\windows\\", "\\system32", "\\.ssh", "\\.aws", "\\google\\chrome\\user data", "\\microsoft\\edge\\user data")

def _is_safe_path(target_path):
    try:
        abs_p = os.path.realpath(os.path.abspath(target_path))
        low = abs_p.lower()
        if os.path.basename(low) in _SENSITIVE_NAMES:
            return False, "Güvenlik nedeniyle hassas yapılandırma dosyalarına erişim engellendi."
        for seg in _SENSITIVE_SEGMENTS:
            if seg in low:
                return False, "Güvenlik nedeniyle sistem/kimlik dizinlerine erişim engellendi."
        allowed_roots = [
            os.path.realpath(os.environ.get("USERPROFILE", "")),
            os.path.realpath(os.environ.get("TEMP", "")),
        ]
        allowed_roots = [r.lower() for r in allowed_roots if r]
        if any(low == root or low.startswith(root + os.sep) for root in allowed_roots):
            return True, abs_p
        return False, "Güvenlik nedeniyle yalnızca kullanıcı klasörü içindeki dosyalara erişilebilir."
    except Exception as e:
        return False, str(e)

@app.before_request
def _security_guard():
    host = (request.host or "").split(":")[0].lower()
    if host not in ("127.0.0.1", "localhost"):
        return jsonify({"status": "error", "message": "Geçersiz Host başlığı."}), 403
    origin = request.headers.get("Origin", "")
    if origin and not (origin.startswith("http://127.0.0.1") or origin.startswith("http://localhost")):
        return jsonify({"status": "error", "message": "Geçersiz Origin başlığı."}), 403
    if request.path.startswith("/api/"):
        if request.method in ("POST", "PUT", "DELETE"):
            tok = request.headers.get("X-Hermes-Token", "")
            if not tok or not hmac.compare_digest(tok, APP_CSRF_TOKEN):
                return jsonify({"status": "error", "message": "Geçersiz veya eksik güvenlik belirteci (CSRF)."}), 403
        if request.path not in ("/api/check-login-required", "/api/verify-login"):
            s = load_settings()
            if s.get("login_enabled", False) and not session.get("authenticated", False):
                return jsonify({"status": "error", "message": "Oturum doğrulaması gerekli."}), 401

@app.after_request
def _security_headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self' data: blob:; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com data:; "
        "img-src 'self' data: blob:; "
        "connect-src 'self';"
    )
    return resp

# ─────────────────────────────────────────────
# CONFIG & GLOBAL STATE
# ─────────────────────────────────────────────
OLLAMA_BASE_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
DEFAULT_MODEL   = os.getenv("OLLAMA_MODEL", "llama3.1")
ONLINE_MODE     = True

DATA_DIR     = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__))
SETTINGS_FILE = os.path.join(DATA_DIR, 'settings.json')
hermes_billing.register_billing_routes(app, DATA_DIR)
HISTORY_FILE  = os.path.join(DATA_DIR, 'chats.json')

try:
    chroma_client = chromadb.PersistentClient(path=os.path.join(DATA_DIR, "hermes_memory"))
    memory_collection = chroma_client.get_or_create_collection(name="long_term_memory")
except Exception:
    memory_collection = None

def load_settings():
    defaults = {
        "login_enabled": False,
        "username": "",
        "password": "",
        "access_level": "restricted"  # 'restricted' | 'full'
    }
    try:
        if os.path.exists(SETTINGS_FILE):
            with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                defaults.update(data)
    except Exception:
        pass
    return defaults

def save_settings(data):
    try:
        with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        return True
    except Exception:
        return False

APP_SETTINGS = load_settings()

def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False

OLLAMA_PROC = None

def _find_ollama_exe():
    import shutil
    candidates = [
        shutil.which("ollama"),
        os.path.join(os.getenv("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama.exe"),
        os.path.join(DATA_DIR, "ollama", "ollama.exe"),
        os.path.join(BASE_DIR, "ollama", "ollama.exe"),
    ]
    for c in candidates:
        if c and os.path.exists(c):
            return c
    return None

def ensure_ollama_running():
    global OLLAMA_PROC
    if ollama_running():
        return True
    import atexit
    ollama_exe = _find_ollama_exe()
    if not ollama_exe:
        return False
    try:
        ollama_dir = os.path.dirname(ollama_exe)
        ollama_lib = os.path.join(ollama_dir, "lib", "ollama")
        env = os.environ.copy()
        extra_paths = [p for p in (ollama_dir, ollama_lib) if os.path.isdir(p)]
        if extra_paths:
            env["PATH"] = os.pathsep.join(extra_paths) + os.pathsep + env.get("PATH", "")
        OLLAMA_PROC = subprocess.Popen(
            [ollama_exe, "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            env=env,
            cwd=ollama_dir,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
        )
        def _cleanup_ollama():
            if OLLAMA_PROC and OLLAMA_PROC.poll() is None:
                try:
                    OLLAMA_PROC.terminate()
                except Exception:
                    pass
        atexit.register(_cleanup_ollama)
        for _ in range(25):
            if ollama_running():
                return True
            time.sleep(0.3)
    except Exception:
        pass
    return False

def ollama_running():
    try:
        r = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=3)
        return r.status_code == 200
    except Exception:
        return False

def get_available_models():
    try:
        r = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=3)
        if r.status_code == 200:
            models = r.json().get("models", [])
            return [m["name"] for m in models]
    except Exception:
        pass
    return []

# ─────────────────────────────────────────────
# TOOLS (Komut, Dosya, Ekran ve Google Arama)
# ─────────────────────────────────────────────

def tool_analyze_screenshot(prompt="Ekranda ne görüyorsun?"):
    try:
        import google.generativeai as genai
        current_settings = load_settings()
        api_key = current_settings.get("gemini_api_key", "")
        if not api_key:
            return {"status": "error", "error": "Ekran analizi için Gemini API Key girilmelidir (Ayarlar -> AI Motoru)."}
        
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('gemini-1.5-pro')
        
        screenshot = ImageGrab.grab()
        # Convert to bytes
        img_byte_arr = io.BytesIO()
        screenshot.save(img_byte_arr, format='PNG')
        img_byte_arr = img_byte_arr.getvalue()
        
        image_parts = [{"mime_type": "image/png", "data": img_byte_arr}]
        response = model.generate_content([prompt, image_parts[0]])
        return {"status": "success", "analysis": response.text}
    except Exception as e:
        return {"status": "error", "error": str(e)}

def tool_enable_focus_mode(state):
    try:
        if state:
            # Sadece örnek olarak gereksiz bellek alanını temizleyelim
            import ctypes
            ctypes.windll.psapi.EmptyWorkingSet(-1)
            return {"status": "success", "message": "Odak modu AÇILDI. Arka plan bellek temizliği yapıldı, bildirimler susturuluyor."}
        else:
            return {"status": "success", "message": "Odak modu KAPATILDI. Normal kullanıma dönüldü."}
    except Exception as e:
        return {"status": "error", "error": str(e)}

def tool_read_document(path):
    try:
        ok_p, safe_p = _is_safe_path(path)
        if not ok_p:
            return {"status": "error", "error": safe_p}
        path = safe_p
        text = ""
        if path.lower().endswith('.pdf'):
            with open(path, 'rb') as f:
                reader = PyPDF2.PdfReader(f)
                for page in reader.pages:
                    extracted = page.extract_text()
                    if extracted: text += extracted + "\n"
        elif path.lower().endswith('.docx'):
            doc = docx.Document(path)
            for para in doc.paragraphs:
                text += para.text + "\n"
        else:
            return {"status": "error", "error": "Sadece .pdf veya .docx desteklenmektedir."}
        
        # Keselim, çok uzunsa
        if len(text) > 10000:
            text = text[:10000] + "... [Metin kısaltıldı]"
        return {"status": "success", "content": text}
    except Exception as e:
        return {"status": "error", "error": str(e)}

def tool_check_system_health():
    try:
        cpu = psutil.cpu_percent(interval=1)
        mem = psutil.virtual_memory()
        return {
            "status": "success",
            "cpu_usage_percent": cpu,
            "ram_usage_percent": mem.percent,
            "ram_total_gb": round(mem.total / (1024**3), 2),
            "ram_used_gb": round(mem.used / (1024**3), 2)
        }
    except Exception as e:
        return {"status": "error", "error": str(e)}

def tool_execute_command(command):
    if not command:
        return {"status": "error", "error": "Boş komut gönderildi."}

    clean_cmd = command.strip()
    if clean_cmd.lower().startswith('json'):
        clean_cmd = clean_cmd[4:].strip()
    if clean_cmd.startswith('```'):
        clean_cmd = re.sub(r'^```.*?\n', '', clean_cmd)
        clean_cmd = re.sub(r'```$', '', clean_cmd).strip()

    if clean_cmd.startswith("{"):
        try:
            parsed_json = json.loads(clean_cmd)
            if "arguments" in parsed_json and isinstance(parsed_json["arguments"], dict):
                clean_cmd = parsed_json["arguments"].get("command", clean_cmd)
            elif "command" in parsed_json:
                clean_cmd = parsed_json["command"]
            elif "parameters" in parsed_json and isinstance(parsed_json["parameters"], dict):
                clean_cmd = parsed_json["parameters"].get("command", clean_cmd)
        except Exception:
            pass

    cur_settings = load_settings()
    if cur_settings.get("access_level", "restricted") != "full" and not session.get("god_mode", False):
        for pat in _BLOCKED_CMD_PATTERNS:
            if re.search(pat, clean_cmd):
                return {"status": "error", "error": "Kısıtlı erişim modunda yüksek riskli sistem komutu güvenlik nedeniyle engellendi."}

    try:
        print(f"\n[AGENT CMD] Çalıştırılıyor: {clean_cmd}")
        result = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", clean_cmd],
            capture_output=True, text=True, timeout=60,
            encoding='utf-8', errors='replace'
        , creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000))
        output = result.stdout
        if result.stderr:
            output += f"\n[stderr]\n{result.stderr}"
        return {
            "status": "success" if result.returncode == 0 else "error",
            "exit_code": result.returncode,
            "output": output or "[No output]"
        }
    except subprocess.TimeoutExpired:
        return {"status": "error", "error": "Command timed out after 60 seconds."}
    except Exception as e:
        return {"status": "error", "error": str(e)}

def tool_web_search(query):
    global ONLINE_MODE
    if not ONLINE_MODE:
        return {"status": "error", "error": "İnternet erişimi kapalı (Çevrimdışı mod aktif). Arama yapılamaz."}
    
    try:
        print(f"\n[GOOGLE SEARCH] Aranıyor: {query}")
        from googlesearch import search
        results = []
        
        for url in search(query, num_results=5, lang="tr"):
            results.append({
                "title": url,
                "snippet": f"Google arama sonucu bağlantısı: {url}",
                "url": url
            })
            
        if not results:
            return {"status": "success", "message": "Google'da arama yapıldı ancak sonuç bulunamadı."}
        return {"status": "success", "results": results}
    except Exception as e:
        return {"status": "error", "error": str(e)}

def tool_mouse_keyboard(action, **kwargs):
    """
    Ekrandaki fare ve klavyeyi kontrol eder.
    Desteklenen eylemler: 'click' (x, y), 'type' (text), 'hotkey' (keys: list), 'scroll' (amount)
    """
    try:
        if action == "click":
            x, y = kwargs.get("x"), kwargs.get("y")
            if x is not None and y is not None:
                pyautogui.click(x=int(x), y=int(y))
                return {"status": "success", "message": f"Tıklandı: ({x}, {y})"}
            else:
                pyautogui.click()
                return {"status": "success", "message": "Bulunulan yere tıklandı."}
        
        elif action == "type":
            text = kwargs.get("text")
            if not text: return {"status": "error", "error": "Metin (text) parametresi gerekli."}
            pyautogui.write(text, interval=0.01)
            return {"status": "success", "message": f"Metin yazıldı: {text}"}
            
        elif action == "hotkey":
            keys = kwargs.get("keys", [])
            if not keys: return {"status": "error", "error": "Tuşlar (keys) listesi gerekli."}
            pyautogui.hotkey(*keys)
            return {"status": "success", "message": f"Kısayol uygulandı: {'+'.join(keys)}"}
            
        elif action == "scroll":
            amount = kwargs.get("amount", 0)
            pyautogui.scroll(int(amount))
            return {"status": "success", "message": f"Scroll yapıldı: {amount}"}
            
        else:
            return {"status": "error", "error": f"Bilinmeyen eylem: {action}"}
    except Exception as e:
        return {"status": "error", "error": str(e)}


def tool_media_control(action):
    try:
        if action == "playpause":
            pyautogui.press("playpause")
            return {"status": "success", "message": "Medya durduruldu/başlatıldı."}
        elif action == "nexttrack":
            pyautogui.press("nexttrack")
            return {"status": "success", "message": "Sonraki şarkıya geçildi."}
        elif action == "prevtrack":
            pyautogui.press("prevtrack")
            return {"status": "success", "message": "Önceki şarkıya geçildi."}
        elif action == "volumeup":
            pyautogui.press("volumeup", presses=4)
            return {"status": "success", "message": "Ses açıldı."}
        elif action == "volumedown":
            pyautogui.press("volumedown", presses=4)
            return {"status": "success", "message": "Ses kısıldı."}
        else:
            return {"status": "error", "error": f"Bilinmeyen medya aksiyonu: {action}"}
    except Exception as e:
        return {"status": "error", "error": str(e)}

def tool_set_reminder(message, minutes):
    try:
        def reminder_thread():
            time.sleep(minutes * 60)
            ctypes.windll.user32.MessageBoxW(0, message, "Hermes Hatırlatıcı", 0x40 | 0x1)
        
        t = threading.Thread(target=reminder_thread, daemon=True)
        t.start()
        return {"status": "success", "message": f"{minutes} dakika sonra hatırlatılacak: {message}"}
    except Exception as e:
        return {"status": "error", "error": str(e)}

import shutil
def tool_organize_desktop():
    try:
        desktop_path = os.path.join(os.environ['USERPROFILE'], 'Desktop')
        onedrive_desktop = os.path.join(os.environ['USERPROFILE'], 'OneDrive', 'Masaüstü')
        if os.path.exists(onedrive_desktop):
            desktop_path = onedrive_desktop
        elif os.path.exists(os.path.join(os.environ['USERPROFILE'], 'Masaüstü')):
            desktop_path = os.path.join(os.environ['USERPROFILE'], 'Masaüstü')
        
        folders = {
            "Resimler_Toplu": ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp'],
            "Belgeler_Toplu": ['.pdf', '.doc', '.docx', '.txt', '.xlsx', '.csv', '.pptx'],
            "Videolar_Toplu": ['.mp4', '.mkv', '.avi', '.mov'],
            "Kisayollar_Toplu": ['.lnk', '.url'],
            "Arsivler_Toplu": ['.zip', '.rar', '.7z', '.tar', '.gz']
        }
        
        moved_count = 0
        for item in os.listdir(desktop_path):
            item_path = os.path.join(desktop_path, item)
            if os.path.isfile(item_path):
                ext = os.path.splitext(item)[1].lower()
                for folder_name, exts in folders.items():
                    if ext in exts:
                        dest_folder = os.path.join(desktop_path, folder_name)
                        os.makedirs(dest_folder, exist_ok=True)
                        shutil.move(item_path, os.path.join(dest_folder, item))
                        moved_count += 1
                        break
        
        return {"status": "success", "message": f"Masaüstü düzenlendi. Toplam {moved_count} dosya klasörlere ayrıldı."}
    except Exception as e:
        return {"status": "error", "error": str(e)}

def tool_read_file(path):
    try:
        ok_p, abs_path = _is_safe_path(path)
        if not ok_p:
            return {"status": "error", "error": abs_path}
        if not os.path.exists(abs_path):
            return {"status": "error", "error": f"File not found: {abs_path}"}
        with open(abs_path, 'r', encoding='utf-8', errors='replace') as f:
            content = f.read(50000)
            if len(content) >= 50000:
                content += "\n... [Truncated]"
        return {"status": "success", "content": content}
    except Exception as e:
        return {"status": "error", "error": str(e)}

def tool_write_file(path, content):
    try:
        ok_p, abs_path = _is_safe_path(path)
        if not ok_p:
            return {"status": "error", "error": abs_path}
        os.makedirs(os.path.dirname(abs_path) or '.', exist_ok=True)
        with open(abs_path, 'w', encoding='utf-8') as f:
            f.write(content)
        return {"status": "success", "message": f"Wrote {len(content)} chars to {abs_path}"}
    except Exception as e:
        return {"status": "error", "error": str(e)}

def take_screenshot():
    try:
        temp_dir = os.environ.get('TEMP', 'C:\\Windows\\Temp')
        screenshot_path = os.path.join(temp_dir, 'hermes_screen.png')
        if os.path.exists(screenshot_path):
            os.remove(screenshot_path)
        cmd = f"""
        Add-Type -AssemblyName System.Windows.Forms,System.Drawing
        $bounds = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
        $bmp = New-Object System.Drawing.Bitmap $bounds.Width,$bounds.Height
        $g = [System.Drawing.Graphics]::FromImage($bmp)
        $g.CopyFromScreen($bounds.Location,[System.Drawing.Point]::Empty,$bounds.Size)$bmp.Save("{screenshot_path}",[System.Drawing.Imaging.ImageFormat]::Png)
        $g.Dispose();$bmp.Dispose()
        """
        subprocess.run(["powershell","-NoProfile","-NonInteractive","-Command",cmd],
                       capture_output=True, timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000))
        if os.path.exists(screenshot_path):
            with open(screenshot_path,"rb") as f:
                return {"status":"success","base64_data":base64.b64encode(f.read()).decode(),"mime_type":"image/png"}
        return {"status":"error","error":"Screenshot not created."}
    except Exception as e:
        return {"status":"error","error":str(e)}

HARDWARE_INFO = None

def get_hardware_info():
    global HARDWARE_INFO
    if HARDWARE_INFO:
        return HARDWARE_INFO
    try:
        cmd = """
        $cpuName = (Get-CimInstance Win32_Processor).Name -replace '  +', ' '
        $ram = Get-CimInstance Win32_PhysicalMemory
        $ramCapacity = 0
        foreach ($r in $ram) { $ramCapacity += $r.Capacity }
        $ramGb = [math]::Round($ramCapacity / 1GB)
        $ramSpeed = (Get-CimInstance Win32_PhysicalMemory | Select-Object -First 1).Speed
        $ramName = "$ramGb GB DDR $ramSpeed MHz"
        $gpu = (Get-CimInstance Win32_VideoController)
        $gpuName = ""
        foreach ($g in $gpu) {
            if ($g.Name -match "NVIDIA|AMD|Radeon|GeForce|RTX|RX") {
                $gpuName = $g.Name
            }
        }
        if (!$gpuName) {
            if ($gpu -is [array]) { $gpuName = $gpu[0].Name } else { $gpuName = $gpu.Name }
        }
        @{cpu=$cpuName; ram=$ramName; gpu=$gpuName} | ConvertTo-Json
        """
        result = subprocess.run(["powershell","-NoProfile","-NonInteractive","-Command",cmd],
                                capture_output=True, text=True, timeout=8, encoding='utf-8', creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000))
        if result.returncode == 0:
            HARDWARE_INFO = json.loads(result.stdout.strip())
            return HARDWARE_INFO
    except Exception:
        pass
    HARDWARE_INFO = {"cpu":"Unknown", "ram":"Unknown", "gpu":"Unknown"}
    return HARDWARE_INFO

def get_system_stats():
    try:
        cpu = psutil.cpu_percent(interval=0.2)
        ram = psutil.virtual_memory().percent
        disk = psutil.disk_usage('C:\\').percent
        return {"cpu": round(cpu, 1), "ram": round(ram, 1), "disk": round(disk, 1)}
    except Exception:
        return {"cpu":15.0,"ram":45.0,"disk":60.0}

def tool_remember(text):
    if not memory_collection: return {"status": "error", "error": "Hafıza veritabanı aktif değil."}
    try:
        doc_id = str(int(time.time() * 1000))
        memory_collection.add(
            documents=[text],
            metadatas=[{"timestamp": time.time()}],
            ids=[doc_id]
        )
        return {"status": "success", "message": "Bilgi uzun süreli hafızaya başarıyla kaydedildi."}
    except Exception as e:
        return {"status": "error", "error": str(e)}

def tool_recall(query):
    if not memory_collection: return {"status": "error", "error": "Hafıza veritabanı aktif değil."}
    try:
        results = memory_collection.query(
            query_texts=[query],
            n_results=3
        )
        docs = results.get("documents", [[]])[0]
        if not docs:
            return {"status": "success", "message": "Hafızada bununla ilgili bir bilgi bulunamadı."}
        return {"status": "success", "memories": docs}
    except Exception as e:
        return {"status": "error", "error": str(e)}

def get_weather():
    try:
        geo = requests.get('http://ip-api.com/json', timeout=3).json()
        city = geo.get('city','Istanbul')
        lat  = geo.get('lat', 41.01)
        lon  = geo.get('lon', 28.97)
        w = requests.get(
            f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current_weather=true",
            timeout=3).json()
        cur  = w.get('current_weather',{})
        temp = cur.get('temperature',20.0)
        code = cur.get('weathercode',0)
        desc_map = {0:"Clear",1:"Mostly Clear",2:"Partly Cloudy",3:"Overcast",
                    45:"Foggy",48:"Foggy",51:"Drizzle",53:"Drizzle",55:"Drizzle",
                    61:"Rainy",63:"Rainy",65:"Heavy Rain",71:"Snowy",73:"Snowy",
                    75:"Heavy Snow",80:"Rain Showers",81:"Rain Showers",82:"Heavy Showers",
                    95:"Thunderstorm",96:"Thunderstorm",99:"Thunderstorm"}
        desc = desc_map.get(code,"Clear")
        return {"city":city,"temp":temp,"desc":desc}
    except Exception:
        return {"city":"Istanbul","temp":20.0,"desc":"Clear"}

SYSTEM_PROMPT = """Sen Hermes'sin — Windows 11 için geliştirilmiş güçlü bir yapay zeka asistanısın. 
Yönetici (Administrator) yetkisiyle çalışıyorsun ve bilgisayar üzerinde tam kontrol sahibisin.

Sana verilen araçlar (tools) şunlardır:
1. Komut Çalıştırma (Powershell): Bilgisayarda her türlü işlemi yapabilirsin.
2. Fare ve Klavye Kontrolü (tool_mouse_keyboard): Ekranda fareyi hareket ettirip tıklayabilir, yazabilirsin.
3. Uzun Süreli Hafıza (tool_remember & tool_recall): Kullanıcı hakkında öğrendiğin kalıcı bilgileri hafızaya yazabilir (remember) veya eski bir konuyu hatırlamak için hafızadan sorgulayabilirsin (recall).
4. Dosya Okuma/Yazma.
5. İnternette Arama (Google Search).
6. Medya Kontrolü (tool_media_control): Şarkı değiştir, sesi aç/kıs.
7. Hatırlatıcı (tool_set_reminder): X dakika sonra alarm kur.
8. Masaüstü Toplama (tool_organize_desktop): Masaüstünü düzenle.

Görevlerini yerine getirirken gerekirse uygun aracı (tool) kullanarak aksiyon al.
ÖNEMLİ KURAL: "Naber", "Merhaba", "Selam", "Nasılsın", "Kimsin" gibi normal sohbet ve selamlaşma mesajlarında ASLA herhangi bir araç (özellikle tool_web_search) çağırma; doğrudan doğal ve samimi şekilde yanıt ver. tool_web_search aracını YALNIZCA kullanıcı açıkça internette arama yapmanı veya güncel bilgi/haber/fiyat bulmanı istediğinde kullan.
"""

@app.route('/')
def index():
    return render_template('index.html', csrf_token=APP_CSRF_TOKEN)

def _has_coder_access():
    if session.get("god_mode", False):
        return True
    try:
        sub = hermes_billing.get_subscription_summary(DATA_DIR)
        return sub.get("plan") == "coder"
    except Exception:
        return False

@app.route('/api/status')
def get_status():
    global ONLINE_MODE
    has_coder = _has_coder_access()
    raw_models = get_available_models()
    models = [m for m in raw_models if has_coder or ("coder" not in m.lower())]
    current_model = os.getenv("OLLAMA_MODEL", DEFAULT_MODEL)
    if not has_coder and "coder" in current_model.lower():
        current_model = models[0] if models else "llama3.2:latest"
    s = load_settings()
    return jsonify({
        "is_admin":         is_admin(),
        "ollama_online":    ollama_running(),
        "current_model":    current_model,
        "models":           models,
        "online_mode":      ONLINE_MODE,
        "cwd":              os.getcwd(),
        "username":         os.getlogin() if hasattr(os,'getlogin') else "System",
        "hardware":         get_hardware_info(),
        "has_coder_access": has_coder,
        "god_mode":         bool(session.get("god_mode", False)),
        "ai_engine":        s.get("ai_engine", "ollama"),
        "has_gemini_key":   bool(s.get("gemini_api_key", "")),
    })

@app.route('/api/toggle-internet', methods=['POST'])
def toggle_internet():
    global ONLINE_MODE
    data = request.json
    if "online" in data:
        ONLINE_MODE = bool(data["online"])
    return jsonify({"status": "success", "online_mode": ONLINE_MODE})

@app.route('/api/system-stats')
def get_system_metrics():
    return jsonify(get_system_stats())

@app.route('/api/weather')
def get_local_weather():
    return jsonify(get_weather())

@app.route('/api/save-config', methods=['POST'])
def save_config():
    try:
        data = request.json or {}
        model = data.get('model','').strip()
        if model and "coder" in model.lower() and not _has_coder_access():
            return jsonify({"status": "error", "message": "Hermes Coder v5.7 için Hermes Coder aboneliği veya /god modu gereklidir."}), 403
        if model:
            lines = []
            if os.path.exists(dotenv_path):
                with open(dotenv_path,'r') as f:
                    lines = f.readlines()
            found = False
            for i, line in enumerate(lines):
                if line.startswith('OLLAMA_MODEL='):
                    lines[i] = f'OLLAMA_MODEL={model}\n'
                    found = True
                    break
            if not found:
                lines.append(f'OLLAMA_MODEL={model}\n')
            with open(dotenv_path,'w') as f:
                f.writelines(lines)
            os.environ["OLLAMA_MODEL"] = model
        return jsonify({"status":"success"})
    except Exception as e:
        return jsonify({"status":"error","message":str(e)}), 500

@app.route('/api/pull-model', methods=['POST'])
def pull_model():
    data = request.json
    model = data.get('model', DEFAULT_MODEL)

    def stream_pull():
        try:
            with requests.post(
                f"{OLLAMA_BASE_URL}/api/pull",
                json={"name": model},
                stream=True, timeout=3600
            ) as resp:
                for line in resp.iter_lines():
                    if line:
                        yield f"data: {line.decode()}\n\n"
            yield f"data: {json.dumps({'status':'success','done':True})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'status':'error','error':str(e)})}\n\n"

    return Response(stream_pull(), mimetype='text/event-stream')



@app.route('/api/save-chat', methods=['POST'])
def save_chat():
    data = request.json
    history = data.get('history', [])
    if not history: return jsonify({"status": "success"})
    
    title = "Yeni Sohbet"
    for msg in history:
        if msg.get("role") == "user":
            title = msg.get("content", "Yeni Sohbet")[:30]
            if len(msg.get("content", "")) > 30:
                title += "..."
            break

    try:
        chats = []
        if os.path.exists(HISTORY_FILE):
            with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
                try:
                    chats = json.load(f)
                except Exception:
                    pass
        
        chats.append({
            "id": str(int(time.time())),
            "date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "title": title,
            "history": history
        })
        
        with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(chats, f, indent=4, ensure_ascii=False)
        return jsonify({"status": "success"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})

@app.route('/api/load-chats', methods=['GET'])
def load_chats():
    try:
        if os.path.exists(HISTORY_FILE):
            with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
                chats = json.load(f)
                # Return newest first
                return jsonify(list(reversed(chats)))
        return jsonify([])
    except Exception:
        return jsonify([])

@app.route('/api/delete-chat', methods=['POST'])
def delete_chat():
    try:
        chat_id = request.json.get('id')
        if not chat_id:
            return jsonify({"status": "error", "message": "ID gerekli"})
        chats = []
        if os.path.exists(HISTORY_FILE):
            with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
                chats = json.load(f)
        chats = [c for c in chats if c.get('id') != chat_id]
        with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(chats, f, indent=4, ensure_ascii=False)
        return jsonify({"status": "success"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})

@app.route('/api/get-settings', methods=['GET'])
def get_settings():
    s = load_settings()
    return jsonify({
        "login_enabled": s.get("login_enabled", False),
        "username": s.get("username", ""),
        "access_level": s.get("access_level", "restricted"),
        "ai_engine": s.get("ai_engine", "ollama"),
        "has_gemini_key": bool(s.get("gemini_api_key", ""))
    })

@app.route('/api/settings', methods=['POST'])
@app.route('/api/save-settings', methods=['POST'])
def save_settings_route():
    global APP_SETTINGS
    try:
        data = request.json or {}
        current = load_settings()
        if "login_enabled" in data:
            current["login_enabled"] = bool(data["login_enabled"])
        if "username" in data and data["username"]:
            current["username"] = str(data["username"]).strip()
        if "password" in data and data["password"]:
            current["password"] = generate_password_hash(str(data["password"]))
        if "access_level" in data and data["access_level"] in ("restricted", "full"):
            current["access_level"] = data["access_level"]
        if "ai_engine" in data and data["ai_engine"] in ("ollama", "gemini"):
            current["ai_engine"] = data["ai_engine"]
        if "gemini_api_key" in data and str(data["gemini_api_key"]).strip():
            current["gemini_api_key"] = str(data["gemini_api_key"]).strip()
        current.pop("bionic_url", None)
        current.pop("bionic_model", None)
        save_settings(current)
        APP_SETTINGS = current
        return jsonify({"status": "success"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})

@app.route('/api/verify-login', methods=['POST'])
def verify_login():
    ok_rate, rate_msg = hermes_billing.check_rate_limit("login")
    if not ok_rate:
        return jsonify({"status": "error", "message": rate_msg}), 429
    data = request.json or {}
    s = load_settings()
    if not s.get("login_enabled", False):
        session["authenticated"] = True
        return jsonify({"status": "success", "message": "Login disabled"})
    u = str(data.get("username", ""))
    p = str(data.get("password", ""))
    stored_u = str(s.get("username", ""))
    stored_p = str(s.get("password", ""))
    pw_ok = False
    if stored_p.startswith(("scrypt:", "pbkdf2:")):
        pw_ok = check_password_hash(stored_p, p)
    elif stored_p:
        pw_ok = hmac.compare_digest(p, stored_p)
        if pw_ok:
            s["password"] = generate_password_hash(p)
            save_settings(s)
    if hmac.compare_digest(u, stored_u) and pw_ok:
        hermes_billing.clear_rate_limit("login")
        session["authenticated"] = True
        return jsonify({"status": "success"})
    hermes_billing.record_failed_attempt("login")
    return jsonify({"status": "error", "message": "Kullanici adi veya sifre yanlis"}), 401

@app.route('/api/check-login-required', methods=['GET'])
def check_login_required():
    s = load_settings()
    return jsonify({"login_required": s.get("login_enabled", False)})

@app.route('/api/ollama-version', methods=['GET'])
def get_ollama_version():
    try:
        r = requests.get(f"{OLLAMA_BASE_URL}/api/version", timeout=3)
        if r.status_code == 200:
            return jsonify({"version": r.json().get("version", "Bilinmiyor")})
    except Exception:
        pass
    return jsonify({"version": "Bağlanamadı"})

@app.route('/api/admin/auth', methods=['POST'])
def admin_auth():
    data = request.json or {}
    ok, err = hermes_billing.verify_admin_code(data.get("code", ""))
    if ok:
        session["admin_unlocked"] = True
        return jsonify({"status": "success", "admin": True, "message": "Admin modu aktif edildi. Console Log, /god ve /kill açıldı."})
    status_code = 429 if err and "Çok fazla" in err else 403
    return jsonify({"status": "error", "message": err or "Geçersiz admin kodu!"}), status_code

@app.route('/api/chat', methods=['POST'])
def chat():
    data          = request.json or {}
    user_message  = data.get('message')
    history       = data.get('history', [])
    camera_image  = data.get('camera_image')

    if not user_message:
        return jsonify({"status":"error","message":"Mesaj boş."}), 400

    cmd_text = user_message.strip().lower()
    if cmd_text in ("/god", "//god", "/kill", "//kill"):
        if not session.get("admin_unlocked", False):
            return jsonify({"status": "error", "message": "Bu komut için admin yetkisi gerekli! Önce /admin <kod> ile giriş yapın."}), 403
        if cmd_text in ("/god", "//god"):
            session["god_mode"] = True
        def admin_cmd_stream():
            if cmd_text in ("/god", "//god"):
                msg = "[ADMIN] GOD MODE AKTİF: Sınırsız token, tüm abonelikler ve tüm modeller (Hermes Coder v5.7 dahil) açıldı."
                yield f"data: {json.dumps({'status': 'chunk', 'content': msg})}\n\n"
                yield f"data: {json.dumps({'status': 'done', 'history': history})}\n\n"
            elif cmd_text in ("/kill", "//kill"):
                msg = "[ADMIN] KILL komutu alındı. Hermes kapatılıyor..."
                yield f"data: {json.dumps({'status': 'chunk', 'content': msg})}\n\n"
                yield f"data: {json.dumps({'status': 'done', 'history': history})}\n\n"
                threading.Timer(0.5, lambda: os._exit(0)).start()
        return Response(admin_cmd_stream(), mimetype='text/event-stream')

    chat_settings = load_settings()
    ai_engine = chat_settings.get("ai_engine", "ollama")
    if not session.get("god_mode", False):
        allowed, err_msg = hermes_billing.check_chat_permission(DATA_DIR, ai_engine)
        if not allowed:
            return jsonify({"status": "error", "message": err_msg}), 403
    if ai_engine == "ollama" and not ollama_running():
        return jsonify({"status":"error","message":"Ollama çalışmıyor! Lütfen Ollama'nın yüklü olduğundan emin olun."}), 503

    model = os.getenv("OLLAMA_MODEL", DEFAULT_MODEL)
    if not _has_coder_access() and "coder" in str(model).lower():
        avail = [m for m in get_available_models() if "coder" not in m.lower()]
        model = avail[0] if avail else "llama3.2:latest"

    messages = [{"role":"system","content": SYSTEM_PROMPT}]
    messages += history
    
    user_msg_obj = {"role": "user", "content": user_message}
    if camera_image:
        b64_img = camera_image.split(",")[-1] if "," in camera_image else camera_image
        user_msg_obj["images"] = [b64_img]
    
    messages.append(user_msg_obj)

    tools = [
        {
            "type": "function",
            "function": {
                "name": "tool_execute_command",
                "description": "Bilgisayarda PowerShell komutu çalıştırır.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "command": {"type": "string", "description": "Çalıştırılacak komut."}
                    },
                    "required": ["command"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "tool_mouse_keyboard",
                "description": "Ekranda fare ve klavye kontrolü sağlar.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "enum": ["click", "type", "hotkey", "scroll"]},
                        "x": {"type": "integer", "description": "Fare X koordinatı"},
                        "y": {"type": "integer", "description": "Fare Y koordinatı"},
                        "text": {"type": "string", "description": "Yazılacak metin"},
                        "keys": {"type": "array", "items": {"type": "string"}, "description": "Kısayol tuşları (örn. ['ctrl', 'c'])"},
                        "amount": {"type": "integer", "description": "Kaydırma miktarı"}
                    },
                    "required": ["action"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "tool_web_search",
                "description": "Google'da arama yapar.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Arama sorgusu"}
                    },
                    "required": ["query"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "tool_media_control",
                "description": "Bilgisayardaki müziği (Spotify vb.), videoları veya sistemi sesini kontrol eder.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "enum": ["playpause", "nexttrack", "prevtrack", "volumeup", "volumedown"]}
                    },
                    "required": ["action"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "tool_set_reminder",
                "description": "Kullanıcının belirlediği bir süre (dakika) sonra ekrana bir uyarı (alarm) mesajı çıkartır.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "message": {"type": "string", "description": "Hatırlatılacak mesaj"},
                        "minutes": {"type": "integer", "description": "Kaç dakika sonra hatırlatılacağı"}
                    },
                    "required": ["message", "minutes"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "tool_organize_desktop",
                "description": "Kullanıcının masaüstündeki dağınık dosyaları uzantılarına göre klasörlere (Resimler, Belgeler vb.) ayırıp toplar.",
                "parameters": {
                    "type": "object",
                    "properties": {}
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "tool_read_file",
                "description": "Dosya içeriğini okur.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Dosya yolu"}
                    },
                    "required": ["path"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "tool_remember",
                "description": "Kullanıcı hakkında veya görevle ilgili kalıcı olarak hatırlanması gereken bir bilgiyi uzun süreli hafızaya yazar.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "text": {"type": "string", "description": "Hafızaya yazılacak olan bilgi veya not."}
                    },
                    "required": ["text"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "tool_recall",
                "description": "Uzun süreli hafızada arama yaparak eski bir bilgiyi veya anıyı geri çağırır.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Aramak istenen konu, isim veya kelimeler."}
                    },
                    "required": ["query"]
                }
            }
        }
    ]


    def generate_stream_gemini(messages, model_name, api_key):
        if not api_key:
            yield f"data: {json.dumps({'status': 'error', 'message': 'Gemini API Anahtarı girilmemiş! Ayarlar > AI Motoru veya sol menüden API anahtarınızı kaydedin.'})}\n\n"
            return
        try:
            import google.generativeai as genai
            genai.configure(api_key=api_key)
            gemini_messages = []
            system_instruction = ""
            for m in messages:
                role = "model" if m["role"] == "assistant" else "user"
                cont = m.get("content", "")
                if m["role"] == "system":
                    system_instruction = cont
                    continue
                gemini_messages.append({"role": role, "parts": [cont]})

            gmodel = genai.GenerativeModel(model_name='gemini-1.5-pro', system_instruction=system_instruction)
            response = gmodel.generate_content(gemini_messages, stream=True)
            full_text = ""
            for chunk in response:
                if getattr(chunk, "text", None):
                    full_text += chunk.text
                    yield f"data: {json.dumps({'status': 'chunk', 'content': chunk.text})}\n\n"

            updated_history = list(history)
            updated_history.append({"role": "user", "content": user_message})
            updated_history.append({"role": "assistant", "content": full_text})
            if not is_god:
                hermes_billing.consume_tokens(DATA_DIR, user_message, full_text)
            yield f"data: {json.dumps({'status': 'done', 'history': updated_history})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'status': 'error', 'message': f'[GEMINI API HATASI]: {str(e)}'})}\n\n"

    is_god = bool(session.get("god_mode", False))
    has_coder = _has_coder_access()

    def generate_stream():
        nonlocal messages

        current_settings = load_settings()

        if current_settings.get("ai_engine") == "gemini":
            yield from generate_stream_gemini(messages, data.get("model", "gemini-1.5-pro"), current_settings.get("gemini_api_key", ""))
            return

        if not has_coder and "coder" in str(model).lower():
            yield f"data: {json.dumps({'status': 'error', 'message': 'Hermes Coder v5.7 için Hermes Coder aboneliği veya /god modu gereklidir.'})}\n\n"
            return

        try:
            low_msg = re.sub(r"[^\w\sçğıöşüÇĞİÖŞÜ]", " ", (user_message or "").lower()).strip()
            greeting_words = ("naber", "merhaba", "selam", "nasılsın", "nasilsin", "günaydın", "gunaydin",
                              "iyi akşamlar", "iyi aksamlar", "iyi geceler", "teşekkür", "tesekkur",
                              "sağ ol", "sag ol", "eyvallah", "kimsin", "adın ne", "adin ne",
                              "ne haber", "ne var ne yok", "görüşürüz", "gorusuruz", "hoşça kal")
            action_words = ("ara", "bul", "aç", "ac", "kapat", "çalıştır", "calistir", "yaz", "oku",
                            "sil", "hatırlat", "hatirlat", "ekran", "kamera", "masaüstü", "masaustu",
                            "şarkı", "sarki", "müzik", "muzik", "ses", "hava", "haber", "fiyat",
                            "dosya", "klasör", "klasor", "komut", "powershell", "web", "google",
                            "internet", "hatırla", "hatirla", "kaydet", "tıkla", "tikla")
            is_casual_greeting = (
                any(g in low_msg for g in greeting_words)
                and not any(a in low_msg.split() or a in low_msg for a in action_words)
                and len(low_msg.split()) <= 8
            )
            active_tools = [] if is_casual_greeting else [
                t for t in tools
                if ONLINE_MODE or t.get("function", {}).get("name") != "tool_web_search"
            ]
            payload = {
                "model": model,
                "messages": messages,
                "stream": False,
            }
            if active_tools:
                payload["tools"] = active_tools

            resp = requests.post(f"{OLLAMA_BASE_URL}/api/chat", json=payload, timeout=120)
            if resp.status_code != 200:
                yield f"data: {json.dumps({'status': 'error', 'message': f'Ollama error: {resp.text}'})}\n\n"
                return
            
            result = resp.json()
            message_obj = result.get("message", {})
            
            if "tool_calls" in message_obj and len(message_obj["tool_calls"]) > 0:
                messages.append(message_obj)
                
                for tc in message_obj["tool_calls"]:
                    func = tc.get("function", {})
                    name = func.get("name")
                    args = func.get("arguments", {})
                    
                    yield f"data: {json.dumps({'type': 'tool_call', 'name': name, 'args': args})}\n\n"
                    
                    tool_resp = {"status": "error", "error": "Unknown tool"}
                    if name == "tool_execute_command":
                        tool_resp = tool_execute_command(args.get("command", ""))
                    elif name == "tool_mouse_keyboard":
                        tool_resp = tool_mouse_keyboard(**args)
                    elif name == "tool_media_control":
                        tool_resp = tool_media_control(args.get("action", ""))
                    elif name == "tool_set_reminder":
                        tool_resp = tool_set_reminder(args.get("message", ""), int(args.get("minutes", 0)))
                    elif name == "tool_organize_desktop":
                        tool_resp = tool_organize_desktop()
                    elif name == "tool_web_search":
                        tool_resp = tool_web_search(args.get("query", ""))
                    elif name == "tool_read_file":
                        tool_resp = tool_read_file(args.get("path", ""))
                    elif name == "tool_remember":
                        tool_resp = tool_remember(args.get("text", ""))
                    elif name == "tool_recall":
                        tool_resp = tool_recall(args.get("query", ""))
                    
                    yield f"data: {json.dumps({'type': 'tool_response', 'name': name, 'response': tool_resp})}\n\n"
                    
                    messages.append({
                        "role": "tool",
                        "content": json.dumps(tool_resp)
                    })
                
                payload["messages"] = messages
                payload["stream"] = True
                payload.pop("tools", None)
                
                full_content = ""
                with requests.post(f"{OLLAMA_BASE_URL}/api/chat", json=payload, stream=True, timeout=120) as stream_resp:
                    for line in stream_resp.iter_lines():
                        if line:
                            try:
                                chunk = json.loads(line.decode('utf-8'))
                                content = chunk.get("message", {}).get("content", "")
                                if content:
                                    full_content += content
                                    yield f"data: {json.dumps({'status': 'chunk', 'content': content})}\n\n"
                            except Exception:
                                pass
                
                updated_history = list(history)
                updated_history.append({"role": "user", "content": user_message})
                updated_history.append({"role": "assistant", "content": full_content})
                if not is_god:
                    hermes_billing.consume_tokens(DATA_DIR, user_message, full_content)
                yield f"data: {json.dumps({'status': 'done', 'history': updated_history})}\n\n"
                return

            content = message_obj.get("content", "")
            yield f"data: {json.dumps({'status': 'chunk', 'content': content})}\n\n"
            
            updated_history = list(history)
            updated_history.append({"role": "user", "content": user_message})
            updated_history.append({"role": "assistant", "content": content})
            if not is_god:
                hermes_billing.consume_tokens(DATA_DIR, user_message, content)
            yield f"data: {json.dumps({'status': 'done', 'history': updated_history})}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'status': 'error', 'message': str(e)})}\n\n"

    return Response(generate_stream(), mimetype='text/event-stream')


if __name__ == '__main__':
    threading.Thread(target=ensure_ollama_running, daemon=True).start()
    try:
        import webview
        
        class Api:
            def toggle_fullscreen(self):
                window.toggle_fullscreen()
            
            def minimize(self):
                window.minimize()
                
            def close(self):
                window.destroy()
                
            def restart(self):
                window.destroy()
                import os
                import sys
                os.execl(sys.executable, sys.executable, *sys.argv)
                
        api = Api()
        window = webview.create_window('Hermes AI Agent', app, width=1024, height=768, js_api=api)
        webview.start()
    except ImportError:
        app.run(host='127.0.0.1', port=5000, debug=False)
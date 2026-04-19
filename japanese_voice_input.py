"""
日本語音声入力ツール v2 — 多服务商版
=============================================
支持任何兼容 OpenAI /v1/audio/transcriptions 接口的 API 服务商。

推荐的日语 STT 服务商（免费/便宜）:
  ① Groq       https://console.groq.com      免费额度很大，速度极快
  ② OpenAI     https://platform.openai.com   whisper-1，$0.006/分钟
  ③ Together AI https://api.together.ai       兼容 OpenAI 格式

注意: MiniMax 暂时没有 STT 接口，请用上面三个之一。

用法:
  1. pip install -r requirements_voice.txt
  2. 编辑下方 ★ 配置区，填入你的 API Key 和 base_url
  3. python japanese_voice_input.py
"""

import tkinter as tk
import threading
import tempfile
import os
import time
import queue
import numpy as np

try:
    import sounddevice as sd
    import soundfile as sf
except ImportError:
    raise SystemExit("[错误] pip install sounddevice soundfile")

try:
    from openai import OpenAI
except ImportError:
    raise SystemExit("[错误] pip install openai")

try:
    import pyautogui
    pyautogui.FAILSAFE = False
except ImportError:
    raise SystemExit("[错误] pip install pyautogui")

try:
    from pynput import keyboard as pynput_keyboard
except ImportError:
    raise SystemExit("[错误] pip install pynput")


# ========================================================================
#  ★ 配置区 — 只需修改这里
# ========================================================================

# 选择你的服务商，取消注释对应的三行：

# -- Groq（推荐，免费，速度最快）-----------------------------------------
API_KEY      = os.environ.get("GROQ_API_KEY", "gsk_你的Groq_Key填这里")
API_BASE_URL = "https://api.groq.com/openai/v1"
STT_MODEL    = "whisper-large-v3"

# -- OpenAI --------------------------------------------------------------
# API_KEY      = os.environ.get("OPENAI_API_KEY", "sk-你的Key")
# API_BASE_URL = "https://api.openai.com/v1"
# STT_MODEL    = "whisper-1"

# -- Together AI ----------------------------------------------------------
# API_KEY      = os.environ.get("TOGETHER_API_KEY", "你的Key")
# API_BASE_URL = "https://api.together.xyz/v1"
# STT_MODEL    = "openai/whisper-large-v3"

# -- 其他兼容 OpenAI 的服务商 ---------------------------------------------
# API_KEY      = "你的Key"
# API_BASE_URL = "https://你的服务商/v1"
# STT_MODEL    = "whisper-1"

# -- 录音参数 -------------------------------------------------------------
SAMPLE_RATE = 16000    # Hz
CHANNELS    = 1        # 单声道

# -- 快捷键（按住开始，松开转写）-----------------------------------------
# 默认: Ctrl + Shift + 空格
HOTKEY_MODIFIERS = {pynput_keyboard.Key.ctrl}
HOTKEY_KEY       = pynput_keyboard.Key.insert

# -- 窗口位置（右下角，可以拖动） -----------------------------------------
WINDOW_X_OFFSET = 40
WINDOW_Y_OFFSET = 80

# ========================================================================


class VoiceInputApp:
    def __init__(self):
        self.client = OpenAI(api_key=API_KEY, base_url=API_BASE_URL)

        self.root = tk.Tk()
        self._setup_window()
        self._setup_ui()

        self.is_recording = False
        self.audio_frames = []
        self.stream = None
        self.hotkey_active = False
        self.status_queue = queue.Queue()

        self._start_hotkey_listener()
        self.root.after(100, self._poll_status)

    # -- 窗口 -------------------------------------------------------------

    def _setup_window(self):
        self.root.title("音声入力")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.93)
        # 点击窗口不抢焦点（Windows 专用）
        self.root.wm_attributes("-toolwindow", True)

        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        w, h = 140, 140
        x = sw - w - WINDOW_X_OFFSET
        y = sh - h - WINDOW_Y_OFFSET
        self.root.geometry(f"{w}x{h}+{x}+{y}")

        self.root.bind("<ButtonPress-1>", self._drag_start)
        self.root.bind("<B1-Motion>",     self._drag_move)
        self._dx = self._dy = 0

    def _setup_ui(self):
        BG = "#1a1a2e"
        self.root.configure(bg=BG)

        self.btn = tk.Button(
            self.root,
            text="🎙",
            font=("Segoe UI Emoji", 38),
            bg="#16213e", fg="#e0e0e0",
            activebackground="#0f3460",
            relief="flat", bd=0, cursor="hand2", width=3,
            takefocus=0,   # 不抢键盘焦点
        )
        self.btn.pack(pady=(10, 2))
        self.btn.bind("<ButtonPress-1>",   self._on_btn_press)
        self.btn.bind("<ButtonRelease-1>", self._on_btn_release)
        # 整个窗口也不接受焦点
        self.root.attributes("-topmost", True)
        self.root.wm_attributes("-toolwindow", True)  # Windows: 不出现在 Alt+Tab

        self.status_var = tk.StringVar(value="按住录音")
        self.status_label = tk.Label(
            self.root, textvariable=self.status_var,
            font=("微软雅黑", 9), bg=BG, fg="#8892b0",
        )
        self.status_label.pack()

        # 显示当前服务商名
        parts = API_BASE_URL.replace("https://", "").split("/")
        provider_hint = parts[0].split(".")[-2] if "." in parts[0] else parts[0]
        tk.Label(
            self.root,
            text=f"Ctrl+Insert  [{provider_hint}]",
            font=("微软雅黑", 7), bg=BG, fg="#4a5568",
        ).pack()

    # -- 拖动 -------------------------------------------------------------

    def _drag_start(self, e):
        self._dx = e.x_root - self.root.winfo_x()
        self._dy = e.y_root - self.root.winfo_y()

    def _drag_move(self, e):
        self.root.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    # -- 录音 -------------------------------------------------------------

    def _start_recording(self):
        if self.is_recording:
            return
        self.is_recording = True
        self.audio_frames = []
        self._set_ui("🔴 録音中…", "#e53e3e", "#2d1515")

        def cb(indata, frames, t, status):
            if self.is_recording:
                self.audio_frames.append(indata.copy())

        self.stream = sd.InputStream(
            samplerate=SAMPLE_RATE, channels=CHANNELS,
            dtype="float32", callback=cb, blocksize=1024,
        )
        self.stream.start()

    def _stop_recording(self):
        if not self.is_recording:
            return
        self.is_recording = False
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None

        self._set_ui("⏳ 認識中…", "#d69e2e", "#2d2615")
        threading.Thread(target=self._transcribe, daemon=True).start()

    # -- 转写 -------------------------------------------------------------

    def _transcribe(self):
        if not self.audio_frames:
            self.status_queue.put(("reset", None))
            return

        audio = np.concatenate(self.audio_frames, axis=0)

        # 忽略太短的录音（< 0.4 秒）
        if len(audio) < SAMPLE_RATE * 0.4:
            self.status_queue.put(("reset", None))
            return

        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                tmp = f.name
            sf.write(tmp, audio, SAMPLE_RATE)

            with open(tmp, "rb") as f:
                resp = self.client.audio.transcriptions.create(
                    model=STT_MODEL,
                    file=f,
                    language="ja",
                    response_format="text",
                )

            os.unlink(tmp)

            text = resp.strip() if isinstance(resp, str) else resp.text.strip()
            if text:
                self.status_queue.put(("done", text))
            else:
                self.status_queue.put(("reset", None))

        except Exception as ex:
            print(f"[転写エラー] {ex}")
            self.status_queue.put(("error", str(ex)[:40]))

    # -- 打字 -------------------------------------------------------------

    def _type_text(self, text):
        """通过剪贴板将日语文字粘贴到当前输入框。"""
        time.sleep(0.25)      # 等焦点稳定回到输入框
        _clipboard_set(text)
        time.sleep(0.15)      # 等剪贴板写入完成
        pyautogui.hotkey("ctrl", "v")

    # -- 快捷键 -----------------------------------------------------------

    def _start_hotkey_listener(self):
        pressed = set()

        def norm(key):
            # 统一修饰键（左右ctrl视为同一个）
            if key in (pynput_keyboard.Key.ctrl_l, pynput_keyboard.Key.ctrl_r):
                return pynput_keyboard.Key.ctrl
            if key in (pynput_keyboard.Key.shift_l, pynput_keyboard.Key.shift_r):
                return pynput_keyboard.Key.shift
            if key in (pynput_keyboard.Key.alt_l, pynput_keyboard.Key.alt_r):
                return pynput_keyboard.Key.alt
            return key

        def on_press(key):
            k = norm(key)
            pressed.add(k)
            mods_ok = all(m in pressed for m in HOTKEY_MODIFIERS)
            if mods_ok and k == HOTKEY_KEY and not self.hotkey_active:
                self.hotkey_active = True
                self.root.after(0, self._start_recording)

        def on_release(key):
            k = norm(key)
            if self.hotkey_active and k == HOTKEY_KEY:
                self.hotkey_active = False
                self.root.after(0, self._stop_recording)
            pressed.discard(k)

        lst = pynput_keyboard.Listener(on_press=on_press, on_release=on_release)
        lst.daemon = True
        lst.start()

    # -- 按钮 -------------------------------------------------------------

    def _on_btn_press(self, e):
        # 先把焦点还给之前的窗口，再开始录音
        self.root.after(0, self._start_recording)
        return "break"   # 阻止按钮自身获取焦点

    def _on_btn_release(self, e):
        self._stop_recording()
        return "break"

    # -- UI ---------------------------------------------------------------

    def _set_ui(self, text, fg="#8892b0", btn_bg="#16213e"):
        self.status_var.set(text)
        self.status_label.configure(fg=fg)
        self.btn.configure(bg=btn_bg)

    def _poll_status(self):
        try:
            while True:
                cmd, data = self.status_queue.get_nowait()
                if cmd == "done":
                    preview = data[:14] + "…" if len(data) > 14 else data
                    self._set_ui(f"✅ {preview}", "#48bb78", "#152d1e")
                    threading.Thread(
                        target=self._type_text, args=(data,), daemon=True
                    ).start()
                    self.root.after(
                        2500, lambda: self._set_ui("按住录音", "#8892b0", "#16213e")
                    )
                elif cmd == "error":
                    self._set_ui("❌ " + data, "#e53e3e", "#16213e")
                    self.root.after(
                        4000, lambda: self._set_ui("按住录音", "#8892b0", "#16213e")
                    )
                elif cmd == "reset":
                    self._set_ui("按住录音", "#8892b0", "#16213e")
        except queue.Empty:
            pass
        self.root.after(80, self._poll_status)

    def run(self):
        self.root.mainloop()


# -- 剪贴板（pyperclip，最简单可靠）--------------------------------------

import pyperclip

def _clipboard_set(text: str) -> None:
    pyperclip.copy(text)

def _clipboard_get() -> str:
    return pyperclip.paste()


# -- 入口 -----------------------------------------------------------------

if __name__ == "__main__":
    print("=" * 55)
    print("  日本語音声入力ツール v2 起動中")
    print(f"  サービス: {API_BASE_URL}")
    print(f"  モデル:   {STT_MODEL}")
    print("  ● 悬浮按钮: 按住🎙 → 松开转写")
    print("  ● 快捷键:   Ctrl+Insert → 松开转写")
    print("=" * 55)

    is_placeholder = (
        "填这里" in API_KEY or "你的" in API_KEY or len(API_KEY) < 10
    )
    if is_placeholder:
        print("\n警告: 请先设置 API Key！")
        print("  Groq 注册（免费）: https://console.groq.com")
        print("  PowerShell 设置环境变量:")
        print("    $env:GROQ_API_KEY='gsk_xxxx'")
        print("  或直接编辑脚本顶部的 API_KEY 变量\n")

    app = VoiceInputApp()
    app.run()

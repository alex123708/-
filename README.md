# 日本語音声入力ツール / 日语语音输入工具

**日本語で話すと、カーソル位置に自動入力されるWindows用ツールです。**  
**说日语，自动识别并输入到光标所在位置的 Windows 工具。**

---

## スクリーンショット / 界面预览

画面右下に小さな浮きウィンドウが表示されます。  
屏幕右下角显示一个小悬浮窗。

```
┌──────────┐
│    🎙    │
│  按住录音  │
│Ctrl+Insert│
└──────────┘
```

---

## 特徴 / 特性

- 🎙 ボタンを押している間だけ録音 / 按住按钮或快捷键才录音，松开立即识别
- ⌨️ ショートカットキー `Ctrl+Insert` 対応 / 支持快捷键 `Ctrl+Insert`
- 🪟 常に最前面に表示、邪魔にならない / 悬浮置顶，不抢焦点
- 🌐 クラウドAPIで高精度な日本語認識 / 云端 API 日语识别准确率高
- 🔌 OpenAI互換APIなら何でも使える / 支持任何兼容 OpenAI 格式的服务商

---

## 必要環境 / 环境要求

- Windows 10 / 11
- Python 3.8 以上 / Python 3.8+
- マイク / 麦克风

---

## インストール / 安装

### 1. リポジトリをクローン / 克隆仓库

```bash
git clone https://github.com/你的用户名/japanese-voice-input.git
cd japanese-voice-input
```

### 2. 依存パッケージをインストール / 安装依赖

```bash
pip install -r requirements_voice.txt
```

または以下のコマンドでも直接インストールできます。  
或者直接运行以下命令安装：

```bash
pip install openai sounddevice soundfile numpy pyautogui pynput pyperclip
```

### 3. APIキーを取得 / 获取 API Key

以下のサービスから1つ選んでAPIキーを取得してください。  
从以下服务商中选一个，注册并获取 API Key：

| サービス / 服务商 | 料金 / 价格 | 登録 / 注册 |
|---|---|---|
| **Groq**（推奨 / 推荐） | 無料枠あり / 有免费额度 | https://console.groq.com |
| OpenAI | $0.006/分 | https://platform.openai.com |
| Together AI | 無料枠あり / 有免费额度 | https://api.together.ai |

### 4. APIキーを設定 / 配置 API Key

`japanese_voice_input.py` の先頭部分を編集してください。  
打开 `japanese_voice_input.py`，编辑顶部配置区：

```python
# Groq を使う場合 / 使用 Groq
API_KEY      = "gsk_ここにキーを入れる"
API_BASE_URL = "https://api.groq.com/openai/v1"
STT_MODEL    = "whisper-large-v3"
```

---

## 使い方 / 使用方法

```bash
python japanese_voice_input.py
```

| 操作 | 動作 / 效果 |
|---|---|
| 🎙 ボタンを押し続ける / 按住按钮 | 録音開始 / 开始录音 |
| ボタンを離す / 松开按钮 | 認識して入力 / 识别并输入 |
| `Ctrl+Insert` を押し続ける / 按住快捷键 | 録音開始 / 开始录音（任意窗口可用） |
| `Ctrl+Insert` を離す / 松开快捷键 | 認識して入力 / 识别并输入 |
| ウィンドウをドラッグ / 拖动悬浮窗 | 位置を移動 / 移动位置 |

---

## 仕組み / 工作原理

```
マイク録音 → WAVファイル → クラウドAPI（Whisper） → テキスト → クリップボード → Ctrl+V
麦克风录音 → WAV文件  → 云端API（Whisper）     → 文字   → 剪贴板     → Ctrl+V
```

---

## 依存ライブラリ / 依赖库

| ライブラリ / 库 | 用途 |
|---|---|
| `openai` | API通信 / API 调用 |
| `sounddevice` | マイク録音 / 麦克风录音 |
| `soundfile` | WAV書き出し / 保存 WAV |
| `numpy` | 音声データ処理 / 音频数据处理 |
| `pyautogui` | キー入力 / 模拟键盘 |
| `pynput` | ショートカット監視 / 监听快捷键 |
| `pyperclip` | クリップボード操作 / 剪贴板操作 |

---

## ライセンス / 许可证

Apache License 2.0 — 自由に使用・改変・配布できます / 可自由使用、修改、分发。

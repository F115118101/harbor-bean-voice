# Bean: Talk to Harbor Bean Café in Chinese, English, or Both

> A voice helper for the customers of a small café near NKUST: they ask by voice about prices, allergens and table bookings, in Chinese, English or both mixed, and Bean answers from the café's own data and speaks the answer back.

## Demo Video

[![Watch the demo video (2 min 27 s)](https://img.youtube.com/vi/Fp6LQGglT7U/hqdefault.jpg)](https://www.youtube.com/watch?v=Fp6LQGglT7U)

The customer in the video is my own voice; Bean and the narrator are synthetic voices. Everything said in the video is in [demo_video/TRANSCRIPT.md](demo_video/TRANSCRIPT.md).

## Screenshots

![A spoken conversation: a mixed Chinese-English order with its bill, an allergen question, and a table booking that is confirmed before it is saved](images/screen-conversation.png)

![Holding the microphone button: Bean is listening](images/screen-listening.png)

![With "Show tools" on: the house rules search (RAG) that answered the allergen question, with the chunk it found and its score](images/screen-tools-rag.png)

## 1. The Problem and Who It Is For

| | |
|---|---|
| The situation | Harbor Bean Café (港豆咖啡, made up) is a small café near the NKUST Nanzih campus. Students want to know if it is open, how much their order is, whether a dish has nuts, and they want to book a table for a study group, often in the evening, when nobody answers the phone. |
| Who uses it | NKUST students and people working nearby, on a phone or laptop browser. Many of them mix Chinese and English ("兩杯 large oat latte"). |
| The problem today | The staff are busy at the counter, and the same questions come every day. A general chatbot does not know this café's prices, discounts or rules, and a FAQ page cannot work out a bill or take a booking. Typing a long order on a phone is slow. |
| My goal | Ask in one spoken sentence and get a correct, short spoken answer in a few seconds: the right bill, the right allergen rule, a booking that is saved only after the customer says yes. |
| Its strengths | It answers only from the café's database and house rules (never from the model's memory), works out bills in code, understands mixed Chinese-English speech, and rewrites answers so they are easy to follow by ear. |

## 2. What It Does

- **Hold to talk** (or hold the space bar), speak, let go: Bean hears the question and answers by voice.
- Works out a **bill** with sizes, oat milk, own-cup and member discounts (`calculate_order`, in code).
- Answers **house rules** such as allergens, the study room or typhoon days by searching the rules (**RAG**), and names the source.
- **Books a table**: Bean reads the details back first, and the booking is saved only after the customer says yes.
- Replies in the **customer's language**, with a Taiwanese or an English voice, in one or two short sentences.
- A **"Show tools"** switch shows which tool Bean used, with its arguments and result.

## 3. How It Works

### System architecture

![System architecture](images/architecture.png)

The browser records the customer and sends a 16 kHz WAV file to the server. The **NKUST Asr** model (Whisper) turns it into text, and OpenCC turns any Simplified Chinese into Traditional. The text goes to **Bean**, the agent from my midterm project: **Furen-large** with tool calling and eight tools, which read the menu and bookings from SQLite, work out bills in code, and search the house rules with the NKUST **Embedding** model (bge-m3). The answer is rewritten for listening (short, prices as "yuan" or "dollars", phone numbers digit by digit) and **edge-tts** speaks it; the page plays it.

### Technologies and frameworks

| | What I used |
|---|---|
| Language | Python 3.10, JavaScript |
| Speech models and APIs | NKUST iAI `Asr` (Whisper) for speech to text, edge-tts (Microsoft neural voices `zh-TW-HsiaoChenNeural`, `en-US-AvaMultilingualNeural`) for text to speech; Groq Whisper or Gemini can replace the ASR in `.env` |
| LLM, agent or RAG | NKUST iAI `Furen-large` through the OpenAI library, with tool calling (8 tools); RAG over `cafe_rules.txt` with NKUST `Embedding` and cosine similarity in NumPy |
| User interface | A web page (HTML, CSS, JavaScript, MediaRecorder) served by FastAPI |
| Other libraries and tools | FastAPI, Uvicorn, SQLite, OpenCC, FFmpeg; Playwright, Pillow and FFmpeg to make the demo video |
| Where it runs | My laptop (Windows 11), no GPU needed; the models run on the NKUST iAI servers |

### The hardest part

**Mixed Chinese-English speech.** I first gave the speech model the menu names as a hint (Whisper's `prompt`), expecting better recognition of words like "oat milk". It made things worse: the transcript came back empty or cut short, and even a short hint turned some characters into Simplified Chinese. With no hint, "我要兩杯大杯拿鐵換 oat milk" was recognised correctly, so Bean sends no hint and converts Simplified to Traditional with OpenCC. When a word is still misheard ("O-Milk", "Omuk"), the agent usually understands it from the context and the menu, so the bill is still right.

**Written answers are not for the ears.** Answers written for the screen were long lists (a booking summary took 23 s to read aloud). Now the agent is told when its answer will be spoken, and the program rewrites prices, phone numbers and times before edge-tts reads them (`0912345678` → "0912, 345, 678", `14:00` → "2 p.m.").

## 4. Results

I tested the four demo turns (bill, allergens, booking summary, confirmation) in six conditions with [`eval/eval_voice.py`](eval/eval_voice.py). The audio goes through the running app exactly as the page sends it, and a turn passes only if Bean called the right tool and got the right result. Full results, with what the app heard and answered: [eval/results.md](eval/results.md).

| Condition | Passed |
|---|---|
| My voice | 4/4 |
| My voice, 1.2x faster | 4/4 |
| My voice + café noise, SNR 10 dB | 1/4 |
| My voice + café noise, SNR 5 dB | 0/4 |
| Other wording, synthetic voices | 4/4 |
| Other wording, synthetic voices + café noise, SNR 5 dB | 4/4 |

- **What works well**: clean speech in Chinese, English and mixed sentences: every turn passed, including small recognition mistakes that Bean still understood ("換Omuk" was still oat milk, NT$400). Bills come from code, and a booking is never saved before the customer says yes.
- **What does not work yet, and why**: background noise. With café noise (synthetic babble and pink noise) at 10 dB SNR, my voice failed 3 of 4 turns ("拿鐵換燒米", "提拉米蘇" became "吉蘭米餈"). The synthetic voices passed even at 5 dB, so testing only with synthetic speech would have made the app look better than it is. The noise was mixed into the files, so the browser's own noise suppression (on in the real page) was not part of this test.
- **Speed**: median per turn: speech recognition 0.6 s, the agent with tools 3.5 s, text to speech 0.6 s, so about 5 s from the end of speech to Bean's voice. In the demo video, with the browser and network included, the wait is 7 to 8 s.
- **What I would add next**: noise reduction before recognition, and testing with real café recordings; real-time talk with interruptions (Gemini Live API); matching sound-alike menu names to the menu (for example "迪賴米蘇" → 提拉米蘇).

## 5. How to Run It

1. Install the packages: `pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and put your own keys in it (an NKUST iAI key is enough: it is used for the chat model, the embedding model and the speech model). **Never upload `.env`.**
3. Run: `python app.py`, then open http://127.0.0.1:8000 (if port 8000 is taken, set `PORT=8010` in `.env`).
4. Allow the page to use the microphone, hold the round button, and speak.

A microphone and an internet connection are needed (the models and edge-tts are online services). I tested the page in Chromium, the engine of Chrome and Edge.

Optional:
- The voice test: `python eval/eval_voice.py` (needs FFmpeg and four recordings in `demo_video/my_voice/turn1.wav` … `turn4.wav`).
- The demo video: `pip install playwright pillow`, `python -m playwright install chromium`, then `python demo_video/make_video.py all` (needs FFmpeg).

## 6. AI Tools Used

- **Claude Code** (Claude Opus 5.5): helped me write the voice parts of the app, the new page design, the evaluation script, the demo video script (screen recording, narration, slides, subtitles) and this README.
- The NKUST `Furen-large` model translated the Chinese lines into English for the video subtitles.

## 7. References and Credits

- **Papers, articles and tutorials**: [Robust Speech Recognition via Large-Scale Weak Supervision (Whisper)](https://arxiv.org/abs/2212.04356); [BGE M3-Embedding](https://arxiv.org/abs/2402.03216); the course's term project guide, [dr-chenglung/term-project-guide](https://github.com/dr-chenglung/term-project-guide).
- **Documentation**: [OpenAI Python library](https://github.com/openai/openai-python) (speech to text, chat with tools), [FastAPI](https://fastapi.tiangolo.com/), [MDN MediaRecorder](https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder), [Playwright for Python](https://playwright.dev/python/), [FFmpeg filters](https://ffmpeg.org/ffmpeg-filters.html).
- **Models and services**: [NKUST iAI](https://www.iai.nkust.edu.tw/) `Asr`, `Furen-large` and `Embedding`; [edge-tts](https://github.com/rany2/edge-tts) (Microsoft Edge's online neural voices).
- **Data**: the café, its menu, prices, house rules, phone number and bookings are all made up by me for this project.
- **Voices**: the customer is my own voice. Bean and the narrator are synthetic voices from edge-tts (`zh-TW-HsiaoChenNeural`, `en-US-AvaMultilingualNeural`, `en-US-AndrewNeural`); the "other wording" test and the café babble noise also use edge-tts voices.
- **Images and icons**: screenshots of my own app; the architecture diagram and the video slides are drawn by `demo_video/make_video.py` (Pillow); the page icons are simple SVGs drawn for this project.
- **Code from others**: [opencc-python-reimplemented](https://github.com/yichen0831/opencc-python) for Simplified → Traditional Chinese. The agent, tools and RAG come from my midterm project, [harbor-bean-cafe](https://github.com/F115118101/harbor-bean-cafe), which grew from the course's Unit G-3 and H-1 customer service examples.

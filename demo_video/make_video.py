"""Make the demo video of Bean, the voice helper of Harbor Bean Café.

    python demo_video/make_video.py clips    # customer voice clips (draft: synthetic, see below)
    python demo_video/make_video.py record   # drive the REAL app in a browser and record the screen
    python demo_video/make_video.py build    # slides + narration + subtitles -> out/harbor-bean-voice-demo.mp4
    python demo_video/make_video.py all

The app must be running first (python app.py, http://127.0.0.1:8000 or the PORT in .env).

How the recording works: Playwright opens the app in Chromium and records the page. The page's microphone is
replaced by an audio clip: the mic button is held while the clip plays into the real MediaRecorder, so the
clip really goes through /api/asr -> the agent -> /api/tts, exactly like a customer speaking.

Real voices: put your own recordings in demo_video/my_voice/turn1.wav ... (one per CUSTOMER line below,
any format ffmpeg reads). A turn without your recording uses a synthetic edge-tts voice, and the video
then says so. Run `clips`, `record` and `build` again after adding recordings.
"""
import asyncio
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE / "out"
CLIPS = OUT / "clips"
MY_VOICE = HERE / "my_voice"
def _app_port():
    """The app's port: PORT in the app's .env, else 8000 (the same rule as app.py)."""
    env = HERE.parent / ".env"
    if env.exists():
        m = re.search(r"^\s*PORT\s*=\s*(\d+)", env.read_text(encoding="utf-8"), re.MULTILINE)
        if m:
            return int(m.group(1))
    return 8000


APP_URL = f"http://127.0.0.1:{_app_port()}/"
W, H = 1280, 720
PAGE_W, PAGE_H = 1120, 630          # the recorded page, inside the 1280x720 frame

# ----------------------------------------------------------------------------- the script
# (text the customer says, English subtitle, synthetic draft voice, banner shown during the turn)
CUSTOMER = [
    ("我要兩杯大杯拿鐵換 oat milk，還有一個 tiramisu，我有自備杯，總共多少？",
     "Two large lattes with oat milk and a tiramisu. I brought my own cups. How much?",
     "zh-TW-YunJheNeural", "1. A Chinese-English mixed order -> the bill is worked out in code"),
    ("Pesto pasta 裡面有堅果嗎？我對堅果過敏。",
     "Does the pesto pasta have nuts? I'm allergic to nuts.",
     "zh-TW-YunJheNeural", "2. Allergens -> house rules search (RAG)"),
    ("I'd like to book a table for four this Saturday at 2 p.m. My name is Lee, and my phone is 0912 345 678.",
     None, "en-US-AndrewNeural", "3. Booking in English: Bean reads the details back first..."),
    ("對，麻煩幫我訂。",
     "Yes, please book it.",
     "zh-TW-YunJheNeural", "3. ...and saves the booking only after the customer says yes"),
]

NARRATOR = "en-US-AndrewNeural"
DEMO_INTRO = "Here is the real app. I hold the button and speak."
NARRATOR_RATE = "+8%"
VOICE_SPEED = 1.2        # my recordings are played 1.2 times faster, same pitch (ffmpeg atempo)

# Slides before and after the demo: (name, narration)
SLIDES_BEFORE = [
    ("title", "This is Bean, a voice helper for Harbor Bean Café near NKUST. "
              "Talk to it in Chinese, English, or both."),
    ("problem", "At night, nobody answers the café's phone. But students still ask about prices, allergens "
                "and bookings, often in mixed Chinese and English."),
]
SLIDES_AFTER = [
    ("how", "The browser records the customer, and the NKUST speech model turns it into text. My midterm agent "
            "answers with eight tools: a database, bill maths in code, and a house rules search. "
            "The answer is rewritten for listening, and Edge TTS speaks it."),
    ("hard", "Mixed-language speech was the hardest part. A menu hint made the speech model worse, so I send none, "
             "and turn Simplified Chinese into Traditional. Spoken answers stay short, with prices and phone "
             "numbers rewritten to sound right."),
    ("end", "That's Bean. Thanks for watching!"),
]

def run(cmd, **kw):
    subprocess.run(cmd, check=True, **kw)


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                          str(path)], capture_output=True, text=True, encoding="utf-8",
                         errors="replace", check=True).stdout
    return float(out.strip())


async def tts_to_file(text, voice, path, rate="+0%"):
    """edge-tts to an MP3. Skipped when the same text was already spoken into this file (saves calls: the
    free service answers 429 when it gets too many)."""
    import edge_tts
    path = Path(path)
    stamp = path.with_suffix(".txt")
    wanted = f"{voice}|{rate}|{text}"
    if path.exists() and stamp.exists() and stamp.read_text(encoding="utf-8") == wanted:
        return
    for wait in (0, 5, 15, 30, 60):
        await asyncio.sleep(wait)
        try:
            await edge_tts.Communicate(text, voice, rate=rate).save(str(path))
            stamp.write_text(wanted, encoding="utf-8")
            return
        except Exception as error:
            print(f"  edge-tts: {str(error).split(',')[0]} - trying again")
    raise RuntimeError("edge-tts kept failing; wait a few minutes and run again")


# ----------------------------------------------------------------------------- 1. clips
def make_clips():
    CLIPS.mkdir(parents=True, exist_ok=True)
    info = []
    for i, (text, _, voice, _) in enumerate(CUSTOMER, 1):
        wav = CLIPS / f"turn{i}.wav"
        mine = sorted(MY_VOICE.glob(f"turn{i}.*")) if MY_VOICE.exists() else []
        if mine:
            src, real = mine[0], True
        else:
            src, real = CLIPS / f"turn{i}.mp3", False
            asyncio.run(tts_to_file(text, voice, src))
        speed = ["-af", f"atempo={VOICE_SPEED}"] if real and VOICE_SPEED != 1 else []
        run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), *speed, "-ar", "48000", "-ac", "1", str(wav)])
        info.append({"turn": i, "real_voice": real, "seconds": round(duration(wav), 2)})
        print(f"turn{i}: {'YOUR recording' if real else 'synthetic draft'} ({info[-1]['seconds']} s)")
    (CLIPS / "clips.json").write_text(json.dumps(info, indent=2), encoding="utf-8")


# ----------------------------------------------------------------------------- 2. record
FAKE_MIC = """
(() => {
  const ctx = new AudioContext({ sampleRate: 48000 });
  const dest = ctx.createMediaStreamDestination();
  navigator.mediaDevices.getUserMedia = async () => dest.stream;   // the clip is the microphone
  window.playClip = async (url) => {
    await ctx.resume();
    const buf = await ctx.decodeAudioData(await (await fetch(url)).arrayBuffer());
    const src = ctx.createBufferSource();
    src.buffer = buf; src.connect(dest); src.start();
    return buf.duration;
  };
})();
"""


def record():
    from playwright.sync_api import sync_playwright
    rec_dir = OUT / "recording"
    shots = OUT / "shots"
    rec_dir.mkdir(parents=True, exist_ok=True)
    shots.mkdir(parents=True, exist_ok=True)
    for old in rec_dir.glob("*.webm"):
        old.unlink()
    events = []

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required",
                                            "--disable-lcd-text"])   # no colour fringes on text
        # recorded at the size it is shown in the video (below the banner strip), so the text is not shrunk
        context = browser.new_context(viewport={"width": PAGE_W, "height": PAGE_H}, record_video_dir=str(rec_dir),
                                      record_video_size={"width": PAGE_W, "height": PAGE_H}, device_scale_factor=1)
        context.add_init_script(FAKE_MIC)
        context.route("**/demo-clips/*", lambda route: route.fulfill(
            path=str(CLIPS / route.request.url.rsplit("/", 1)[-1]), content_type="audio/wav"))
        page = context.new_page()
        t0 = time.time()                       # the video starts with the page
        page.goto(APP_URL)
        page.wait_for_selector(".msg.assistant")
        time.sleep(4.0)                        # room for the narrator's intro line

        for i, (text, subtitle, _, banner) in enumerate(CUSTOMER, 1):
            events.append({"type": "banner", "turn": i, "t": time.time() - t0, "text": banner})
            time.sleep(0.6)
            page.hover("#mic")
            page.mouse.down()
            time.sleep(0.3)
            seconds = page.evaluate(f"playClip('/demo-clips/turn{i}.wav')")
            events.append({"type": "customer", "turn": i, "t": time.time() - t0, "seconds": seconds,
                           "text": text, "subtitle": subtitle or text})
            time.sleep(seconds + 0.4)
            with page.expect_response(lambda r: "/api/tts" in r.url, timeout=180_000) as info:
                page.mouse.up()
            response = info.value
            if not response.ok:
                sys.exit(f"turn{i}: /api/tts failed ({response.status}): {response.text()[:200]}. Run record again.")
            mp3 = OUT / f"bean{i}.mp3"
            mp3.write_bytes(response.body())
            t_tts = time.time() - t0
            answer = json.loads(response.request.post_data)["text"]
            heard = page.locator(".msg.user").last.inner_text()
            seconds_tts = duration(mp3)
            events.append({"type": "bean", "turn": i, "t": t_tts, "seconds": seconds_tts, "text": answer,
                           "asr": heard})
            print(f"turn{i}: ASR heard: {heard}\n       Bean: {answer}")
            time.sleep(1.0)
            page.screenshot(path=str(shots / f"turn{i}.png"))
            time.sleep(max(seconds_tts - 1.0, 0) + 0.8)

        time.sleep(1.0)
        events.append({"type": "end", "t": time.time() - t0})
        video = page.video
        context.close()
        Path(video.path()).replace(rec_dir / "demo.webm")
        browser.close()
    (OUT / "events.json").write_text(json.dumps(events, ensure_ascii=False, indent=2), encoding="utf-8")


# ----------------------------------------------------------------------------- 3. build
BG, INK, ACCENT, SOFT = (250, 245, 238), (52, 38, 28), (176, 106, 56), (122, 106, 90)


def font(size, bold=False, cjk=False):
    from PIL import ImageFont
    name = "C:/Windows/Fonts/msjh.ttc" if cjk else ("C:/Windows/Fonts/arialbd.ttf" if bold else
                                                    "C:/Windows/Fonts/arial.ttf")
    return ImageFont.truetype(name, size)


def draw_slide(name, path):
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    def box(x, y, w, h, title, sub="", fill=(255, 255, 255), edge=ACCENT):
        d.rounded_rectangle((x, y, x + w, y + h), 14, fill=fill, outline=edge, width=3)
        d.text((x + w / 2, y + (h / 2 - 12 if sub else h / 2)), title, font=font(22, True), fill=INK, anchor="mm")
        if sub:
            for k, line in enumerate(sub.split("\n")):
                d.text((x + w / 2, y + h / 2 + 16 + k * 22), line, font=font(16), fill=SOFT, anchor="mm")

    def arrow(x1, y1, x2, y2):
        d.line((x1, y1, x2, y2), fill=ACCENT, width=4)
        if x2 > x1:
            d.polygon([(x2, y2), (x2 - 12, y2 - 7), (x2 - 12, y2 + 7)], fill=ACCENT)
        elif x2 < x1:
            d.polygon([(x2, y2), (x2 + 12, y2 - 7), (x2 + 12, y2 + 7)], fill=ACCENT)
        else:
            d.polygon([(x2, y2), (x2 - 7, y2 - 12), (x2 + 7, y2 - 12)], fill=ACCENT)

    if name == "title":
        d.text((W / 2, 200), "☕", font=ImageFont.truetype("C:/Windows/Fonts/seguiemj.ttf", 90), fill=ACCENT,
               anchor="mm", embedded_color=True)
        d.text((W / 2, 320), "Bean", font=font(76, True), fill=INK, anchor="mm")
        d.text((W / 2, 400), "the voice helper of Harbor Bean Café  港豆咖啡", font=font(34, cjk=True), fill=INK,
               anchor="mm")
        d.text((W / 2, 455), "Talk to it in Chinese, English, or both", font=font(26), fill=SOFT, anchor="mm")
        d.text((W / 2, 540), "Deep Learning term project · NKUST · 2026", font=font(20), fill=SOFT, anchor="mm")
    elif name == "problem":
        d.text((80, 70), "The problem", font=font(48, True), fill=INK)
        items = ["Evenings: nobody answers the café's phone",
                 "Same questions every day: prices, allergens, bookings",
                 "Customers mix languages: 「兩杯 large oat latte」",
                 "A general chatbot doesn't know this café's prices or rules"]
        for k, t in enumerate(items):
            d.ellipse((90, 181 + k * 80, 108, 199 + k * 80), fill=ACCENT)
            d.text((130, 190 + k * 80), t, font=font(30, cjk=True), fill=INK, anchor="lm")
        d.text((80, 520), "Bean: a voice helper that answers from the café's own data", font=font(30, True),
               fill=ACCENT)
    elif name == "how":
        d.text((60, 40), "How it works", font=font(44, True), fill=INK)
        box(40, 130, 210, 110, "Browser", "hold to talk\n16 kHz WAV")
        box(320, 130, 210, 110, "Speech → text", "NKUST Asr\n+ Simplified→Traditional")
        box(600, 120, 300, 130, "Bean agent", "Furen-large\ntool calling, 8 tools", fill=(255, 248, 238))
        box(970, 130, 270, 110, "Rewrite for ears", "short answer, prices,\nphone numbers")
        box(530, 310, 180, 95, "SQLite", "menu, bookings")
        box(790, 310, 180, 95, "House rules", "RAG, Embedding")
        box(970, 450, 270, 110, "Text → speech", "edge-tts\nzh-TW / en-US voice")
        box(40, 450, 210, 110, "Browser", "plays the answer")
        arrow(250, 185, 320, 185); arrow(530, 185, 600, 185); arrow(900, 185, 970, 185)
        arrow(1105, 240, 1105, 450); arrow(970, 505, 250, 505)
        d.line((750, 250, 750, 280), fill=SOFT, width=3); d.line((620, 280, 880, 280), fill=SOFT, width=3)
        arrow(620, 280, 620, 310); arrow(880, 280, 880, 310)
    elif name == "hard":
        d.text((80, 60), "The hardest part", font=font(48, True), fill=INK)
        d.text((80, 150), "Mixed Chinese-English speech (NKUST Asr)", font=font(32, True), fill=ACCENT)
        rows = [("Menu names as a hint (prompt)", "empty or cut-off transcript"),
                ("No hint", "「我要兩杯大杯拿鐵換Oat Milk…」 correct"),
                ("Simplified characters back", "→ converted to Traditional (OpenCC)")]
        for k, (a, b) in enumerate(rows):
            y = 210 + k * 50
            d.text((100, y), a, font=font(26), fill=INK)
            d.text((560, y), ("" if b.startswith("→") else "→  ") + b, font=font(26, cjk=True), fill=INK)
        d.text((80, 385), "Written answers are not for the ears", font=font(32, True), fill=ACCENT)
        d.text((100, 445), "Spoken answers: one or two sentences, no lists", font=font(26), fill=INK)
        d.text((100, 490), "NT$400 → 「400元」 / \"400 dollars\"    07-765-4321 → digit by digit",
               font=font(26, cjk=True), fill=INK)
    elif name == "end":
        d.text((W / 2, 170), "☕", font=ImageFont.truetype("C:/Windows/Fonts/seguiemj.ttf", 80), fill=ACCENT,
               anchor="mm", embedded_color=True)
        d.text((W / 2, 270), "Bean", font=font(70, True), fill=INK, anchor="mm")
        d.text((W / 2, 350), "a café helper you can just talk to", font=font(32), fill=SOFT, anchor="mm")
        d.text((W / 2, 430), "github.com/F115118101/harbor-bean-voice", font=font(28, True), fill=ACCENT,
               anchor="mm")
    img.save(path)


def translate(text, customer=False):
    """English subtitle for Chinese text, with the NKUST chat model from the app's .env.
    customer=True: it is a speech-recognition transcript, which may have small mistakes."""
    if not re.search(r"[一-鿿]", text):
        return text
    from dotenv import load_dotenv
    from openai import OpenAI
    load_dotenv(HERE.parent / ".env")
    client = OpenAI(base_url=os.getenv("LLM_API_URL"), api_key=os.getenv("API_KEY"), timeout=60)
    r = client.chat.completions.create(model=os.getenv("MODEL_NAME"), temperature=0, messages=[
        {"role": "system", "content": (
            "Translate the text into simple, natural English. Keep NT$ prices and numbers exactly. "
            + ("It is what a café customer said to the café's voice helper, written by speech recognition, so "
               "it may contain mistakes (sound-alike words, e.g. O-Milk = oat milk, 把我定 = 幫我訂 'book it for "
               "me'). Translate what the customer meant. " if customer else "")
            + "Output only the translation.")},
        {"role": "user", "content": text}])
    return r.choices[0].message.content.strip()


def ass_time(t):
    t = max(t, 0)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def ass_text(t):
    return t.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\n", " ")


def spread(text, start, seconds):
    """Split a long line into sentence pieces and give each a share of the time by its length."""
    pieces, cur = [], ""
    for part in re.split(r"(?<=[.!?。！？])\s+", text.strip()):
        if cur and len(cur) + len(part) > 110:
            pieces.append(cur)
            cur = part
        else:
            cur = f"{cur} {part}".strip()
    if cur:
        pieces.append(cur)
    total = sum(len(x) for x in pieces) or 1
    out, t = [], start
    for x in pieces:
        dt = seconds * len(x) / total
        out.append((t, t + dt, x))
        t += dt
    return out


def build():
    seg_dir = OUT / "segments"
    seg_dir.mkdir(parents=True, exist_ok=True)
    events = json.loads((OUT / "events.json").read_text(encoding="utf-8"))
    clip_info = json.loads((CLIPS / "clips.json").read_text(encoding="utf-8"))
    synthetic_customers = not all(c["real_voice"] for c in clip_info)

    note = ("Bean and the narrator are synthetic voices; "
            + ("so are the customer voices in this draft." if synthetic_customers
               else f"the customer is my real voice, played {VOICE_SPEED} times faster."))
    slides_after = SLIDES_AFTER[:-1] + [(SLIDES_AFTER[-1][0], SLIDES_AFTER[-1][1] + " " + note)]

    segments, subs, clock = [], [], 0.0
    rows = []          # (time, speaker, what was said, English or None) for TRANSCRIPT.md

    def slide_segment(name, narration):
        nonlocal clock
        png, mp3, mp4 = seg_dir / f"{name}.png", seg_dir / f"{name}.mp3", seg_dir / f"{name}.mp4"
        draw_slide(name, png)
        asyncio.run(tts_to_file(narration, NARRATOR, mp3, rate=NARRATOR_RATE))
        speech = duration(mp3)
        length = speech + 0.8
        run(["ffmpeg", "-loglevel", "error", "-y", "-loop", "1", "-framerate", "30", "-i", str(png),
             "-i", str(mp3), "-af", f"adelay=400|400,apad", "-t", f"{length:.2f}", "-r", "30",
             "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", "-ac", "2", str(mp4)])
        subs.extend(("Sub", a, b, x) for a, b, x in spread(narration, clock + 0.4, speech))
        rows.append((clock + 0.4, "Narrator", narration, None))
        segments.append(mp4)
        clock += duration(mp4)

    for name, narration in SLIDES_BEFORE:
        slide_segment(name, narration)

    # --- the demo: the recorded screen, with the clips and Bean's voice put back at their times
    demo_start = clock
    end = next(e["t"] for e in events if e["type"] == "end")
    intro_mp3 = seg_dir / "demo_intro.mp3"
    asyncio.run(tts_to_file(DEMO_INTRO, NARRATOR, intro_mp3, rate=NARRATOR_RATE))
    inputs, delays = [str(intro_mp3)], [0.8]
    subs.extend(("Sub", a, b, x) for a, b, x in spread(DEMO_INTRO, demo_start + 0.8, duration(intro_mp3)))
    rows.append((demo_start + 0.8, "Narrator", DEMO_INTRO, None))
    turns = [e for e in events if e["type"] in ("banner", "customer", "bean")]
    for k, e in enumerate(turns):
        if e["type"] == "banner":
            nxt = next((x["t"] for x in turns[k + 1:] if x["type"] == "banner"), end)
            subs.append(("Banner", demo_start + e["t"], demo_start + nxt - 0.2, e["text"]))
            rows.append((demo_start + e["t"], "Scene", e["text"], None))
        elif e["type"] == "customer":
            inputs.append(str(CLIPS / f"turn{e['turn']}.wav"))
            delays.append(e["t"])
            # the subtitle is what the app really heard (in English), so the customer may say it in their own words
            heard = next((x.get("asr") for x in turns if x["type"] == "bean" and x["turn"] == e["turn"]), "")
            said_en = translate(heard, customer=True) if heard else e["subtitle"]
            subs.append(("Customer", demo_start + e["t"], demo_start + e["t"] + e["seconds"] + 0.6,
                         "Customer: " + said_en))
            rows.append((demo_start + e["t"], "Customer", heard or e["text"], said_en if said_en != heard else None))
        else:
            inputs.append(str(OUT / f"bean{e['turn']}.mp3"))
            delays.append(e["t"])
            english = translate(re.sub(r"\s*\(source:[^)]*\)|（?來源[:：][^\n）]*）?", "", e["text"]))
            rows.append((demo_start + e["t"], "Bean", e["text"], english if english != e["text"] else None))
            for a, b, x in spread(english, demo_start + e["t"], e["seconds"]):
                subs.append(("Sub", a, b, ("Bean: " if a == demo_start + e["t"] else "") + x))

    demo_mp4 = seg_dir / "demo.mp4"
    cmd = ["ffmpeg", "-loglevel", "error", "-y", "-i", str(OUT / "recording" / "demo.webm")]
    for x in inputs:
        cmd += ["-i", x]
    filt = ";".join(f"[{k + 1}:a]aresample=48000,aformat=channel_layouts=stereo,"
                    f"adelay={int(d * 1000)}|{int(d * 1000)}[a{k}]" for k, d in enumerate(delays))
    filt += ";" + "".join(f"[a{k}]" for k in range(len(inputs))) + \
            f"amix=inputs={len(inputs)}:normalize=0,apad[aout]"
    # the page is shrunk a little so the banner gets its own strip and covers nothing
    filt += (f";[0:v]scale={PAGE_W}:{PAGE_H},pad={W}:{H}:{(W - PAGE_W) // 2}:78:"
             f"color=0x{BG[0]:02x}{BG[1]:02x}{BG[2]:02x}[vout]")
    cmd += ["-filter_complex", filt, "-map", "[vout]", "-map", "[aout]", "-t", f"{end:.2f}", "-r", "30",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", "-ac", "2", str(demo_mp4)]
    run(cmd)
    segments.append(demo_mp4)
    clock += duration(demo_mp4)

    for name, narration in slides_after:
        slide_segment(name, narration)

    # --- join, then burn in the subtitles
    (seg_dir / "list.txt").write_text("".join(f"file '{s.name}'\n" for s in segments), encoding="utf-8")
    joined = OUT / "joined.mp4"
    run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", "list.txt",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30", "-c:a", "aac", "-ar", "48000", str(joined)],
        cwd=seg_dir)

    ass = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 0", "",
           "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
           "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
           "Alignment, MarginL, MarginR, MarginV, Encoding",
           "Style: Sub,Arial,30,&H00FFFFFF,&H00FFFFFF,&H00000000,&HA0000000,0,0,0,0,100,100,0,0,3,2,0,2,90,90,28,1",
           "Style: Customer,Arial,30,&H0080E6FF,&H0080E6FF,&H00000000,&HA0000000,1,0,0,0,100,100,0,0,3,2,0,2,"
           "90,90,28,1",
           "Style: Banner,Arial,28,&H00FFFFFF,&H00FFFFFF,&H00386AB0,&H00386AB0,1,0,0,0,100,100,0,0,3,9,0,8,"
           "40,40,20,1",
           "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for style, a, b, text in sorted(subs, key=lambda s: s[1]):
        ass.append(f"Dialogue: 0,{ass_time(a)},{ass_time(b)},{style},,0,0,0,,{ass_text(text)}")
    (OUT / "subs.ass").write_text("\n".join(ass) + "\n", encoding="utf-8-sig")

    final = OUT / "harbor-bean-voice-demo.mp4"
    run(["ffmpeg", "-loglevel", "error", "-y", "-i", "joined.mp4", "-vf", "ass=subs.ass", "-c:v", "libx264",
         "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000",
         "-c:a", "aac", "-b:a", "160k",
         "-movflags", "+faststart", final.name], cwd=OUT)
    # an SRT file too, for YouTube's subtitle upload (the banners are left out)
    srt = []
    for n, (style, a, b, text) in enumerate(sorted((s for s in subs if s[0] != "Banner"), key=lambda s: s[1]), 1):
        f = lambda t: f"{int(t // 3600):02d}:{int(t % 3600 // 60):02d}:{int(t % 60):02d},{int(t % 1 * 1000):03d}"
        srt.append(f"{n}\n{f(a)} --> {f(b)}\n{text}\n")
    (OUT / "harbor-bean-voice-demo.en.srt").write_text("\n".join(srt), encoding="utf-8")
    write_transcript(rows, duration(final), synthetic_customers)
    print(f"done: {final} ({duration(final):.1f} s)")


def write_transcript(rows, total, synthetic_customers):
    """demo_video/TRANSCRIPT.md: everything said in the video, with times."""
    mmss = lambda t: f"{int(t // 60)}:{int(t % 60):02d}"
    out = ["# Demo video transcript", "",
           f"Length {mmss(total)}. Times are minutes:seconds in the video.", "",
           "- **Narrator**: synthetic voice (Microsoft Edge TTS, en-US-AndrewNeural)",
           "- **Customer**: " + ("synthetic voice in this draft" if synthetic_customers else
                                 f"my own voice, recorded and played {VOICE_SPEED}x faster (same pitch); "
                                 "the audio goes through the real app"),
           "- **Bean**: the app's own answer, spoken by Microsoft Edge TTS (zh-TW-HsiaoChenNeural or "
           "en-US-AvaMultilingualNeural)",
           "- The customer lines are written as the app's speech recognition heard them (small recognition "
           "mistakes kept), because that text is what Bean answered.", ""]
    for t, who, text, extra in sorted(rows, key=lambda r: r[0]):
        if who == "Scene":
            out += [f"### {mmss(t)}  {text}", ""]
            continue
        out.append(f"**[{mmss(t)}] {who}:** {text.strip()}")
        if extra:
            out.append(f"> English: {extra.strip()}")
        out.append("")
    (HERE / "TRANSCRIPT.md").write_text("\n".join(out), encoding="utf-8")


if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "all"
    if stage in ("clips", "all"):
        make_clips()
    if stage in ("record", "all"):
        record()
    if stage in ("build", "all"):
        build()

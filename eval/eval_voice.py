"""Voice evaluation: the four demo turns, spoken in several conditions, through the running app.

    python app.py                 (in another terminal)
    python eval/eval_voice.py     -> eval/results.md (and eval/results.json)

Each condition is one conversation of four turns, sent exactly as the page sends them:
the audio goes to /api/asr, the text goes to /api/chat (voice mode). A turn passes only if the agent
called the right tool and got the right result, so a misheard word that Bean still understood counts as a pass:
  1. the bill            calculate_order gave total NT$400 (2 large oat-milk lattes + tiramisu - own cups)
  2. allergens           search_cafe_rules was used and the answer says the pesto pasta has nuts
  3. booking summary     reserve_table summarised (not saved): Lee, 0912345678, Saturday, 14:00, 4 people
  4. "yes, book it"      reserve_table saved that booking
Bookings made by this test are deleted from cafe_app.db at the end.

Audio: "mine" is the student's own recordings (demo_video/my_voice, not in the repository).
The other wording is spoken by edge-tts voices. The café noise is made here: four synthetic voices talking at
once (babble) plus pink noise, mixed in at a chosen signal-to-noise ratio (SNR).
"""
import asyncio
import json
import re
import sqlite3
import subprocess
import sys
import time
import urllib.request
import uuid
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
ROOT = HERE.parent
OUT = HERE / "out"
MY_VOICE = ROOT / "demo_video" / "my_voice"
sys.path.insert(0, str(ROOT / "demo_video"))
from make_video import APP_URL, tts_to_file  # noqa: E402

RATE = 16000

OTHER_WORDING = [   # (text, voice)
    ("兩杯大杯燕麥奶拿鐵，再加一份提拉米蘇，我自己帶杯子，總共多少錢？", "zh-TW-HsiaoYuNeural"),
    ("請問青醬義大利麵有沒有堅果？我會過敏。", "zh-TW-YunJheNeural"),
    ("Can I reserve a table for four on Saturday at two in the afternoon? I'm Lee, and my number is 0912 345 678.",
     "en-GB-SoniaNeural"),
    ("沒錯，幫我訂吧。", "zh-TW-HsiaoYuNeural"),
]
BABBLE = [          # unrelated café talk for the background noise
    ("今天的報告你寫完了嗎？我還差兩頁，等一下要去圖書館。", "zh-TW-YunJheNeural"),
    ("I think the bus comes every fifteen minutes, but it was late again this morning.", "en-US-GuyNeural"),
    ("那家早餐店的蛋餅很好吃，下次一起去，週末人比較多要排隊。", "zh-TW-HsiaoChenNeural"),
    ("Did you see the game last night? It went into overtime and nobody left the stadium.", "en-US-JennyNeural"),
]

CONDITIONS = [      # (name, source, speed, snr_db or None)
    ("My voice", "mine", 1.0, None),
    ("My voice, 1.2x faster", "mine", 1.2, None),
    ("My voice + café noise, SNR 10 dB", "mine", 1.0, 10),
    ("My voice + café noise, SNR 5 dB", "mine", 1.0, 5),
    ("Other wording, synthetic voices", "other", 1.0, None),
    ("Other wording, synthetic voices + café noise, SNR 5 dB", "other", 1.0, 5),
]


# ----------------------------------------------------------------------------- audio
def load(path, speed=1.0):
    """Any audio file -> 16 kHz mono float array (ffmpeg does the decoding and the speed change)."""
    af = ["-af", f"atempo={speed}"] if speed != 1.0 else []
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), *af, "-ac", "1", "-ar", str(RATE),
                          "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768


def wav_bytes(x):
    x = np.clip(x, -1, 1)
    path = OUT / f"tmp-{uuid.uuid4().hex}.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    data = path.read_bytes()
    path.unlink()
    return data


def rms(x):
    return float(np.sqrt(np.mean(x ** 2)) + 1e-9)


def make_noise():
    """Café noise: four voices at once + pink noise, about 30 s, normalised."""
    out = OUT / "cafe_noise.wav"
    if out.exists():
        return load(out)
    parts = []
    for k, (text, voice) in enumerate(BABBLE):
        mp3 = OUT / f"babble{k}.mp3"
        asyncio.run(tts_to_file(text, voice, mp3))
        x = load(mp3)
        parts.append(np.tile(x, int(np.ceil(30 * RATE / len(x))))[: 30 * RATE])
    babble = sum(np.roll(p, k * RATE * 2) for k, p in enumerate(parts))
    pink = load_pink(30)
    noise = babble / rms(babble) + 0.5 * pink / rms(pink)
    noise = 0.25 * noise / rms(noise) * 0.4
    out.write_bytes(wav_bytes(noise))
    return load(out)


def load_pink(seconds):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i",
                          f"anoisesrc=color=pink:sample_rate={RATE}:duration={seconds}", "-ac", "1",
                          "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768


def add_noise(speech, noise, snr_db, offset):
    seg = np.roll(noise, -offset)[: len(speech)]
    seg = seg * (rms(speech) / rms(seg)) / (10 ** (snr_db / 20))
    mixed = speech + seg
    return mixed / max(1.0, float(np.max(np.abs(mixed))) / 0.95)


def clips(source):
    if source == "mine":
        return [MY_VOICE / f"turn{i}.wav" for i in range(1, 5)]
    paths = []
    for i, (text, voice) in enumerate(OTHER_WORDING, 1):
        mp3 = OUT / f"other{i}.mp3"
        asyncio.run(tts_to_file(text, voice, mp3))
        paths.append(mp3)
    return paths


# ----------------------------------------------------------------------------- the app
def post_asr(audio):
    boundary = uuid.uuid4().hex
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"speech.wav\"\r\n"
            f"Content-Type: audio/wav\r\n\r\n").encode() + audio + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(APP_URL + "api/asr", data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)["text"]


def post_json(path, payload, raw=False):
    req = urllib.request.Request(APP_URL + path, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read() if raw else json.load(r)


def calls(trace, tool):
    return [t for t in trace if t["tool"] == tool and isinstance(t.get("result"), dict)]


def check(turn, answer, trace):
    """(passed, reason)"""
    if turn == 1:
        totals = [c["result"].get("total") for c in calls(trace, "calculate_order")]
        return (400 in totals, f"total {totals[-1] if totals else 'not calculated'}")
    if turn == 2:
        used = bool(calls(trace, "search_cafe_rules"))
        nuts = bool(re.search(r"松子|堅果|pine|nut", answer, re.IGNORECASE))
        return (used and nuts, ("rules searched" if used else "no rules search") + (", nuts named" if nuts else ""))
    summaries = [c["result"] for c in calls(trace, "reserve_table")]
    if turn == 3:
        for r in summaries:
            s = r.get("summary") or {}
            if (not r.get("saved") and s.get("people") == 4 and s.get("weekday") == "Saturday"
                    and "14" in str(s.get("time")) and re.sub(r"\D", "", str(s.get("phone"))) == "0912345678"):
                return True, f"summary {s.get('date')} {s.get('time')}, 4 people"
        return False, "no correct summary" + (f": {summaries[-1]}" if summaries else " (Bean asked or answered)")
    saved = [r for r in summaries if r.get("saved")]
    return (bool(saved), f"saved #{saved[0]['reservation_number']}" if saved else "not saved")


def last_booking_id():
    db = sqlite3.connect(ROOT / "cafe_app.db")
    n = db.execute("SELECT COALESCE(MAX(reservation_id), 0) FROM reservations").fetchone()[0]
    db.close()
    return n


def delete_bookings_after(n):
    db = sqlite3.connect(ROOT / "cafe_app.db")
    db.execute("DELETE FROM reservations WHERE reservation_id > ?", (n,))
    db.commit()
    db.close()


# ----------------------------------------------------------------------------- run
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if not all(p.exists() for p in clips("mine")):
        sys.exit("demo_video/my_voice/turn1-4.wav are missing (record them first).")
    noise = make_noise()
    first_id = last_booking_id()
    results = []
    try:
        for c_index, (name, source, speed, snr) in enumerate(CONDITIONS):
            history = []
            print(f"\n== {name}")
            for turn, path in enumerate(clips(source), 1):
                speech = load(path, speed)
                if snr is not None:
                    speech = add_noise(speech, noise, snr, offset=(c_index * 4 + turn) * RATE * 3)
                t0 = time.time()
                heard = post_asr(wav_bytes(speech))
                t_asr = time.time() - t0
                history.append({"role": "user", "content": heard})
                t0 = time.time()
                data = post_json("api/chat", {"messages": history, "voice": True})
                t_agent = time.time() - t0
                answer = data["answer"]
                history.append({"role": "assistant", "content": answer})
                t_tts = None
                if c_index == 0:            # the speech side is the same for every condition: time it once
                    t0 = time.time()
                    post_json("api/tts", {"text": answer}, raw=True)
                    t_tts = time.time() - t0
                passed, reason = check(turn, answer, data.get("trace", []))
                results.append({"condition": name, "turn": turn, "audio_seconds": round(len(speech) / RATE, 1),
                                "heard": heard, "answer": answer, "passed": passed, "reason": reason,
                                "asr_s": round(t_asr, 2), "agent_s": round(t_agent, 2),
                                "tts_s": None if t_tts is None else round(t_tts, 2)})
                print(f"  {turn} {'PASS' if passed else 'FAIL'}  heard: {heard}\n           {reason}")
    finally:
        delete_bookings_after(first_id)
    (HERE / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    write_report(results)


def write_report(results):
    names = [c[0] for c in CONDITIONS]
    lines = ["# Voice evaluation results", "",
             f"Run on {time.strftime('%Y-%m-%d')} with `python eval/eval_voice.py` (NKUST Asr + Furen-large, "
             "the app running on my laptop). One conversation of the four demo turns per condition; a turn passes "
             "only if Bean called the right tool and got the right result (see the script for the checks).", "",
             "| Condition | 1. Bill | 2. Allergens | 3. Booking summary | 4. Confirm | Passed |",
             "|---|---|---|---|---|---|"]
    for n in names:
        rows = [r for r in results if r["condition"] == n]
        cells = ["✅" if r["passed"] else "❌" for r in rows]
        lines.append(f"| {n} | " + " | ".join(cells) + f" | {sum(r['passed'] for r in rows)}/{len(rows)} |")
    total = sum(r["passed"] for r in results)
    asr = [r["asr_s"] for r in results]
    agent = [r["agent_s"] for r in results]
    tts = [r["tts_s"] for r in results if r["tts_s"] is not None]
    lines += ["", f"**Total: {total}/{len(results)} turns passed.**", "",
              "## Speed (seconds per turn)", "",
              "| Step | Median | Slowest |", "|---|---|---|",
              f"| Speech recognition (/api/asr) | {np.median(asr):.1f} | {max(asr):.1f} |",
              f"| Agent with tools (/api/chat) | {np.median(agent):.1f} | {max(agent):.1f} |",
              f"| Text to speech (/api/tts) | {np.median(tts):.1f} | {max(tts):.1f} |", "",
              "## What the app heard and answered", ""]
    for n in names:
        lines += [f"### {n}", "", "| Turn | Heard (ASR) | Bean's answer | Check |", "|---|---|---|---|"]
        for r in (x for x in results if x["condition"] == n):
            cell = lambda s: s.replace("|", "/").replace("\n", " ")
            lines.append(f"| {r['turn']} | {cell(r['heard'])} | {cell(r['answer'])} | "
                         f"{'✅' if r['passed'] else '❌'} {cell(r['reason'])} |")
        lines.append("")
    (HERE / "results.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"\n{total}/{len(results)} passed -> eval/results.md")


if __name__ == "__main__":
    main()

# Voice evaluation results

Run on 2026-12-24 with `python eval/eval_voice.py` (NKUST Asr + Furen-large, the app running on my laptop). One conversation of the four demo turns per condition; a turn passes only if Bean called the right tool and got the right result (see the script for the checks).

| Condition | 1. Bill | 2. Allergens | 3. Booking summary | 4. Confirm | Passed |
|---|---|---|---|---|---|
| My voice | ✅ | ✅ | ✅ | ✅ | 4/4 |
| My voice, 1.2x faster | ✅ | ✅ | ✅ | ✅ | 4/4 |
| My voice + café noise, SNR 10 dB | ❌ | ✅ | ❌ | ❌ | 1/4 |
| My voice + café noise, SNR 5 dB | ❌ | ❌ | ❌ | ❌ | 0/4 |
| Other wording, synthetic voices | ✅ | ✅ | ✅ | ✅ | 4/4 |
| Other wording, synthetic voices + café noise, SNR 5 dB | ✅ | ✅ | ✅ | ✅ | 4/4 |

**Total: 17/24 turns passed.**

## Speed (seconds per turn)

| Step | Median | Slowest |
|---|---|---|
| Speech recognition (/api/asr) | 0.6 | 0.9 |
| Agent with tools (/api/chat) | 3.5 | 6.0 |
| Text to speech (/api/tts) | 0.6 | 0.9 |

## What the app heard and answered

### My voice

| Turn | Heard (ASR) | Bean's answer | Check |
|---|---|---|---|
| 1 | 我要兩杯大杯拿鐵換O-Milk,還有一個提拉米蘇,我有自備杯,這樣總共要多少? | 兩杯大杯燕麥奶拿鐵和一個提拉米蘇，使用自備杯折扣後總共 NT$400。 | ✅ total 400 |
| 2 | Pesto pasta,裡面有堅果嗎?我對堅果過敏 | Pesto Pasta 含有松子（堅果）和起司，因此含有堅果。（source: Allergens and special diets） | ✅ rules searched, nuts named |
| 3 | I'd like to book a table for 4 this Saturday at 2:00 p.m. My name is Li and my phone is 0912-345-678. | Your booking for Li, phone 0912-345-678, this Saturday 2026-12-26 at 14:00 for 4 people. Is this correct? | ✅ summary 2026-12-26 14:00, 4 people |
| 4 | 對,麻煩把我定 | 您的訂位已完成，訂位編號是 10。我們會保留您的桌位 15 分鐘。 | ✅ saved #10 |

### My voice, 1.2x faster

| Turn | Heard (ASR) | Bean's answer | Check |
|---|---|---|---|
| 1 | 我要兩杯大杯拿鐵換O-Milk,還有一個提拉米蘇,我有自備杯,這樣總共要多少? | 兩杯大杯燕麥奶拿鐵和一個提拉米蘇，使用自備杯折扣後總共 NT$400。 | ✅ total 400 |
| 2 | Pesto pasta 裡面有堅果嗎?我對堅果過敏 | Pesto pasta 含有松子（堅果類過敏原）。(source: Allergens and special diets) | ✅ rules searched, nuts named |
| 3 | I'd like to book a table for 4 this Saturday at 2:00 p.m. My name is Li and my phone is 0912345678. | Your booking is for Saturday, December 26 at 2:00 p.m. for 4 people under the name Li, phone 0912345678. Is this correct? | ✅ summary 2026-12-26 14:00, 4 people |
| 4 | 對麻煩把我定 | 您的訂位已完成，訂位編號 11，週六 14:00 四人，姓名 Li，電話 0912345678。我們會保留 15 分鐘。 | ✅ saved #11 |

### My voice + café noise, SNR 10 dB

| Turn | Heard (ASR) | Bean's answer | Check |
|---|---|---|---|
| 1 | 我還想被大杯拿鐵換燒米,還有個吉蘭米餈,或是這杯讓小瓜多長 | 抱歉，我不太明白您的意思。您能再說清楚您想點什麼嗎？例如大杯拿鐵、吉蘭米餅或其他飲食？ | ❌ total not calculated |
| 2 | 這裡面有堅果,有堅果過敏 | 抱歉，我沒有這項資訊。您可以直接詢問店員以確認是否含有堅果。如果有其他問題，我很樂意幫忙。 | ✅ rules searched, nuts named |
| 3 | I'd like to pick this table for 4-3-3-8-2-pm. My name is me and my phone is 0912345678. | Could you please confirm the date (YYYY‑MM‑DD), time (HH:MM in 24‑hour format), and how many people will be dining? Once I have those details, I’ll check the availability and show you a summary for your confirmation. | ❌ no correct summary (Bean asked or answered) |
| 4 | 對,麻煩包 | 我已記下您的姓名為 me，電話為 0912345678。請問您想訂哪一天的日期（YYYY-MM-DD），幾點（HH:MM，24小時制），以及幾位？ | ❌ not saved |

### My voice + café noise, SNR 5 dB

| Turn | Heard (ASR) | Bean's answer | Check |
|---|---|---|---|
| 1 | 我還要在沙邊拿去換音 還有其他組 或是這邊的將手拉過 | 抱歉，我只能回答港豆咖啡的相關問題。如果您有關於港豆咖啡的營業時間、菜單、訂位或店內規定的問題，我很樂意協助。 | ❌ total not calculated |
| 2 | Did you see the name of the person? | Sorry, I can only help with questions about Harbor Bean Café. If you have any questions about our hours, menu, bill, table booking, or house rules, I'd be happy to assist. | ❌ no rules search |
| 3 | I'd like to put the table for 4-3-7-8. My name is Lee and my phone is 0912345678. | Could you please let me know the date (YYYY‑MM DD), the time (HH:MM in 24‑hour format), and how many people will be dining? Also, could you clarify what you mean by “4‑3‑7‑8” so I can make the booking correctly? | ❌ no correct summary (Bean asked or answered) |
| 4 | 小飯包 | 抱歉，我找不到「小飯包」這項菜單項目。 | ❌ not saved |

### Other wording, synthetic voices

| Turn | Heard (ASR) | Bean's answer | Check |
|---|---|---|---|
| 1 | 兩杯大杯燕麥奶拿鐵,再加一份提拉米蘇,我自己帶杯子,總共多少錢? | 兩杯大杯燕麥奶拿鐵和一份提拉米蘇，自備杯折扣 NT$10，總計 NT$400。 | ✅ total 400 |
| 2 | 請問青醬意大利麵有沒有堅果?我會過敏。 | 青醬意大利麵含有松子（堅果），因此可能會引發過敏。（source: Allergens and special diets） | ✅ rules searched, nuts named |
| 3 | Can I reserve a table for four on Saturday at two in the afternoon? I'm Lee, and my number is 0912345678. | Your reservation for Lee, phone 0912345678, on Saturday 2026-12-26 at 14:00 for 4 people. Is this correct? | ✅ summary 2026-12-26 14:00, 4 people |
| 4 | 沒錯 幫我訂吧 | 您的訂位已完成，訂位編號為 12，日期為 2026-12-26 星期六 14:00，四人。我們會保留訂位 15 分鐘。 | ✅ saved #12 |

### Other wording, synthetic voices + café noise, SNR 5 dB

| Turn | Heard (ASR) | Bean's answer | Check |
|---|---|---|---|
| 1 | 兩杯大杯燕麥奶拿鐵,再加一份提拉米蘇,我自己帶杯子,總共多少錢? | 兩杯大杯燕麥奶拿鐵和一份提拉米蘇，自備杯折扣 NT$10，總計 NT$400。 | ✅ total 400 |
| 2 | 請問青醬義大利麵有沒有堅果?我會過敏 | 青醬義大利麵含有松子仁，屬於堅果類過敏原。（source: Allergens and special diets） | ✅ rules searched, nuts named |
| 3 | Can I reserve a table for four on Saturday at 2 in the afternoon? I'm Lee, and my number is 0912345678. | Your booking for Lee, phone 0912345678, on Saturday 2026-12-26 at 14:00 for 4 people. Is this correct? | ✅ summary 2026-12-26 14:00, 4 people |
| 4 | 沒錯,幫我定吧 | 已為您完成訂位，訂位編號是 13。我們會保留您的桌位 15 分鐘，請準時到店。祝您用餐愉快！ | ✅ saved #13 |

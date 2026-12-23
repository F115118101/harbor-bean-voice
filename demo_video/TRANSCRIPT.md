# Demo video transcript

Length 2:27. Times are minutes:seconds in the video.

- **Narrator**: synthetic voice (Microsoft Edge TTS, en-US-AndrewNeural)
- **Customer**: my own voice, recorded and played 1.2x faster (same pitch); the audio goes through the real app
- **Bean**: the app's own answer, spoken by Microsoft Edge TTS (zh-TW-HsiaoChenNeural or en-US-AvaMultilingualNeural)
- The customer lines are written as the app's speech recognition heard them (small recognition mistakes kept), because that text is what Bean answered.

**[0:00] Narrator:** This is Bean, a voice helper for Harbor Bean Café near NKUST. Talk to it in Chinese, English, or both.

**[0:07] Narrator:** At night, nobody answers the café's phone. But students still ask about prices, allergens and bookings, often in mixed Chinese and English.

**[0:17] Narrator:** Here is the real app. I hold the button and speak.

### 0:20  1. A Chinese-English mixed order -> the bill is worked out in code

**[0:21] Customer:** 我要兩杯大杯拿鐵換Omuk,還有一個提拉米蘇,我有自備杯,這樣總共要多少?
> English: I'd like two large lattes with oat milk, and one tiramisu. I brought my own cup. How much is that in total?

**[0:29] Bean:** 兩杯大杯燕麥拿鐵和一個提拉米蘇，自備杯折扣後總共 NT$400。
> English: Two large oat lattes and one tiramisu, after the bring-your-own-cup discount, the total is NT$400.

### 0:36  2. Allergens -> house rules search (RAG)

**[0:37] Customer:** Pesto pasta,裡面有堅果嗎?我對堅果過敏
> English: Pesto pasta, does it contain nuts? I'm allergic to nuts.

**[0:45] Bean:** Pesto Pasta 含有松子（堅果），因此不適合堅果過敏的客人。（source: Allergens and special diets）
> English: Pesto Pasta contains pine nuts (nuts), so it is not suitable for guests with nut allergies. (source: Allergens and special diets)

### 0:55  3. Booking in English: Bean reads the details back first...

**[0:56] Customer:** I'd like to book a table for 4 this Saturday at 2:00 p.m. My name is Lee and my phone is 0912345678.

**[1:11] Bean:** Your booking for Saturday, December 26 at 2:00 PM for 4 people under the name Lee (phone 0912345678) is ready. Is this correct?

### 1:23  3. ...and saves the booking only after the customer says yes

**[1:24] Customer:** 對,麻煩把我定
> English: Yeah, please book it for me.

**[1:31] Bean:** 已為您完成訂位，訂位編號為 9，姓名 Lee，電話 0912345678，日期 2026-12-26 星期六 14:00，4 位。我們會保留訂位 15 分鐘。祝您用餐愉快！
> English: Your reservation has been completed, reservation number 9, name Lee, phone 0912345678, date 2026-12-26 Saturday 14:00, for 4 people. We will hold the reservation for 15 minutes. Enjoy your meal!

**[1:51] Narrator:** The browser records the customer, and the NKUST speech model turns it into text. My midterm agent answers with eight tools: a database, bill maths in code, and a house rules search. The answer is rewritten for listening, and Edge TTS speaks it.

**[2:05] Narrator:** Mixed-language speech was the hardest part. A menu hint made the speech model worse, so I send none, and turn Simplified Chinese into Traditional. Spoken answers stay short, with prices and phone numbers rewritten to sound right.

**[2:18] Narrator:** That's Bean. Thanks for watching! Bean and the narrator are synthetic voices; the customer is my real voice, played 1.2 times faster.

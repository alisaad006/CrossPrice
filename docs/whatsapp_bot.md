# WhatsApp bot

Ask CrossPrice on WhatsApp, with the same assistant as the website, and get the answer while the PC is off.

```
you (WhatsApp) -> Meta WhatsApp Cloud API -> https://crossprice-bot.vercel.app/webhook (bot/app.py on Vercel)
                                                   |  understands: api/assistant (same model as /api/ask)
                                                   |  answers from: snapshot.json (today's Gold prices)
               <-  reply: price on Amazon.eg and Noon, the cheaper store, the store links, the prices' day
```

- The bot runs on **Vercel** (free Hobby plan), not on this PC, so it answers 24/7.
- It answers only from **snapshot.json**: offers, store comparison and 30-day history exported from Gold by
  `scripts/bot_snapshot.py`. Every number comes from Gold. If the PC is off for a few days, the bot keeps the last
  prices and says which day they are from.
- `scripts/deploy_bot.ps1` exports the snapshot, builds the bot folder (`debug\crossprice-bot`) and deploys it.
  `scripts/schedule_bot_update.ps1` runs it every 2 hours from 09:00 to 23:00 with `-IfChanged`: it deploys only when phones or laptops have a newer day in Gold, so the bot gets the new prices soon after the pipeline ends.

## One-time setup

1. **Meta** (developers.facebook.com): create an app with the *Connect with customers through WhatsApp* use case.
   Step 1 *Try it out* gives a free test number. Add up to 5 recipient phones and press *Generate token*.
2. **.env** (never committed):
   ```
   WHATSAPP_TOKEN=...            # access token (the test one expires; use a System User token for longer)
   WHATSAPP_PHONE_ID=...         # "Phone Number ID" under the test number
   WHATSAPP_VERIFY_TOKEN=...     # any word; the same word goes in Meta's "Verify token"
   WHATSAPP_APP_SECRET=...       # optional: App settings > Basic > App secret (checks requests come from Meta)
   VERCEL_TOKEN=...              # vercel.com/account/settings/tokens
   ```
3. `npm install -g vercel`, then `.\scripts\deploy_bot.ps1`. Open `https://crossprice-bot.vercel.app/`: it shows the
   prices' day and the number of offers.
4. **Meta > WhatsApp > Configuration**: Callback URL `https://crossprice-bot.vercel.app/webhook`, Verify token = the
   word from `.env`, *Verify and save*, then under *Webhook fields* subscribe to **messages**.
5. `.\scripts\schedule_bot_update.ps1` for the daily update.

## Limits

- With Meta's **test number**, only the (up to 5) phones added in step 1 can talk to the bot. For anyone to use it,
  add a real number in *Step 2. Production setup*: a number that is not on WhatsApp yet (it leaves normal WhatsApp).
  Real numbers are billed by Meta and may need business verification.
- The bot replies only to messages people send (inside WhatsApp's 24-hour window); it never starts a chat.
- Follow-up questions ("and on Amazon?") are not remembered between messages: each message is answered on its own.
- Tests: `tests/test_bot.py` (needs the trained model, `python -m api.assistant.train`).

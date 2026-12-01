---
name: voice-tts
description: Generate spoken audio (voiceover, narration, dialog, spoken UI prompts) with Gemini TTS on Google Cloud Text-to-Speech. Use whenever a task needs speech or a voice track, including video voiceovers for HyperFrames or Remotion. Not for sound effects or music; use earshot for those.
---

# Voice TTS (Gemini)

Use `scripts/tts.py` in this skill folder for every speech job. Call it by its full path (`<skill-dir>/scripts/tts.py`, where `<skill-dir>` is the folder holding this SKILL.md), since you will usually run from the project root. Don't call another TTS service unless the user asks for one.

## Setup (once per machine)

- A Google Cloud project with billing and the Text-to-Speech API enabled. Set `GOOGLE_CLOUD_PROJECT` to its ID.
- Credentials, checked in this order: a short-lived token in `GOOGLE_OAUTH_ACCESS_TOKEN`; `pip install "google-auth[requests]==2.62.2"` plus ADC or a service account in `GOOGLE_APPLICATION_CREDENTIALS`; the gcloud CLI after `gcloud auth application-default login`.
- The Gemini-TTS docs (checked 2026-12-01) say the caller needs `aiplatform.endpoints.predict`, which is in `roles/aiplatform.user`. If a call returns 403, check this first.

Never put keys or tokens in a repo or in the command line of a committed script.

## Run it

```bash
python3 <skill-dir>/scripts/tts.py --text "Selamat datang di Seira." --lang id-ID --voice Kore -o welcome.mp3
python3 <skill-dir>/scripts/tts.py --text-file vo.txt --prompt "Calm, confident product narrator, medium pace" -o vo.wav
python3 <skill-dir>/scripts/tts.py --text-file dialog.txt --speaker Sam=Puck --speaker Ana=Kore -o dialog.mp3
```

Use `--dry-run` to check the request body without calling the API.

| Flag | Default | Notes |
|---|---|---|
| `--model` | `gemini-2.5-flash-tts` | GA. `gemini-2.5-pro-tts` for higher quality, `gemini-3.1-flash-tts-preview` for the newest (preview), `gemini-2.5-flash-lite-preview-tts` for cheap single-speaker drafts |
| `--voice` | `Kore` | Single speaker only; don't combine with `--speaker` |
| `--lang` | `en-US` | BCP-47, e.g. `id-ID` |
| `-o` | required | `.mp3`, `.wav` (LINEAR16), `.ogg` or `.opus` (Opus) |

## Directing the voice

- Put the delivery in `--prompt`, not in the text: who is speaking, mood, pace, accent. One or two sentences beats a long brief.
- Use inline tags in the text for local effects: `[laughs]`, `[sigh]`, `[uhm]`, `[extremely fast]`, and short pauses.
- Multi-speaker: start each line of the text with `Alias: `, and map every alias with `--speaker Alias=Voice`. `gemini-2.5-flash-lite-preview-tts` does not support this.
- Prebuilt voices: Achernar, Achird, Algenib, Algieba, Alnilam, Aoede, Autonoe, Callirrhoe, Charon, Despina, Enceladus, Erinome, Fenrir, Gacrux, Iapetus, Kore, Laomedeia, Leda, Orus, Pulcherrima, Puck, Rasalgethi, Sadachbia, Sadaltager, Schedar, Sulafat, Umbriel, Vindemiatrix, Zephyr, Zubenelgenubi.

When the user hasn't picked a voice, render the same short line (one sentence) in 2 or 3 candidate voices and let them choose before you render a long script.

## Limits

- `--text` and `--prompt` are each capped at 4,000 bytes. Output stops at about 655 seconds.
- For longer scripts, split at paragraph breaks, render each part with the same voice and prompt, and join them: `ffmpeg -f concat -safe 0 -i parts.txt -c copy out.mp3`.
- Billing is per character on the Cloud TTS pricing page. Draft with short samples, then render the full script once.

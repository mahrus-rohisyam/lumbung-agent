#!/usr/bin/env python3
"""Synthesize speech with Gemini TTS through the Google Cloud Text-to-Speech API.

Stdlib only; google-auth is optional. Auth, first one that works:
  1. GOOGLE_OAUTH_ACCESS_TOKEN env var
  2. google-auth (pip install "google-auth[requests]==2.62.2"): ADC or GOOGLE_APPLICATION_CREDENTIALS
  3. gcloud CLI: `gcloud auth application-default print-access-token`

Examples:
  tts.py --text "Halo semua" --voice Kore --lang id-ID -o hello.mp3
  tts.py --text-file script.txt --prompt "Warm, unhurried narrator" -o vo.wav
  tts.py --text-file dialog.txt --speaker Sam=Kore --speaker Bob=Charon -o dialog.mp3
"""
import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

ENDPOINT = "https://texttospeech.googleapis.com/v1/text:synthesize"
FIELD_LIMIT = 4000  # bytes, per field (text and prompt)
ENCODINGS = {".mp3": "MP3", ".wav": "LINEAR16", ".ogg": "OGG_OPUS", ".opus": "OGG_OPUS"}
SCOPE = "https://www.googleapis.com/auth/cloud-platform"


def access_token():
    token = os.environ.get("GOOGLE_OAUTH_ACCESS_TOKEN")
    if token:
        return token
    try:
        import google.auth
        import google.auth.exceptions
        import google.auth.transport.requests
    except ImportError:
        pass
    else:
        try:
            creds, _ = google.auth.default(scopes=[SCOPE])
            creds.refresh(google.auth.transport.requests.Request())
            return creds.token
        except google.auth.exceptions.GoogleAuthError as e:
            sys.stderr.write(f"google-auth: {e}\n")
    gcloud = shutil.which("gcloud")
    if gcloud:
        out = subprocess.run(
            [gcloud, "auth", "application-default", "print-access-token"],
            capture_output=True, text=True,
        )
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
        sys.stderr.write(out.stderr)
    sys.exit("No credentials: set GOOGLE_OAUTH_ACCESS_TOKEN, install google-auth[requests] with ADC, "
             "or run `gcloud auth application-default login`.")


def check_size(name, value):
    size = len(value.encode("utf-8"))
    if size > FIELD_LIMIT:
        sys.exit(f"--{name} is {size} bytes; the API limit is {FIELD_LIMIT}. Split it and join the clips with ffmpeg.")


def build_request(args, text):
    voice = {"languageCode": args.lang, "modelName": args.model}
    if args.speaker:
        configs = []
        for pair in args.speaker:
            alias, sep, voice_name = pair.partition("=")
            if not sep or not alias or not voice_name:
                sys.exit(f"--speaker expects Alias=Voice, got {pair!r}")
            configs.append({"speakerAlias": alias, "speakerId": voice_name})
        voice["multiSpeakerVoiceConfig"] = {"speakerVoiceConfigs": configs}
    else:
        voice["name"] = args.voice or "Kore"
    body = {
        "input": {"text": text},
        "voice": voice,
        "audioConfig": {"audioEncoding": args.encoding},
    }
    if args.prompt:
        body["input"]["prompt"] = args.prompt
    return body


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--text")
    src.add_argument("--text-file")
    p.add_argument("--prompt", help="style direction: tone, pace, accent, emotion")
    p.add_argument("--voice", help="prebuilt voice name, single speaker only (default: Kore)")
    p.add_argument("--speaker", action="append", metavar="ALIAS=VOICE",
                   help="multi-speaker mapping; text lines start with 'Alias: '")
    p.add_argument("--lang", default="en-US")
    p.add_argument("--model", default="gemini-2.5-flash-tts")
    p.add_argument("--project", default=os.environ.get("GOOGLE_CLOUD_PROJECT"),
                   help="billing project (default: $GOOGLE_CLOUD_PROJECT)")
    p.add_argument("-o", "--out", required=True, help=".mp3, .wav, .ogg or .opus")
    p.add_argument("--dry-run", action="store_true", help="print the request body and exit")
    args = p.parse_args()
    if args.voice and args.speaker:
        sys.exit("Use --voice or --speaker, not both.")

    ext = os.path.splitext(args.out)[1].lower()
    if ext not in ENCODINGS:
        sys.exit(f"Unsupported output extension {ext!r}; use one of {', '.join(ENCODINGS)}")
    args.encoding = ENCODINGS[ext]

    if args.text_file:
        with open(args.text_file, encoding="utf-8") as f:
            text = f.read().strip()
    else:
        text = args.text
    if not text:
        sys.exit("No text to synthesize.")
    check_size("text", text)
    if args.prompt:
        check_size("prompt", args.prompt)

    body = build_request(args, text)
    if args.dry_run:
        print(json.dumps(body, indent=2, ensure_ascii=False))
        return
    if not args.project:
        sys.exit("Set --project or GOOGLE_CLOUD_PROJECT (the project billed for TTS).")

    req = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {access_token()}",
            "x-goog-user-project": args.project,
            "Content-Type": "application/json; charset=utf-8",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            payload = json.load(resp)
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')}")

    with open(args.out, "wb") as f:
        f.write(base64.b64decode(payload["audioContent"]))
    print(args.out)


if __name__ == "__main__":
    main()

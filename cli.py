#!/usr/bin/env python3
"""
di-mobile · Cliente CLI para VoicePlace
Permite enviar texto para que suene en el celular o en la laptop,
calculando la duración en minutos y segundos.
"""

import sys
import json
import argparse
import urllib.parse
import urllib.request
import urllib.error

DEFAULT_URL = "http://localhost:8095"


def validate_server_url(url: str) -> str:
    parsed = urllib.parse.urlparse((url or "").strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"URL de servidor no permitida: {url!r}")
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}".rstrip("/")

def main():
    parser = argparse.ArgumentParser(description="di-mobile: TTS Edge para celular y laptop")
    parser.add_argument("text", nargs="*", help="Texto a decir")
    parser.add_argument("-v", "--voice", default="es-CO-SalomeNeural", help="ID de voz (ej: es-CO-SalomeNeural, es-CL-CatalinaNeural)")
    parser.add_argument("-s", "--speed", type=float, default=1.0, help="Velocidad (0.5 a 3.0)")
    parser.add_argument("-t", "--target", choices=["device", "laptop"], default="device", help="Destino: 'device' (celular/local) o 'laptop' (parlantes laptop)")
    parser.add_argument("--server", default=DEFAULT_URL, help="URL del servidor VoicePlace")
    
    args = parser.parse_args()
    
    text = " ".join(args.text).strip()
    if not text:
        if not sys.stdin.isatty():
            text = sys.stdin.read().strip()
        else:
            print("Error: Ingresa el texto a hablar. Ej: di-mobile 'Hola mundo'")
            sys.exit(1)

    payload = json.dumps({
        "text": text,
        "voice": args.voice,
        "speed": args.speed,
        "target": args.target
    }).encode("utf-8")

    try:
        server_url = validate_server_url(args.server)
    except ValueError as err:
        print(f"Error: {err}")
        sys.exit(1)

    req = urllib.request.Request(  # noqa: S310 - esquema validado en validate_server_url
        f"{server_url}/api/speak",
        data=payload,
        headers={"Content-Type": "application/json"},
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:  # nosec B310 - scheme validated
            data = json.loads(resp.read().decode())
            print(f"🎙️ VoicePlace [{data.get('target', 'device')}]:")
            print(f"   ⏱️ Duración: {data.get('formatted_duration')} ({data.get('duration_seconds', data.get('estimated_seconds'))}s)")
            print(f"   🗣️ Voz: {data.get('voice')} | Velocidad: {data.get('speed')}x")
            if data.get("audio_url"):
                print(f"   🔊 URL Audio: {server_url}{data.get('audio_url')}")
    except urllib.error.URLError as e:
        print(f"Error conectando a VoicePlace ({server_url}): {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()


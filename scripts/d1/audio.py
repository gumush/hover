"""Local d1 Omni speech test, using macOS voices instead of a microphone."""

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModel

pairs = [
    ("Downloads", "İndirilenler klasörünü aç", "Open the Downloads folder"),
    ("Desktop", "Masaüstüne git", "Go to the desktop"),
    ("Applications", "Uygulamalar klasörünü aç", "Open the Applications folder"),
    ("Documents", "Belgeler klasörüne git", "Go to the Documents folder"),
    ("Network", "Ağ konumlarını göster", "Show network locations"),
    ("AirDrop", "AirDrop'u aç", "Open AirDrop"),
]
question = {
    "target": {
        "type": "choice",
        "instructions": "Select the Finder destination requested by the speaker.",
        "criteria": {k: k for k, *_ in pairs},
    }
}
model = (
    AutoModel.from_pretrained(
        sys.argv[1], local_files_only=True, trust_remote_code=True, dtype=torch.bfloat16
    )
    .to("mps")
    .eval()
)
out = []
for voice, i in [("Yelda", 1), ("Samantha", 2)]:
    for item in pairs:
        with tempfile.TemporaryDirectory() as tmp:
            aiff = Path(tmp) / "speech.aiff"
            subprocess.run(["say", "-v", voice, "-o", str(aiff), item[i]], check=True)
            audio = aiff.read_bytes()
        pcm = subprocess.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                "pipe:0",
                "-ar",
                "16000",
                "-ac",
                "1",
                "-f",
                "f32le",
                "pipe:1",
            ],
            input=audio,
        )
        wave = np.frombuffer(pcm, dtype="<f4").copy()
        t = time.perf_counter()
        with torch.inference_mode():
            answer = model.system_one(
                None,
                question,
                media=[dict(type="audio", audio=wave, sampling_rate=16000)],
            )["answers"]["target"]
        row = dict(
            voice=voice,
            command=item[i],
            gold=item[0],
            choice=answer["choice"],
            ms=round(1000 * (time.perf_counter() - t), 1),
        )
        with torch.inference_mode():
            row["text_choice"] = model.system_one(item[i], question)["answers"][
                "target"
            ]["choice"]
        print(row, flush=True)
        out.append(row)
Path("evidence/audio.json").write_text(json.dumps(out, ensure_ascii=False, indent=2))

"""Local ASR evidence for manually selected paragraph transitions."""
import json
from pathlib import Path
import subprocess
import wave
import zipfile

from vosk import Model, KaldiRecognizer, SetLogLevel

root = Path(__file__).resolve().parent
model_root = Path('/tmp/swarmrescue-vosk')
model_root.mkdir(exist_ok=True)
with zipfile.ZipFile('/tmp/swarmrescue-vosk-model.zip') as archive:
    archive.extractall(model_root)
wav = root / 'narration_alignment.wav'
subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(root.parent/'video_assets/narration.mp3'),
                '-ar', '16000', '-ac', '1', '-c:a', 'pcm_s16le', str(wav)], check=True)
SetLogLevel(-1)
model = Model(str(model_root/'vosk-model-small-en-us-0.15'))
words, chunks = [], []
with wave.open(str(wav)) as stream:
    recognizer = KaldiRecognizer(model, stream.getframerate())
    recognizer.SetWords(True)
    while data := stream.readframes(4000):
        if recognizer.AcceptWaveform(data):
            result = json.loads(recognizer.Result())
            words.extend(result.get('result', []))
            chunks.append(result.get('text', ''))
    result = json.loads(recognizer.FinalResult())
    words.extend(result.get('result', []))
    chunks.append(result.get('text', ''))
(root/'NARRATION_ASR.json').write_text(json.dumps(dict(words=words, chunks=chunks),indent=2))
with (root/'NARRATION_ASR.txt').open('w') as output:
    for start in range(0, len(words), 15):
        row=words[start:start+15]
        output.write(f"{row[0]['start']:7.2f}–{row[-1]['end']:7.2f}  {' '.join(w['word'] for w in row)}\n")
print(f'Local alignment produced {len(words)} word timestamps')

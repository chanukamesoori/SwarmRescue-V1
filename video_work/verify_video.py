"""Probe, fully decode and extract review frames from the rendered presentation."""
import argparse
from array import array
import math
import hashlib
import json
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parent
repo = root.parent
parser = argparse.ArgumentParser()
parser.add_argument('--narrated', action='store_true')
args = parser.parse_args()
video = repo / 'deliverables' / ('SwarmRescue_Presentation_Final.mp4' if args.narrated else 'SwarmRescue_Presentation_Preview.mp4')
info = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams',
                                         '-show_format', '-of', 'json', str(video)]))
stream = next(s for s in info['streams'] if s['codec_type'] == 'video')
assert stream['codec_name'] == 'h264'
assert (stream['width'], stream['height']) == (1920, 1080)
assert stream['r_frame_rate'] == '30/1' and stream['pix_fmt'] == 'yuv420p'
assert 180 <= float(info['format']['duration']) <= 300
assert any(s['codec_type'] == 'audio' for s in info['streams']) == args.narrated
if args.narrated:
    assert next(s for s in info['streams'] if s['codec_type'] == 'audio')['codec_name'] == 'aac'
decode_log = root / ('DECODE_QA_NARRATED.log' if args.narrated else 'DECODE_QA.log')
with decode_log.open('w') as log:
    subprocess.run(['ffmpeg', '-hide_banner', '-v', 'warning', '-threads', '2', '-i', str(video),
                    '-vf', 'blackdetect=d=0.15:pix_th=0.02:pic_th=0.995',
                    '-f', 'null', '-'], stdout=log, stderr=log, check=True)
frames = [5, 25, 50, 80, 110, 140, 153, 170, 188, 207, 235, 247, 265]
if args.narrated:
    scenes = json.loads((root/'scene_timing_narrated.json').read_text())
    frames, cursor = [], 0
    for scene in scenes:
        frames.append(round(cursor + scene['duration']/2, 3))
        if scene['name'] in ('communication', 'failure', 'metrics'):
            frames.append(round(cursor + scene['duration']*.85, 3))
        cursor += scene['duration']
    frames.append(round(float(info['format']['duration'])-.5, 3))
frames = [time for time in frames if time < float(info['format']['duration'])]
prefix = 'NARRATED' if args.narrated else 'FINAL'
for time in frames:
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-ss', str(time),
                    '-i', str(video), '-frames:v', '1', str(root / 'screenshots' / f'{prefix}_{time:07.3f}.png')], check=True)
# Original production source fingerprints must still match.
before = json.loads((root / 'source_hashes_before.json').read_text())
changed = [name for name, digest in before.items()
           if hashlib.sha256((repo/name).read_bytes()).hexdigest() != digest]
assert not changed, changed
manifest = json.loads((root / 'CAPTURE_MANIFEST.json').read_text())
assert len(manifest) == 6 and all(not scene['browser_errors'] for scene in manifest)
failure = next(scene for scene in manifest if scene['name'] == 'failure')['evidence']
assert failure['recovery']['replacement'] != failure['failed_drone']
assert failure['released_owner'] is None
metrics = next(scene for scene in manifest if scene['name'] == 'metrics')['evidence']['metrics']
assert metrics['coverage'] == 100 and metrics['survivors_found'] == 8 and metrics['sectors_complete'] == 9
report = dict(output=str(video.relative_to(repo)), duration=info['format']['duration'],
              codec=stream['codec_name'], dimensions=[stream['width'],stream['height']],
              fps=stream['r_frame_rate'], frames=stream.get('nb_frames'), audio=args.narrated,
              full_decode='passed', source_files_unchanged=len(before),
              failure_evidence=failure, metrics=metrics, review_frames=frames)
if args.narrated:
    audio = next(s for s in info['streams'] if s['codec_type'] == 'audio')
    original = repo/'video_assets/narration.mp3'
    def pcm(file):
        return array('h', subprocess.check_output(['ffmpeg', '-hide_banner', '-loglevel', 'error',
                        '-i', str(file), '-vn', '-ac', '1', '-ar', '8000', '-f', 's16le', '-']))
    source_pcm, rendered_pcm = pcm(original), pcm(video)
    assert abs(len(source_pcm) - len(rendered_pcm))/8000 < .15
    count = min(len(source_pcm), len(rendered_pcm))
    cross = sum(a*b for a,b in zip(source_pcm[:count], rendered_pcm[:count]))
    norm = math.sqrt(sum(a*a for a in source_pcm[:count]) * sum(b*b for b in rendered_pcm[:count]))
    correlation = cross/norm
    assert correlation > .95, f'Narration timing/content correlation too low: {correlation}'
    report.update(audio_codec=audio['codec_name'], audio_duration=audio.get('duration'),
                  narration_sha256=hashlib.sha256(original.read_bytes()).hexdigest(),
                  narration_zero_offset_waveform_correlation=correlation)
    with (root/'AUDIO_LOUDNESS_QA.log').open('w') as log:
        subprocess.run(['ffmpeg','-hide_banner','-i',str(video),'-vn','-af','ebur128=peak=true:framelog=verbose',
                        '-f','null','-'],stdout=log,stderr=log,check=True)
    (root/'FINAL_FFPROBE_NARRATED.json').write_text(json.dumps(info,indent=2))
(root/('QA_REPORT_NARRATED.json' if args.narrated else 'QA_REPORT.json')).write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))

#!/usr/bin/env python3
"""Reproducible local edit. Scene timings are editable JSON; audio is optional."""
import argparse
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
BOLD = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'


def run(args):
    subprocess.run(args, check=True)


def probe(file):
    return json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams',
                                              '-show_format', '-of', 'json', str(file)]))


def render(timings, audio=None, resume=False):
    scenes = json.loads(timings.read_text())
    duration = sum(scene['duration'] for scene in scenes)
    if not 180 <= duration <= 300:
        raise ValueError('Scene timings must total 180–300 seconds')
    if audio:
        actual = float(probe(audio)['format']['duration'])
        if not any(stream['codec_type'] == 'audio' for stream in probe(audio)['streams']):
            raise ValueError('No audio stream found in supplied narration')
        if not 180 <= actual <= 300:
            raise ValueError('Narration must be between 180 and 300 seconds')
        if abs(actual-duration) > 1:
            raise ValueError('Use narration-aligned scene timings matching the audio duration within one second')
        scenes[-1]['duration'] += actual - duration
        duration = actual
    segment_root = ROOT / ('segments_narrated' if audio else 'segments')
    segment_root.mkdir(exist_ok=True)
    segments = []
    for index, scene in enumerate(scenes):
        target = segment_root / f'{index:02}_{scene["name"]}.mp4'
        source = ROOT / scene['source']
        seconds = scene['duration'] + (0.5 if index < len(scenes)-1 else 0)
        if resume and target.exists():
            try:
                if abs(float(probe(target)['format']['duration']) - seconds) < .1:
                    print(f'Reusing verified scene {index+1}: {scene["name"]}', flush=True)
                    segments.append(target)
                    continue
            except (subprocess.CalledProcessError, KeyError):
                pass
        heading, callout = ROOT / f'{scene["name"]}_heading.txt', ROOT / f'{scene["name"]}_callout.txt'
        heading.write_text(scene['heading'])
        callout.write_text(scene['callout'])
        command = ['ffmpeg', '-hide_banner', '-loglevel', 'warning', '-y', '-threads', '2']
        if scene['type'] == 'card':
            command += ['-loop', '1', '-framerate', '30', '-i', str(source)]
            frames = round(seconds*30)
            filters = (f"scale=1920:1080,zoompan=z='1+0.014*on/{frames}':"
                       "x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=1:s=1920x1080:fps=30")
        else:
            # Trim camera/context startup, preserving every recorded interaction.
            command += ['-ss', '2', '-i', str(source)]
            source_seconds = scene.get('source_duration', seconds)
            retime = f'trim=duration={source_seconds},setpts=PTS*{seconds/source_seconds},'
            filters = (retime + "fps=30,scale=1760:990:flags=lanczos,"
                       "pad=1920:1080:80:90:color=0x0a121c,"
                       f"drawtext=fontfile='{BOLD}':textfile='{heading}':fontsize=30:fontcolor=0xe0edf3:x=80:y=10,"
                       f"drawtext=fontfile='{FONT}':textfile='{callout}':fontsize=20:fontcolor=0x8ed7c4:x=80:y=53,"
                       "drawtext=fontfile='" + FONT + "':text='LIVE APPLICATION':fontsize=14:fontcolor=0x7996a6:x=1644:y=22,"
                       f"tpad=stop_mode=clone:stop_duration={seconds}")
        command += ['-vf', filters + ',setsar=1,format=yuv420p', '-t', str(seconds),
                    '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20',
                    '-threads', '2', '-filter_threads', '1', '-r', '30', '-video_track_timescale', '15360', str(target)]
        print(f'Rendering scene {index+1}/{len(scenes)}: {scene["name"]}', flush=True)
        run(command)
        segments.append(target)
    inputs = []
    for segment in segments:
        inputs.extend(['-threads', '2', '-i', str(segment)])
    links = []
    for index in range(len(segments)):
        links.append(f'[{index}:v]settb=AVTB,setpts=PTS-STARTPTS[v{index}]')
    elapsed = 0
    previous = 'v0'
    for index in range(1, len(segments)):
        elapsed += scenes[index-1]['duration']
        current = f'fade{index}'
        links.append(f'[{previous}][v{index}]xfade=transition=fade:duration=0.5:offset={elapsed}[{current}]')
        previous = current
    final = REPO / 'deliverables' / ('SwarmRescue_Presentation_Final.mp4' if audio else 'SwarmRescue_Presentation_Preview.mp4')
    command = ['ffmpeg', '-hide_banner', '-loglevel', 'warning', '-y', '-threads', '2', *inputs]
    if audio:
        command += ['-i', str(audio)]
    command += ['-filter_complex_threads', '1', '-filter_complex', ';'.join(links), '-map', f'[{previous}]']
    if audio:
        command += ['-map', f'{len(segments)}:a:0', '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11', '-c:a', 'aac', '-ar', '48000', '-b:a', '192k']
    else:
        command += ['-an']
    command += ['-t', str(duration), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20',
                '-threads', '2', '-pix_fmt', 'yuv420p', '-r', '30', '-movflags', '+faststart', str(final)]
    print('Assembling cross-dissolves and final delivery', flush=True)
    run(command)
    info = probe(final)
    (ROOT / 'FINAL_FFPROBE.json').write_text(json.dumps(info, indent=2))
    video = next(s for s in info['streams'] if s['codec_type'] == 'video')
    assert (video['width'], video['height'], video['r_frame_rate'], video['pix_fmt']) == (1920, 1080, '30/1', 'yuv420p')
    assert 180 <= float(info['format']['duration']) <= 300
    assert any(s['codec_type'] == 'audio' for s in info['streams']) == bool(audio)
    print(f'Validated {final}: {info["format"]["duration"]} seconds', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--timings', type=Path, default=ROOT / 'scene_timing.json')
    parser.add_argument('--audio', type=Path)
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    render(args.timings, args.audio, args.resume)

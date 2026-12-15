#!/usr/bin/env python3
"""Create an unreviewed Markdown draft and raw JSON using local MLX Whisper."""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def executable(name):
    found = shutil.which(name)
    if found:
        return found
    for candidate in (Path.home() / '.local/bin' / name, Path('/opt/homebrew/bin') / name):
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    raise RuntimeError(f'Missing executable: {name}')


def cached_model():
    hub = Path(os.environ.get('HF_HUB_CACHE', str(Path(os.environ.get('HF_HOME', str(Path.home() / '.cache/huggingface')))) + '/hub'))
    snapshots = hub / 'models--mlx-community--whisper-large-v3-turbo/snapshots'
    for directory in sorted(snapshots.glob('*'), reverse=True):
        if (directory / 'config.json').is_file() and (directory / 'weights.safetensors').is_file():
            return str(directory)
    return 'mlx-community/whisper-large-v3-turbo'


def timestamp(seconds):
    seconds = int(seconds)
    return f'{seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02}'


def render(result, source, title, duration):
    segments = result.get('segments')
    if not isinstance(segments, list):
        raise ValueError('Recognition output has no segment list.')
    blocks = []
    previous_start = -1.0
    for segment in segments:
        start, end = float(segment['start']), float(segment['end'])
        if not all(math.isfinite(t) for t in (start, end)) or start < previous_start or start < 0 or end < start or end > duration + 1:
            raise ValueError(f'Invalid or out-of-order segment timestamps: {start}, {end}')
        previous_start = start
        text = str(segment.get('text', '')).strip()
        if not text:
            continue
        if blocks and start - blocks[-1]['end'] < 3 and end - blocks[-1]['start'] <= 40:
            blocks[-1]['text'] += ' ' + text
            blocks[-1]['end'] = end
        else:
            blocks.append({'start': start, 'end': end, 'text': text})
    if not blocks:
        raise ValueError('No speech segments returned; inspect the audio before producing a transcript.')
    heading = ' '.join(title.splitlines())
    filename = source.name.replace('\n', ' ').replace('\r', ' ')
    header = (f'# {heading}\n\nSource: {filename}\n\nDuration: {timestamp(duration)}\n\n'
              'Machine-generated draft; not yet reviewed. Speaker identities have not been assigned. '
              'Timestamps are relative to the recording.\n\n')
    return header + '\n\n'.join(f"**[{timestamp(b['start'])}]:** {b['text']}" for b in blocks) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('recording', type=Path)
    parser.add_argument('output', type=Path, help='New Markdown file; existing outputs are never overwritten.')
    parser.add_argument('--model', help='Local model directory or compatible MLX Hugging Face repository.')
    parser.add_argument('--language', help='Spoken language code; omit for detection.')
    parser.add_argument('--audio-track', type=int, default=0, help='Zero-based audio stream index.')
    parser.add_argument('--title', help='Transcript title, defaulting to the source stem.')
    parser.add_argument('--prompt', help='Optional short vocabulary hints.')
    args = parser.parse_args()
    source, output = args.recording.expanduser().resolve(), args.output.expanduser().resolve()
    raw_output = output.with_suffix('.raw.json')
    if not source.is_file():
        parser.error(f'Recording does not exist: {source}')
    if output.suffix.lower() != '.md':
        parser.error('Output must have a .md extension.')
    if args.audio_track < 0:
        parser.error('--audio-track must be nonnegative.')
    if output.exists() or raw_output.exists():
        parser.error('Output Markdown or raw JSON already exists; choose another filename.')
    ffmpeg, ffprobe, whisper = (executable(n) for n in ('ffmpeg', 'ffprobe', 'mlx_whisper'))
    metadata = json.loads(subprocess.check_output([ffprobe, '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(source)], text=True))
    tracks = [s for s in metadata['streams'] if s.get('codec_type') == 'audio']
    if args.audio_track >= len(tracks):
        parser.error(f'Audio track {args.audio_track} is unavailable; found {len(tracks)} audio tracks.')
    duration = float(metadata['format']['duration'])
    if not math.isfinite(duration) or duration <= 0:
        parser.error('Recording duration must be finite and positive.')
    print(f'Duration: {timestamp(duration)}; audio tracks: {len(tracks)}; selected track: {args.audio_track}', flush=True)
    model = args.model or cached_model()
    print(f'Model: {model}', flush=True)
    with tempfile.TemporaryDirectory(prefix='transcribe-recording-') as directory:
        work = Path(directory)
        wav = work / 'audio.wav'
        subprocess.run([ffmpeg, '-nostdin', '-v', 'error', '-i', str(source), '-map', f'0:a:{args.audio_track}', '-vn', '-ac', '1', '-ar', '16000', '-c:a', 'pcm_s16le', str(wav)], check=True)
        command = [whisper, str(wav), '--model', model, '--task', 'transcribe', '--output-dir', str(work), '--output-name', 'recognition', '--output-format', 'json', '--word-timestamps', 'True', '--verbose', 'False']
        if args.language:
            command += ['--language', args.language]
        if args.prompt:
            command += ['--initial-prompt', args.prompt]
        subprocess.run(command, check=True)
        result = json.loads((work / 'recognition.json').read_text(encoding='utf-8'))
        markdown = render(result, source, args.title or source.stem, duration)
        output.parent.mkdir(parents=True, exist_ok=True)
        with raw_output.open('x', encoding='utf-8') as handle:
            json.dump(result, handle, indent=2, ensure_ascii=False)
        with output.open('x', encoding='utf-8') as handle:
            handle.write(markdown)
    print(f'Markdown draft: {output}\nRaw recognition: {raw_output}\nReview the draft before delivery.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        raise SystemExit(f'Transcription failed: {error}')

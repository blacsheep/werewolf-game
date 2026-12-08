#!/usr/bin/env python3
"""Cut a highlight from a voiced game: the audio as one track, and the data Remotion draws.

usage: python3 tools/highlight/pick.py tools/highlight/clips/g003.json

Each clip names a line of the game's timeline. `keep` keeps only the start of a long
line; the cut lands in the pause nearest the end of that text, so no word is clipped.
`note` is a short caption shown under the speaker, to tell the viewer what the moment means.
Writes tools/highlight/public/highlight.mp3 and highlight.json.
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'tools/replay'))
from build import load_game  # noqa: E402

RATE = 24000
INTRO, GAP, OUTRO = 3.0, 0.35, 3.5
FADE = 0.12
PAUSE = re.compile(r'silence_start: ([\d.]+)')


def run(*args):
    subprocess.run(args, check=True, capture_output=True)


def duration(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(path)],
                         check=True, capture_output=True, text=True).stdout
    return float(out)


def pauses(path):
    """Where the speaker pauses in a line, from the edge-tts gaps between clauses."""
    err = subprocess.run(['ffmpeg', '-hide_banner', '-nostdin', '-i', str(path), '-af',
                          'silencedetect=noise=-35dB:d=0.12', '-f', 'null', '-'],
                         capture_output=True, text=True).stderr
    return [float(m) for m in PAUSE.findall(err)]


def cut_at(path, text, keep, spoken):
    """Seconds into the line where `keep` ends: the pause nearest its share of the line."""
    if not keep:
        return spoken
    if not text.startswith(keep):
        raise SystemExit(f'keep 不是这句的开头：{keep}')
    estimate = spoken * len(keep) / len(text)
    near = [p for p in pauses(path) if abs(p - estimate) <= 1.5]
    if not near:
        raise SystemExit(f'在 {estimate:.1f} 秒附近找不到停顿：{keep}')
    return min(near, key=lambda p: abs(p - estimate)) + 0.05


def main(spec_path):
    spec = json.loads(Path(spec_path).read_text())
    game = ROOT / spec['game']
    data = load_game(game)
    entries = {e['id']: e for e in data['entries']}
    audio = {p.name.split('-')[0]: p for p in (game / 'audio').glob('L*.mp3')}
    public = HERE / 'public'
    public.mkdir(exist_ok=True)
    clips, at = [], INTRO
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        pieces = [tmp / 'intro.wav']
        run('ffmpeg', '-y', '-f', 'lavfi', '-i', f'anullsrc=r={RATE}:cl=mono', '-t', str(INTRO), str(pieces[0]))
        gap = tmp / 'gap.wav'
        run('ffmpeg', '-y', '-f', 'lavfi', '-i', f'anullsrc=r={RATE}:cl=mono', '-t', str(GAP), str(gap))
        for i, clip in enumerate(spec['clips']):
            e = entries[clip['id']]
            source = audio[clip['id']]
            spoken = min(e.get('voice_end', e['end']) - e['start'], duration(source))
            keep = clip.get('keep')
            length = cut_at(source, e['text'], keep, spoken)
            piece = tmp / f'{i:02}.wav'
            fade = f'afade=t=out:st={max(0, length - FADE):.3f}:d={FADE}' if keep else 'anull'
            run('ffmpeg', '-y', '-i', str(source), '-t', f'{length:.3f}', '-af', fade, '-ar', str(RATE), '-ac', '1', str(piece))
            length = duration(piece)
            clips.append({'id': e['id'], 'start': round(at, 3), 'end': round(at + length, 3),
                          'speaker': e['speaker'], 'speaker_name': e['speaker_name'], 'channel': e['channel'],
                          'phase_label': e['phase_label'], 'day': e['day'], 'text': keep or e['text'],
                          'cut': bool(keep), 'note': clip.get('note', ''), 'state': e['state']})
            pieces += [piece, gap]
            at += length + GAP
        outro = tmp / 'outro.wav'
        run('ffmpeg', '-y', '-f', 'lavfi', '-i', f'anullsrc=r={RATE}:cl=mono', '-t', str(OUTRO - GAP), str(outro))
        pieces.append(outro)
        listing = tmp / 'list.txt'
        listing.write_text(''.join(f"file '{p}'\n" for p in pieces))
        run('ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', str(listing), '-c:a', 'libmp3lame', '-b:a', '96k',
            str(public / 'highlight.mp3'))
    total = duration(public / 'highlight.mp3')
    out = {'game_id': data['game_id'], 'title': spec.get('title', ''), 'duration': round(total, 3),
           'intro': INTRO, 'outro_start': round(at, 3), 'players': data['players'],
           'winner': data['entries'][-1]['state']['winner'], 'clips': clips}
    (public / 'highlight.json').write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f'{len(clips)} 段，共 {total:.1f} 秒 → {public}')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else HERE / 'clips/g003.json')

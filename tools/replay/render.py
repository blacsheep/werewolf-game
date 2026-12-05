"""Render one 1280×720 god-view subtitle page at a time, without a browser, in the web replay's layout."""
import math
import os
import random
import re
import subprocess
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

# Noto Sans CJK in the usual Linux and macOS locations, then whatever fontconfig finds;
# WW_FONT and WW_FONT_BOLD name the files directly.
FONT_DIRS = ['/usr/share/fonts/opentype/noto', '/usr/share/fonts/noto-cjk', '/usr/share/fonts/google-noto-cjk',
             '/usr/share/fonts/OTF', '/opt/homebrew/share/fonts', '/Library/Fonts', str(Path.home() / 'Library/Fonts')]
W, H = 1280, 720
INK, MUTED, FAINT = '#f3efe6', '#a9adbb', '#6c7184'
WOLF, GOD_ROLE, VILLAGER, GOLD, PRIVATE = '#e5484d', '#f5b84a', '#5b9cf5', '#f5c451', '#a78bfa'
CAMPS = {'狼人': WOLF, '村民': VILLAGER, '预言家': GOD_ROLE, '女巫': GOD_ROLE, '猎人': GOD_ROLE, '守卫': GOD_ROLE}
# Layout shared with the web replay: two columns of six seats, a day track, a speech card between.
COLUMNS, COLUMN_W, SEAT_TOP, SEAT_H, SEAT_GAP = (28, 952), 300, 102, 90, 10
DAY_TRACK = (28, 64, 1252, 88)
CAPTION_BOX = (346, 292, 934, 692)
SUBTITLE_SIZE, SUBTITLE_WIDTH, SUBTITLE_LINES, SUBTITLE_LEADING = 28, 528, 7, 44
CARD_NIGHT, CARD_DAY, DEAD_CARD, DEAD_INK = (10, 13, 28, 200), (20, 24, 34, 184), (92, 97, 112, 235), '#b4b8c4'
SPEECH, SPEECH_INK = '#fbf8f1', '#1d2030'
PALETTE = ['#5b6ee1', '#e0663d', '#2f9e78', '#c2489a', '#d9a21b', '#3a8fd0', '#8a5cd6', '#c94c4c']
CAUSE = {'knife': '刀杀', 'poison': '毒杀', 'exile': '放逐', 'shot': '枪杀'}
BREAKS = re.compile(r'(?<=[。！？；…，、：])')
NO_LINE_START = set('，。；：、！？…）》」』”')


@lru_cache(maxsize=2)
def font_file(bold):
    weight = 'Bold' if bold else 'Regular'
    if os.environ.get('WW_FONT_BOLD' if bold else 'WW_FONT'):
        return os.environ['WW_FONT_BOLD' if bold else 'WW_FONT']
    for name in (f'NotoSansCJK-{weight}.ttc', 'NotoSansCJK.ttc'):
        for folder in FONT_DIRS:
            if (path := Path(folder) / name).exists():
                return str(path)
    try:
        found = subprocess.run(['fc-match', '-f', '%{file}', f'Noto Sans CJK SC:style={weight}'],
                               capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        found = ''
    if 'CJK' not in found:
        raise RuntimeError('找不到中文字体 Noto Sans CJK：请安装（Debian/Ubuntu：apt install fonts-noto-cjk；macOS：brew install --cask font-noto-sans-cjk），'
                           '或用 WW_FONT、WW_FONT_BOLD 指定字体文件')
    return found


@lru_cache(maxsize=2)
def font_index(bold):
    """Face of a collection holding every weight (Homebrew's NotoSansCJK.ttc); 0 otherwise."""
    path = font_file(bold)
    if Path(path).name != 'NotoSansCJK.ttc':
        return 0
    wanted, index = ('Noto Sans CJK SC', 'Bold' if bold else 'Regular'), 0
    while True:
        try:
            face = ImageFont.truetype(path, 10, index=index)
        except OSError:
            return 0
        if face.getname() == wanted:
            return index
        index += 1


@lru_cache(maxsize=32)
def font(size, bold=False):
    return ImageFont.truetype(font_file(bold), size, index=font_index(bold))


def wrap(text, size, width, bold=False):
    lines, line = [], ''
    face = font(size, bold)
    for char in text:
        if char == '\n':
            lines.append(line)
            line = ''
        elif line and face.getlength(line + char) > width and char not in NO_LINE_START:
            # Punctuation never starts a line; it may hang past the width instead.
            lines.append(line)
            line = char
        else:
            line += char
    lines.append(line)
    return lines


def fits(text):
    return len(wrap(text, SUBTITLE_SIZE, SUBTITLE_WIDTH)) <= SUBTITLE_LINES


def pages(text):
    """Split a line into subtitle pages of at most two lines, breaking after punctuation."""
    result, page = [], ''
    for clause in (c for c in BREAKS.split(text.replace('\n', '')) if c):
        if fits(page + clause):
            page += clause
            continue
        if page:
            result.append(page)
            page = ''
        while not fits(clause):
            # A clause longer than a page is cut at the last character that still fits.
            cut = max(i for i in range(1, len(clause) + 1) if fits(clause[:i]))
            result.append(clause[:cut])
            clause = clause[cut:]
        page = clause
    if page or not result:
        result.append(page)
    return result


def cues(entry):
    """Subtitle pages of an entry with times, spread over the spoken part by length."""
    texts = pages(entry['text'])
    spoken = entry.get('voice_end', entry['end']) - entry['start']
    total = sum(len(t) for t in texts) or 1
    result, at = [], entry['start']
    for i, text in enumerate(texts):
        end = entry['end'] if i == len(texts) - 1 else round(at + spoken * len(text) / total, 3)
        result.append({'start': at, 'end': end, 'text': text, 'index': i, 'count': len(texts)})
        at = end
    return result


def channel_label(channel):
    if channel == 'public':
        return '公开', '#8b93a8'
    if channel == 'wolves':
        return '狼队夜聊', WOLF
    return f"{int(channel.split(':p')[1])}号私聊", PRIVATE




def seat_box(i):
    """Seats 1-6 down the left column, 7-12 down the right one, like the web replay."""
    column, row = divmod(i, 6)
    x = COLUMNS[column]
    y = SEAT_TOP + row * (SEAT_H + SEAT_GAP)
    return x, y, x + COLUMN_W, y + SEAT_H


def rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def provider_color(player):
    """The web replay's hash, so a provider has the same avatar colour in both."""
    key = player['provider'] if player.get('provider', '未知') != '未知' else player.get('model') or '?'
    h = 0
    for char in key:
        h = (h * 31 + ord(char)) & 0xFFFFFFFF
    return PALETTE[h % len(PALETTE)]


def gradient(draw, stops, top, bottom):
    for y in range(top, bottom):
        k = (y - top) / max(1, bottom - top - 1) * (len(stops) - 1)
        a, b = stops[min(int(k), len(stops) - 2)], stops[min(int(k), len(stops) - 2) + 1]
        t = k - min(int(k), len(stops) - 2)
        draw.line((0, y, W, y), fill=tuple(round(a[j] + (b[j] - a[j]) * t) for j in range(3)))


@lru_cache(maxsize=2)
def backdrop(night):
    """Sky, stars at night, and a village on a hill along the bottom."""
    image = Image.new('RGB', (W, H))
    draw = ImageDraw.Draw(image, 'RGBA')
    sky = ('#070b1d', '#141a3d', '#2a2456') if night else ('#6aa6d8', '#a9cbe6', '#f1d9b0')
    gradient(draw, [rgb(c) for c in sky], 0, H)
    if night:
        stars = random.Random(7)
        for _ in range(110):
            x, y, r = stars.randrange(W), stars.randrange(0, 430), stars.choice((1, 1, 1, 2))
            draw.ellipse((x - r / 2, y - r / 2, x + r / 2, y + r / 2), fill=stars.choice(('#3b4270', '#545c94', '#8a93d2')))
    ridge, house, window = ('#0b0f24', '#10152e', (247, 201, 72, 110)) if night else ('#5b7a4a', '#4a5d3c', (255, 255, 255, 60))
    def hill(x):
        return 600 - 30 * math.sin(x / W * math.pi * 1.6 + .4)

    draw.polygon([(x, hill(x)) for x in range(0, W + 1, 16)] + [(W, H), (0, H)], fill=ridge)
    for x, w, h in ((40, 56, 34), (120, 38, 26), (560, 60, 40), (1000, 64, 38), (1180, 44, 30)):
        base = hill(x + w / 2) + 10
        draw.rectangle((x, base - h, x + w, H), fill=house)
        draw.polygon([(x - 8, base - h), (x + w / 2, base - h - w * .45), (x + w + 8, base - h)], fill=house)
        draw.rectangle((x + w / 2 - 5, base - h + 10, x + w / 2 + 5, base - h + 20), fill=window)
    return image


def glow(image, box, color):
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(layer).rounded_rectangle(box, radius=16, fill=rgb(color) + (170,))
    layer = layer.filter(ImageFilter.GaussianBlur(12))
    image.paste(layer, (0, 0), layer)


def moon(draw, x, y, r, sky):
    draw.ellipse((x - r, y - r, x + r, y + r), fill='#e6e9ff')
    draw.ellipse((x - r * .45, y - r * 1.25, x + r * 1.55, y + r * .75), fill=sky)


def sun(draw, x, y, r):
    draw.ellipse((x - r, y - r, x + r, y + r), fill='#ffcf6b')


def speaker_style(data, entry):
    """Name, tag and colour for the speaker of an entry."""
    player = next((p for p in data['players'] if p['id'] == entry['speaker']), None)
    if player:
        return entry['speaker_name'], player['role'], CAMPS[player['role']]
    if entry['speaker'] == 'god':
        return '主持人', '上帝', GOLD
    return '旁白', '上帝视角', MUTED


def days(data):
    """The game day by day, then the end, each with its span on the timeline."""
    result = []
    for e in data['entries']:
        key = 'end' if e['state']['winner'] else e.get('day')
        if not result or result[-1]['key'] != key:
            label = '终局' if key == 'end' else f'第{key}天'
            result.append({'key': key, 'start': e['start'], 'label': label})
    for before, after in zip(result, result[1:]):
        before['end'] = after['start']
    if result:
        result[-1]['end'] = data['duration']
    return result


def clip(value, size, width, bold=False):
    """A label shortened with an ellipsis to fit the width."""
    face = font(size, bold)
    if face.getlength(value) <= width:
        return value
    while value and face.getlength(value + '…') > width:
        value = value[:-1]
    return value + '…'


def render_frame(data, entry, path, cue=None):
    cue = cue or {'text': entry['text'].replace('\n', ''), 'index': 0, 'count': 1}
    state = entry['state']
    night = '夜' in entry['phase_label'] and not state['winner']
    panel, line = (CARD_NIGHT if night else CARD_DAY), (255, 255, 255, 26)
    image = backdrop(night).copy()
    draw = ImageDraw.Draw(image, 'RGBA')

    def text(x, y, value, size=16, fill=INK, anchor='lt', bold=False):
        draw.text((x, y), value, font=font(size, bold), fill=fill, anchor=anchor)

    def pill(x, y, label, color, size=13, anchor='l', filled=False, height=None):
        height = height or size + 12
        width = font(size, True).getlength(label) + 20
        left = x if anchor == 'l' else x - width
        box = (left, y, left + width, y + height)
        draw.rounded_rectangle(box, radius=height / 2, fill=color if filled else (10, 13, 28, 150),
                               outline=color, width=2)
        text(left + width / 2, y + height / 2, label, size, '#141414' if filled else color, 'mm', True)
        return box

    # Header: title, the phase in the middle, and how many of each camp are still alive.
    for x, y, value, size, bold in ((28, 14, 'AI 狼人杀', 26, True),
                                    (42 + font(26, True).getlength('AI 狼人杀'), 26, f"{data['game_id'].upper()} · 12人预女猎守", 13, False)):
        # A soft shadow keeps the title legible on the pale day sky.
        draw.text((x + 1, y + 2), value, font=font(size, bold), fill=(0, 0, 0, 110), anchor='lt')
        text(x, y, value, size, INK, bold=bold)
    label_width = font(20, True).getlength(entry['phase_label'])
    box = (640 - label_width / 2 - 34, 10, 640 + label_width / 2 + 22, 52)
    draw.rounded_rectangle(box, radius=21, fill=panel, outline=line)
    if night:
        moon(draw, box[0] + 22, 31, 9, '#0f1430')
    else:
        sun(draw, box[0] + 22, 31, 9)
    text(box[0] + 40, 31, entry['phase_label'], 20, INK, 'lm', True)
    alive = set(state['alive'])
    living = [p for p in data['players'] if p['id'] in alive]
    counts = [('狼', WOLF, sum(p['role'] == '狼人' for p in living)),
              ('神', GOD_ROLE, sum(p['role'] not in ('狼人', '村民') for p in living)),
              ('民', VILLAGER, sum(p['role'] == '村民' for p in living))]
    x = 1252
    for label, color, count in reversed(counts):
        x = pill(x, 18, f'{label} {count}', color, 14, 'r')[0] - 8

    # Day track: each segment as long as that day; the marker shows where this line falls.
    track = DAY_TRACK
    draw.rounded_rectangle(track, radius=12, fill=panel, outline=line)
    span = track[2] - track[0]
    total = max(.001, data['duration'])
    segments = days(data)
    for d in segments:
        left, right = track[0] + span * d['start'] / total, track[0] + span * d['end'] / total
        current = d['start'] <= entry['start'] < d['end'] or (d is segments[-1] and entry['start'] >= d['start'])
        if current:
            draw.rectangle((left, track[1] + 1, right, track[3] - 1), fill=(255, 255, 255, 22))
        if right < track[2] - 2:
            draw.line((right, track[1], right, track[3]), fill=line)
        if right - left > font(12, True).getlength(d['label']) + 6:
            text((left + right) / 2, (track[1] + track[3]) / 2, d['label'], 12, INK if current else MUTED, 'mm', current)
    marker = track[0] + span * entry['start'] / total
    draw.rectangle((marker - 1.5, track[1], marker + 1.5, track[3]), fill=GOLD)

    # Seats: a card per player with number, model avatar, model, role and status marks.
    seats, speaking = [], next((i for i, p in enumerate(data['players']) if p['id'] == entry['speaker']), None)
    if speaking is not None:
        glow(image, seat_box(speaking), CAMPS[data['players'][speaking]['role']])
        draw = ImageDraw.Draw(image, 'RGBA')
    for i, player in enumerate(data['players']):
        left, top, right, bottom = seat_box(i)
        mirror, middle = i >= 6, (top + bottom) / 2
        dead, active = player['id'] not in alive, i == speaking
        sheriff, candidate = state['sheriff'] == player['id'], player['id'] in state.get('candidates', [])
        cause = CAUSE.get(state.get('deaths', {}).get(player['id']), '出局') if dead else ''
        camp = CAMPS[player['role']]
        draw.rounded_rectangle((left, top, right, bottom), radius=14,
                               fill=DEAD_CARD if dead else panel,
                               outline=INK if active else line, width=3 if active else 1)
        number_x = right - 32 if mirror else left + 32
        text(number_x, middle, str(player['number']), 30, DEAD_INK if dead else camp, 'mm', True)
        avatar = (right - 108, middle - 22, right - 64, middle + 22) if mirror else (left + 64, middle - 22, left + 108, middle + 22)
        draw.rounded_rectangle(avatar, radius=10, fill='#8a8f9c' if dead else provider_color(player))
        text((avatar[0] + avatar[2]) / 2, middle, (player.get('model') or '?')[0].upper(), 22, '#ffffff', 'mm', True)
        if dead:
            draw.line((avatar[0] + 6, avatar[3] - 6, avatar[2] - 6, avatar[1] + 6), fill='#5b5f6b', width=3)
        marks = [label for label, on in (('警徽', sheriff), ('警上', candidate), (cause, dead)) if on]
        room = 96 if marks else 156
        anchor, tx = ('r', right - 122) if mirror else ('l', left + 122)
        model = player['model_label']
        text(tx, top + 22, f"{player['number']} 号", 16, DEAD_INK if dead else INK, anchor + 'm', True)
        text(tx, top + 45, clip(model, 13, room), 13, DEAD_INK if dead else MUTED, anchor + 'm')
        text(tx, top + 67, player['role'], 14, DEAD_INK if dead else camp, anchor + 'm', True)
        y = middle - (len(marks) * 24 + (len(marks) - 1) * 6) / 2
        for label in marks:
            color = GOLD if label in ('警徽', '警上') else '#c9ccd6'
            mx, side = (left + 14, 'l') if mirror else (right - 14, 'r')
            pill(mx, y, label, color, 12, side, filled=label == '警徽', height=24)
            y += 30
        seats.append({'id': player['id'], 'dead': dead, 'active': active, 'sheriff': sheriff,
                      'candidate': candidate, 'role': player['role'], 'model': model, 'cause': cause})

    # Centre stage: the speaker, or the result once the game is over.
    cx = (CAPTION_BOX[0] + CAPTION_BOX[2]) / 2
    channel, channel_color = channel_label(entry['channel'])
    name, tag, color = speaker_style(data, entry)
    text(cx, 112, '上帝视角 · 完整记录', 12, INK if night else '#1d2030', 'mt')
    if state['winner']:
        good = state['winner'] == 'good'
        text(cx, 170, '游戏结束', 18, INK if night else '#1d2030', 'mm')
        text(cx, 228, '好人阵营获胜' if good else '狼人阵营获胜', 48, VILLAGER if good else WOLF, 'mm', True)
    else:
        player = next((p for p in data['players'] if p['id'] == entry['speaker']), None)
        tags = [(tag, color, False)] + ([(clip(player['model_label'], 13, 160), '#c9ccd6', False)] if player else [])
        tags.append((channel, channel_color, entry['channel'] != 'public'))
        name_width = font(44, True).getlength(name)
        widths = [font(13, True).getlength(t) + 20 for t, _, _ in tags]
        x = cx - (name_width + 16 + sum(widths) + 8 * (len(tags) - 1)) / 2
        draw.text((x + 2, 192), name, font=font(44, True), fill=(0, 0, 0, 120), anchor='lm')
        text(x, 190, name, 44, INK, 'lm', True)
        x += name_width + 16
        for (label, c, filled), width in zip(tags, widths):
            pill(x, 177, label, c, 13, filled=filled)
            x += width + 8

    # Speech card: one page of the line at a time, growing up from the bottom with its text.
    lines = wrap(cue['text'], SUBTITLE_SIZE, SUBTITLE_WIDTH)
    if len(lines) > SUBTITLE_LINES:
        raise ValueError('字幕无法完整放入视频画面')
    card = (CAPTION_BOX[0], CAPTION_BOX[3] - 86 - len(lines) * SUBTITLE_LEADING, CAPTION_BOX[2], CAPTION_BOX[3])
    draw.rounded_rectangle(card, radius=18, fill=SPEECH)
    accent = channel_color if entry['channel'] != 'public' else color
    draw.rounded_rectangle((card[0], card[1] + 18, card[0] + 5, card[3] - 18), radius=2, fill=accent)
    tx = card[0] + 28
    text(tx, card[1] + 22, name, 16, SPEECH_INK, bold=True)
    text(tx + font(16, True).getlength(name) + 10, card[1] + 24, channel, 13, '#767a88')
    if cue['count'] > 1:
        text(card[2] - 26, card[1] + 24, f"{cue['index'] + 1} / {cue['count']}", 13, '#9a9eab', 'rt')
    for i, value in enumerate(lines):
        text(tx, card[1] + 62 + i * SUBTITLE_LEADING, value, SUBTITLE_SIZE,
             '#4a4e5c' if entry['speaker'] == 'narrator' else SPEECH_INK)
    try:
        image.save(path, compress_level=1)
    finally:
        image.close()
    return {'renderer': 'Pillow', 'size': [W, H], 'subtitle_font_size': SUBTITLE_SIZE,
            'subtitle_lines': lines, 'seats': seats}

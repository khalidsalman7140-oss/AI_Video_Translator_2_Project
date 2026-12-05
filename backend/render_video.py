
import array
import math
import os
import pathlib
import re
import subprocess
import wave

from PIL import Image, ImageDraw, ImageFont

import ai_provider as ai
import audio_engines as ae


WATERMARK = 'المهندس خالد سلمان'
VOICE = {
    'zh': 'cmn',
    'fr': 'fr-fr',
    'pt': 'pt-br',
    'en': 'en-us',
    'no': 'nb'
}


def run(args, timeout=180, input=None):
    p = subprocess.run(
        args,
        input=input,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout
    )

    if p.returncode:
        raise RuntimeError(
            p.stderr[-1600:].decode(errors='replace')
        )

    return p.stdout


def srt_stamp(ms):
    return (
        f'{ms//3600000:02}:'
        f'{ms//60000%60:02}:'
        f'{ms//1000%60:02},'
        f'{ms%1000:03}'
    )


def srt(rows):
    return '\n'.join(
        f"{i+1}\n"
        f"{srt_stamp(r['start_ms'])} --> "
        f"{srt_stamp(r['end_ms'])}\n"
        f"{r['translation']}\n"
        for i, r in enumerate(rows)
    )


def ass_stamp(ms):
    return (
        f'{ms//3600000}:'
        f'{ms//60000%60:02}:'
        f'{ms//1000%60:02}.'
        f'{ms%1000//10:02}'
    )


def ass(rows):
    head = '''[Script Info]
ScriptType: v4.00+
PlayResX: 640
PlayResY: 360
WrapStyle: 0
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Noto Sans Arabic,22,&H00FFFFFF,&H00FFFFFF,&H00141A24,&H80202020,0,0,0,0,100,100,0,0,1,2,1,2,34,34,20,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''

    return head + ''.join(
        f"Dialogue: 0,"
        f"{ass_stamp(r['start_ms'])},"
        f"{ass_stamp(r['end_ms'])},"
        f"Default,,0,0,0,,"
        + re.sub(
            r'[{}\\\r\n]',
            ' ',
            r['translation']
        )
        + '\n'
        for r in rows
    )


def badge(path, style):
    font = ImageFont.truetype(
        '/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf',
        27,
        layout_engine=ImageFont.Layout.RAQM
    )

    im = Image.new('RGBA', (330, 66))
    d = ImageDraw.Draw(im)

    d.rounded_rectangle(
        (0, 1, 328, 64),
        radius=16,
        fill=(
            8, 22, 37,
            160 if style == 'minimal' else 220
        ),
        outline=(
            115, 240, 215,
            145 if style == 'minimal' else 230
        ),
        width=2
    )

    d.text(
        (270, 32),
        WATERMARK,
        font=font,
        fill=(255, 255, 255),
        anchor='rm',
        direction='rtl'
    )

    d.ellipse(
        (14, 26, 27, 39),
        fill=(115, 240, 215, 245)
    )

    im.save(path)


def dubbing(folder, rows, lang, duration, progress, voice):
    pcm = folder / 'dub.wav'
    tmp = folder / 'utterance.wav'

    rate = 22050
    cursor = 0

    with wave.open(str(pcm), 'wb') as out:
        out.setparams(
            (1, 2, rate, 0, 'NONE', 'not compressed')
        )

        def silence(n):
            while n > 0:
                k = min(n, rate * 10)
                out.writeframesraw(bytes(2 * k))
                n -= k

        for i, r in enumerate(rows):
            at = max(
                cursor,
                round(r['start_ms'] * rate / 1000)
            )

            limit = (
                rows[i + 1]['start_ms']
                if i + 1 < len(rows)
                else round(duration * 1000)
            )

            end = round(
                min(limit, r['end_ms'] + 400)
                * rate / 1000
            )

            size = end - at

            if size < rate * .07:
                continue

            tmp.unlink(missing_ok=True)

            if ai.switches()['natural_voice']:
                ai.synthesize(
                    r['translation'],
                    tmp,
                    lang,
                    voice
                )
            else:
                run(
                    [
                        'espeak-ng',
                        '-b', '1',
                        '-v', VOICE.get(lang, lang),
                        '-s', '155',
                        '-p', {
                            'higher': '65',
                            'lower': '35'
                        }.get(voice, '50'),
                        '-w', str(tmp),
                        '--stdin'
                    ],
                    20,
                    r['translation'].encode()
                )

            with wave.open(str(tmp), 'rb') as a:
                ratio = max(
                    1.0,
                    (
                        a.getnframes() / a.getframerate()
                    ) / (size / rate)
                )

            ratio *= 1.06
            factors = []

            while ratio > 2:
                factors.append(2.0)
                ratio /= 2

            factors.append(ratio)

            raw = run(
                [
                    'ffmpeg',
                    '-nostdin',
                    '-v', 'error',
                    '-i', str(tmp),
                    '-af', ','.join(
                        f'atempo={x:.5f}'
                        for x in factors
                    ),
                    '-ac', '1',
                    '-ar', str(rate),
                    '-f', 's16le',
                    'pipe:1'
                ],
                30
            )

            if len(raw) > 2 * size:
                raw = run(
                    [
                        'ffmpeg',
                        '-nostdin',
                        '-v', 'error',
                        '-f', 's16le',
                        '-ar', str(rate),
                        '-ac', '1',
                        '-i', 'pipe:0',
                        '-af',
                        (
                            f'atempo='
                            f'{min(2.0, 1.04 * len(raw) / (2 * size)):.5f}'
                        ),
                        '-f', 's16le',
                        'pipe:1'
                    ],
                    30,
                    raw
                )

                if len(raw) > 2 * size:
                    raise ValueError(
                        'dub_timing_overflow'
                    )

            silence(at - cursor)
            out.writeframesraw(raw)

            cursor = at + len(raw) // 2

            progress(
                'dubbing',
                84 + int(4 * (i + 1) / len(rows))
            )

        silence(
            max(
                0,
                round(duration * rate) - cursor
            )
        )

    return pcm


def finish(
    folder,
    rows,
    lang,
    duration,
    mode,
    progress,
    style="mint",
    voice="default"
):
    folder = folder.resolve()

    caption = folder / 'captions.ass'

    caption.write_text(
        ass(rows),
        encoding='utf-8'
    )

    (folder / 'translation.srt').write_text(
        srt(rows),
        encoding='utf-8'
    )

    badge(folder / 'badge.png', style)

    audio = (
        dubbing(
            folder,
            rows,
            lang,
            duration,
            progress,
            voice
        )
        if mode == 'dub'
        else None
    )

    flags = [
        'ffmpeg',
        '-nostdin',
        '-y',
        '-v', 'error',
        '-filter_complex_threads', '1',
        '-threads', '1',
        '-protocol_whitelist', 'file',
        '-i', str(folder / 'upload'),
        '-loop', '1',
        '-framerate', '25',
        '-i', str(folder / 'badge.png')
    ]

    if audio:
        flags += ['-i', str(audio)]

    bg = ae.background(folder) if audio else None

    if bg:
        flags += ['-i', str(bg)]

    # Normalize input color metadata before scaling.
    # This avoids relying on missing or invalid source
    # color metadata during filter initialization.
    filters = (
        f"[0:v]"
        f"setparams="
        f"range=tv:"
        f"color_primaries=bt709:"
        f"color_trc=bt709:"
        f"colorspace=bt709,"
        f"scale="
        f"w='min(960,iw)':"
        f"h='min(960,ih)':"
        f"force_original_aspect_ratio=decrease:"
        f"force_divisible_by=2,"
        f"fps=25,"
        f"setsar=1,"
        f"ass='{caption}':shaping=complex[sub];"
        f"[1:v]scale=110:-1[mark];"
        f"[sub][mark]overlay="
        f"x='8+max(0,W-w-16)*clip(0.5+0.55*cos(t*1.1),0,1)':"
        f"y='8+max(0,H-h-max(44,H*0.23)-8)*"
        f"clip(0.46+0.56*sin(t*0.95),0,1)':"
        f"eval=frame[v]"
    )

    if style == 'large':
        filters = filters.replace(
            'scale=110',
            'scale=155'
        )

    if style == 'none':
        filters = (
            filters
            .split(';[1:v]')[0]
            .replace('[sub]', '[v]')
        )

    if style == 'fixed':
        filters = (
            filters.split(';[sub][mark]')[0]
            + ';[sub][mark]overlay=W-w-8:8[v]'
        )

    if bg:
        filters += (
            ';[3:a]volume=0.30[bg];'
            '[2:a][bg]amix=inputs=2:duration=first:normalize=0,'
            'alimiter=limit=0.93:latency=1[a]'
        )

    audio_map = (
        '[a]' if bg
        else '2:a:0' if audio
        else '0:a:0'
    )

    flags += [
        '-filter_complex', filters,
        '-map', '[v]',
        '-map', audio_map,
        '-c:v', 'libx264',
        '-threads', '1',
        '-preset', 'ultrafast',
        '-crf', '27',
        '-pix_fmt', 'yuv420p',
        '-c:a', 'aac',
        '-b:a', '96k',
        '-map_metadata', '-1',
        '-t', str(duration),
        '-movflags', '+faststart',
        '-fs', str(260 * 1024 * 1024),
        str(folder / 'result.mp4')
    ]

    progress('rendering', 89)

    run(flags, 1800)

    out = folder / 'result.mp4'

    measured = float(
        run(
            [
                'ffprobe',
                '-v', 'error',
                '-show_entries', 'format=duration',
                '-of', 'csv=p=0',
                str(out)
            ],
            25
        )
    )

    if abs(measured - duration) > max(
        .45,
        duration * .005
    ):
        raise ValueError('incomplete_render')

    return out

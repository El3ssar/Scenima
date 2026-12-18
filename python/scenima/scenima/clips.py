"""Stream one H.264 file per step, sampling the same scene as render_frame."""
from pathlib import Path

import av
from PIL import Image

from .render import Stage, deck

FPS = 30


def frames(scene, click, previous):
    moments = iter(click.moments)
    # Instant edits at a boundary define the incoming picture for a dissolve.
    for moment in moments:
        if not callable(moment):
            break
        moment(scene)
    else:
        moment = None
    if click.transition == "dissolve":
        target = scene.picture()
        count = max(2, round(FPS * click.duration))
        for i in range(count):
            yield Image.blend(previous, target, i / (count - 1))
    if moment is None:
        if not click.transition:
            yield scene.picture()
        return

    first = None if click.transition else previous
    elapsed = 0
    index = 0
    for action in (moment, *moments):
        if callable(action):
            action(scene)
            continue
        duration = max(t + a + w for _, t, a, w in action) if isinstance(action, list) else action
        end = elapsed + duration
        samples = []
        while index / FPS < end - 1e-9:
            samples.append(index / FPS - elapsed)
            index += 1
        for picture in scene.advance(action, samples):
            yield first if first is not None else picture
            first = None
        elapsed = end
    last = scene.picture()
    for _ in range(max(1, round((elapsed + click.settle) * FPS) + 1 - index)):
        yield last


def encode(path, pictures, size, opening=None):
    with av.open(str(path), "w", options={"movflags": "+faststart"}) as container:
        stream = container.add_stream("libx264", rate=FPS)
        stream.width, stream.height = size
        stream.pix_fmt = "yuv420p"
        stream.options = {"crf": "15", "preset": "veryfast"}
        for count, picture in enumerate(pictures, 1):
            if count == 1 and opening is not None:
                picture.save(opening)
            container.mux(stream.encode(av.VideoFrame.from_image(picture)))
        container.mux(stream.encode())
    return count, picture


def render_clips(dir, slide, quality, out_dir):
    output = Path(out_dir)
    output.mkdir(parents=True, exist_ok=True)
    clips = []
    opening = output / "opening.png"
    if quality not in ("draft", "final"):
        raise ValueError(f"Unknown quality {quality!r}")
    # Keep the source at render_frame resolution. PyAV scales draft video
    # to the stream dimensions after we capture the lossless opening.
    size = (960, 540) if quality == "draft" else (1920, 1080)
    with deck(dir) as entries:
        scene = Stage(entries, slide)
        previous = None
        for i, click in enumerate(scene.clicks):
            if i == 0 and click.transition:
                previous = scene.picture()
            path = output / f"{i}.mp4"
            count, previous = encode(path, frames(scene, click, previous), size,
                                     opening if i == 0 else None)
            clips.append(dict(step=click.name, file=str(path), frames=count, seconds=count / FPS))
    return {"clips": clips, "opening": str(opening)}

"""Optional full video decode QA: uv pip install av==16.0.1 pillow."""

import json
import sys
from pathlib import Path
import av

path = (
    Path(sys.argv[1])
    if len(sys.argv) > 1
    else Path("artifacts/model-trial/gameplay.webm")
)
out = path.parent
with av.open(str(path)) as video:
    duration = float(video.duration / av.time_base)
    count = 0
    middle = False
    last = None
    for frame in video.decode(video=0):
        count += 1
        last = frame
        if not middle and frame.time >= duration / 2:
            frame.to_image().save(out / "video-midpoint.png")
            middle = True
    assert last is not None and count > 0
    last.to_image().save(out / "video-end.png")
    info = {
        "duration": duration,
        "width": last.width,
        "height": last.height,
        "decoded_frames": count,
        "last_frame_time": last.time,
        "decoder": f"PyAV {av.__version__}, full sequential decode",
    }
(out / "video-qa.json").write_text(json.dumps(info, indent=2) + "\n")
print(json.dumps(info))

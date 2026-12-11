# Claude-made video pipeline

Each Short is built entirely in a Claude Code session:

| Part | How |
|------|-----|
| Realistic object shots (e.g. sugar cube) | `cube_scene.py`: Blender (Python `bpy` module, Cycles renderer) |
| Space footage | Real NASA animations downloaded from svs.gsfc.nasa.gov / images.nasa.gov (public domain, credit NASA) |
| Music and sound effects | `sound.py`: original score synthesised in Python (no licensing issues) |
| Edit, captions, grade, mix | `build2.py`: ffmpeg + Python (Pillow) camera moves on real photos; (vertical 1080×1920, word-chunk captions, film grain, vignette, voice ducking) |
| Voice | Recorded by the creator on a phone, then cleaned and levelled automatically |

`timing.json` holds the start and end time of each spoken line. With a real voice recording, the times are measured from the audio and every cut follows the voice.

Media files (renders, NASA clips, final MP4s) are not committed. Download them again or re-render them.

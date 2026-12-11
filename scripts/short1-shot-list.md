# Short 1: "If Earth Were a Marble" · Nolan-style shot sheet

**Format:** 9:16, 1080×1920, 24 fps · **Length:** 21.0 s · **Voice:** ElevenLabs "Grandpa" (20.4 s, received)
**Production:** built entirely in code with the `nolan-scenes-in-code` skill: three.js 3D scenes, a virtual camera, a film grade and a synthesised score. NASA imagery is used as textures for the Sun and Earth.

## Logline and core tension
A marble on a football field turns out to be the whole Earth, and the nearest star is almost a planet's width away.
**The stake:** we think space is "full" of stars. **The clock:** each cut pushes the next object further away, until a silence drop before the 31,000 km reveal.

## Shot list
| # | Time (s) | Shot type and angle | Subject and action | Camera move | Lighting and grade | Sound | VO / on-screen text |
|---|---|---|---|---|---|---|---|
| 1 | 0.00–1.92 | **ECU**, low, grass level | A 1 cm glass marble with Earth inside (continents, clouds) resting on dew-wet stadium grass; blades of grass tower over it | Slow push-in (about 15%) | One hard, low dawn sun from the left; dew glints; cool steel-blue grass, warm rim on the marble | Wind bed; first soft **tick** | "If Earth were this marble…" |
| 2 | 1.92–3.90 | **EWS**, low angle, centred | An empty stadium at dawn. On the centre spot, a glowing 1.09 m Sun ball; a lone groundskeeper silhouette (1.8 m) stands beside it, tiny in the frame. The scoreboard clock ticks. | Locked-off (tripod) | Overcast haze, fog layers between the stands; the Sun ball is the only warm practical light and casts long shadows | **Boom** on the cut; ticks continue | "…the Sun would be a ball over a metre wide…" · **1.09 M** |
| 3 | 3.90–5.73 | **MCU → low-angle hero** | The Sun ball's surface boils (real NASA SDO footage as its texture); the figure's silhouette is cut out against it | Low-angle tilt-up | Warm amber glow on one side, deep shadow on the other | Low hum from the ball; ticks speed up | (VO continues) |
| 4 | 5.73–7.60 | **High overhead (top-down), aerial** | The whole pitch from above: the marble on one goal line (a speck), the Sun ball on the other; a thin white line draws between them | Slow aerial glide forward | Grey dawn, long shadows across the pitch lines, cool desaturated grade | **Boom** on the cut; rising tone begins | "…sitting more than a football field away." · **117 M** |
| 5 | 8.16–9.94 | **Pull-back reveal**, deep space | Start tight on the Sun as a real star (NASA SDO texture), then widen to a black star field; the Sun shrinks to a point | Slow pull-back (FOV 30° → 70°) | Pure black; the Sun is the only warm source; faint twinkling stars | Rising tone climbs; ticks faster | "And the nearest star after the Sun?" |
| 6 | 10.52–12.78 | **ECU**, long lens | Proxima Centauri: a small, dim red dwarf with slow surface flares, alone in the dark | Very slow push-in | Deep red on black, halation on the rim | Ticks at their fastest; rising tone at its peak | "A ball smaller than a football…" |
| 7 | 12.78–13.30 | **Smash cut to black** | Nothing | — | Black | **Total silence** (0.5 s) | — |
| 8 | 13.30–15.78 | **EWS**, orbit | Earth from space (NASA Blue Marble texture), small in a tall frame; a thin glowing line begins tracing around the planet from a single point | Locked-off, then a barely noticeable push-in | Cool blue Earth, hard sunlight from the right, night side in deep shadow | **Boom + score slams back in** | "…thirty-one thousand kilometres away." · **31,000 KM** |
| 9 | 16.32–18.15 | **Wide**, slightly high | The line completes 79% of the way around the globe and stops, leaving a short gap | Slow pull-back | Same grade as shot 8 | Sustained low chord, no ticks | "That's most of the way around the real Earth." · **79% AROUND EARTH** |
| 10 | 18.69–21.00 | **ECU** (matches shot 1) | Back to the marble in the grass, held, the clouds inside slowly drifting | Very slow push-in, then held | Same dawn key as shot 1 | One last tick, then wind only | "That's how empty space is. And we all live on…" *(loops to shot 1)* |

Shot 1 and shot 10 have **at least one tiny human in a vast world (shot 2) and an extreme close-up**, as the checklist asks. All cuts are **hard cuts on the voice pauses**, with no zooms or transitions.

## Build notes (per shot, in code)
- **Marble (1, 10):** a sphere with an Earth texture inside a clear glass shell (transmission material), on a grass field built from about 15k instanced blades with seeded sway; dew points with tiny glints; a shallow-focus bokeh pass.
- **Stadium (2, 4):** a kilometre-scale environment: bowl stands as stepped rings with seat rows, floodlight towers (off), a scoreboard with a running clock (time motif), exponential fog, drifting dust particles, and a groundskeeper made of capsules (dark coat, no face).
- **Sun ball (2, 3, 5):** a sphere textured with frames from the real NASA SDO footage, animated over time, plus emissive bloom; it lights the pitch as the only warm source.
- **Space (5, 6):** a seeded point star field (under 20k points) with gentle twinkle; Proxima as a small red emissive sphere with noise flares.
- **Earth (8, 9):** a sphere with a NASA Blue Marble texture, a night side, a thin atmosphere rim, and an arc line drawn along a great circle up to 79% of the circumference.
- **Film look:** bloom (halation), cool shadows, warm highlights, 0.72 saturation, lifted blacks, vignette, per-frame grain. **No letterbox** (9:16).

## Sound plan
- **Bed:** low wind and room tone throughout.
- **Tick:** starts at 0.0 s once per second, halves to every 0.5 s at shot 4, and every 0.25 s by shot 6.
- **Rising tone (Shepard):** from 5.7 s to 12.78 s, climbing under shots 4–6.
- **Booms:** at 1.92 s (shot 2), 5.73 s (shot 4) and 13.30 s (shot 8, the release).
- **Silence drop:** 12.78–13.30 s, with everything muted, including the bed.
- **Voice:** cleaned, levelled to about -16 LUFS, and the score ducked about 6 dB under it.
- **All music and effects synthesised and original:** no licensed tracks.

## Edit notes
- Cut on the natural pauses in the voice (1.92, 5.73, 8.16, 12.78, 13.30, 16.32 and 18.69 s).
- Rhythm: about 2 s shots, then shorter as the tension builds (shot 6), the 0.5 s black, then a longer held release (shots 8–10).
- **Match cut:** shot 10 repeats shot 1's framing, so the Short loops seamlessly.
- **Title card:** the skill ends on black with a title card, but a card breaks the Shorts loop. **Recommendation: no card**, and the loop is the "lingering image". (A 0.5 s "IF EARTH WERE A MARBLE" card can be added if you prefer.)
- Captions: the same bold word-by-word style as Short 5, kept out of the top third.

## Checklist
- [x] Opens on a hook within 1.5 s (a mystery ECU plus the VO line)
- [x] Tiny human in a vast world (shot 2) and extreme close-ups (shots 1, 6, 10)
- [x] Every move motivated; hard cuts only; no crash zooms
- [x] One motivated key per scene (dawn sun, Sun ball, the star itself)
- [x] Cool restrained grade, warmth only on the Sun ball and its glow
- [x] Time motif (scoreboard clock, ticks), rising build, silence drop
- [x] Original score only

**Estimated render time:** about 500 frames at 24 fps in headless Chromium, roughly 20–40 minutes, after the still-frame approval pass.

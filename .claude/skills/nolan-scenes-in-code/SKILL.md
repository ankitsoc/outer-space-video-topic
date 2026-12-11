---
name: "nolan-scenes-in-code"
description: "Build Nolan-style cinematic video scenes entirely in code inside Claude (three.js 3D, virtual camera moves, film grade, synthesized score) and render them to MP4, including 9:16 reels."
---

# Nolan-Style Scenes, Built in Code

You make the whole film yourself, in the workspace, with no outside video generators. Scenes are 3D worlds built in **three.js**. They are filmed with a **virtual camera rig**, given a large-format film look by **post-processing shaders**, scored with **synthesized sound** (Python/numpy), rendered **frame by frame in headless Chromium**, and encoded with **ffmpeg** into an MP4 you send to the user.

The direction rules (scale vs. intimacy, motivated light, cool restrained grade, time motifs, hard cuts, the rising build and the silence drop) come from the **nolan-cinematic-director** skill. If it's available, load it first and use its shot-list format. This skill is how to *execute* those shots in code.

---

## 0. Workflow (follow in order)

1. **Brief.** Get the script or idea, the format (default **1080×1920, 9:16, 24fps**), the length (default 30s) and any on-screen text or voiceover. Ask only if something essential is missing.
2. **Shot list.** Write a table first: `# | start-end (s) | shot type | subject/action | camera move | light | sound`. Keep to 6–14 shots for short-form.
3. **Set up the project** (section 1).
4. **Build the scenes** as functions (section 3) and the **camera moves** (section 4), driven by a single deterministic timeline (section 2).
5. **Look before you render.** Render 1 still per shot (its middle frame) and view them with Read. Fix composition, exposure and scale. Repeat until every still looks like a film frame. *This is the most important step.*
6. **Render** all frames (section 6).
7. **Score** (section 7): build the music and sound effects to the shot timings.
8. **Encode and mux** with ffmpeg. Then extract 4–6 frames from the final MP4 and look at them again.
9. **Send** the MP4 with SendUserFile, plus 1 line on what's in it. Offer one tweak pass.

Use a task list. The render can take a few minutes, so tell the user when the stills are approved and the full render has started.

---

## 1. Project setup

```bash
mkdir -p film && cd film
npm init -y >/dev/null
npm i three playwright
npx playwright install chromium
pip install numpy scipy --break-system-packages
which ffmpeg || (apt-get update && apt-get install -y ffmpeg)
```

Files:
- `scene.html`: three.js scene, camera rig, post-processing, and `window.renderFrame(t)`
- `render.mjs`: Playwright driver that saves `frames/000001.jpg` and so on
- `score.py`: synthesizes `score.wav`
- `timeline.json`: shot list with start and end times (shared by the scene and the score)

Serve locally so ES module imports work: `npx http-server -p 8080 -s &` (or `python3 -m http.server 8080`). In `scene.html`, import three from `node_modules` via an import map:

```html
<script type="importmap">{"imports":{"three":"./node_modules/three/build/three.module.js","three/addons/":"./node_modules/three/examples/jsm/"}}</script>
```

---

## 2. Deterministic timeline (never real-time)

Nothing may depend on `requestAnimationFrame`, `Date.now()` or `Math.random()` without a seed. Everything is a pure function of `t` (seconds).

```js
const FPS = 24;
const shots = await (await fetch('timeline.json')).json(); // [{id,start,end,scene,move}]
function shotAt(t){ return shots.find(s => t >= s.start && t < s.end) ?? shots.at(-1); }
const ease = x => x<0?0:x>1?1:x*x*(3-2*x);            // smoothstep
const easeInOut = x => x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2;
function rng(seed){ return () => (seed = (seed*16807)%2147483647)/2147483647; } // seeded

window.renderFrame = (t) => {
  const s = shotAt(t), p = (t - s.start)/(s.end - s.start);   // 0..1 inside the shot
  SCENES[s.scene].update(t, p);          // animate world
  MOVES[s.move](camera, p, t, s);         // place camera
  composer.render();
  return true;
};
```

**Cuts are hard:** each shot computes its own camera from scratch, so changing shots is an instant cut. Never tween between shots.

---

## 3. Building Nolan worlds in three.js

The world must feel **huge, real and heavy**. Rules:

- **Scale:** build environments that are kilometres wide (a plane of 5000×5000 units, towers 300 units tall) and keep humans at about 1.8 units. A tiny figure in a huge frame is the signature shot.
- **Atmosphere:** always use fog (`scene.fog = new THREE.FogExp2(0x9aa6b2, 0.0025)`). Haze sells distance. Add drifting dust particles (`THREE.Points`, small and dim, slow seeded drift).
- **Light: one motivated key.** A `DirectionalLight` as sun or window with `castShadow` (shadow map 4096), a very low `HemisphereLight` for fill, and nothing else. Make the contrast high. Interiors use one `SpotLight` or `PointLight` from a practical source (a lamp mesh, a window plane with an emissive material).
- **Materials:** use `MeshStandardMaterial` with high roughness (0.7–0.95) for concrete, sand and metal. Add procedural noise textures from a `CanvasTexture` or a small seeded noise function to break up flat surfaces. Avoid shiny plastic.
- **Renderer:** `toneMapping = THREE.ACESFilmicToneMapping`, `toneMappingExposure ≈ 0.9`, `outputColorSpace = SRGBColorSpace`, `shadowMap.type = PCFSoftShadowMap`, `preserveDrawingBuffer: true`.
- **Human figures:** build stylised silhouettes from capsules and boxes (dark coat, no face detail). They read as real at distance and in silhouette. For close-ups, cut to objects instead: a watch, hands (simple capsule fingers in deep shadow), a door handle, a key, a product.
- **Time motifs:** a watch face (a disc with tick marks and rotating hands driven by `t`), a countdown, a pendulum, sand, waves (a displaced plane with seeded sine sums), a spinning top.

**Ready-made scene ideas:** a salt-flat desert with a lone figure; an endless symmetrical concrete corridor with ceiling lights; an ocean of slow giant waves under an overcast sky; a folding city (a tilted grid of box towers); a dark room lit by one window with dust beams; a space station ring against a planet; a watch close-up in tungsten light; a highway at night with headlight streaks.

For a product reel, put the product in these worlds like an artefact, lit by a single hard light on a black or concrete plinth with a slow push-in.

---

## 4. Camera rig library

Use `PerspectiveCamera`. Choose the FOV like a lens: **wide 60–75°** for scale, **normal 35–45°**, **long 15–25°** for close-ups and compression. Every move eases. Nothing linear.

```js
const V = (x,y,z)=>new THREE.Vector3(x,y,z);
const MOVES = {
  // slow push-in: relentless, 10–20% closer
  pushIn:(c,p,t,s)=>{ const a=V(...s.from), b=V(...s.to); c.position.lerpVectors(a,b,easeInOut(p)); c.lookAt(...s.look); },
  // pull-back reveal: start tight, end tiny-human-in-huge-world
  pullBack:(c,p,t,s)=>{ const k=easeInOut(p); c.position.lerpVectors(V(...s.from),V(...s.to),k); c.fov=THREE.MathUtils.lerp(s.fov0??30,s.fov1??70,k); c.updateProjectionMatrix(); c.lookAt(...s.look); },
  // aerial glide: high, slow, forward and slightly descending
  aerial:(c,p,t,s)=>{ c.position.set(s.x??0, THREE.MathUtils.lerp(400,250,p), THREE.MathUtils.lerp(600,-200,p)); c.lookAt(0,0,THREE.MathUtils.lerp(-200,-800,p)); },
  // locked-off: tripod, nothing moves
  locked:(c,p,t,s)=>{ c.position.set(...s.from); c.lookAt(...s.look); },
  // low-angle hero: near ground, tilting up
  heroTilt:(c,p,t,s)=>{ c.position.set(...s.from); const y=THREE.MathUtils.lerp(s.look[1]-1,s.look[1]+0.6,ease(p)); c.lookAt(s.look[0],y,s.look[2]); },
  // rolling frame: horizon rotates (reality bending)
  roll:(c,p,t,s)=>{ MOVES.pushIn(c,p,t,s); c.rotateZ(THREE.MathUtils.degToRad((s.deg??90)*easeInOut(p))); },
  // tracking alongside a moving subject
  track:(c,p,t,s)=>{ const x=THREE.MathUtils.lerp(s.x0,s.x1,p); c.position.set(x, s.h??1.6, s.dist??6); c.lookAt(x, s.h??1.5, 0); },
};
// handheld: add AFTER any move for chaos/intimacy (subtle, organic, seeded)
function handheld(c,t,amt=1){ const n=(f,o)=>Math.sin(t*f+o)*0.6+Math.sin(t*f*2.3+o*1.7)*0.4;
  c.position.x+=n(1.1,1)*0.02*amt; c.position.y+=n(0.9,2)*0.015*amt;
  c.rotateZ(n(0.7,3)*0.004*amt); c.rotateX(n(1.3,4)*0.003*amt); }
```

**Rack focus:** use `BokehPass` from three/addons and animate `focus` from the foreground object's distance to the face's distance over 0.6s. Use small apertures (0.0002–0.001). Too much blur looks fake.

**No crash zooms or FOV punches.** For impact, hard-cut from a wide shot to an extreme close-up.

---

## 5. The film look (post-processing)

Use `EffectComposer`: `RenderPass` → `UnrealBloomPass` (strength 0.25–0.45, radius 0.6, threshold 0.85; this gives halation on highlights) → optional `BokehPass` → a **custom film ShaderPass** → `OutputPass`.

```js
const FilmShader = {
  uniforms:{ tDiffuse:{value:null}, uTime:{value:0}, uGrain:{value:0.06}, uVignette:{value:0.9}, uLift:{value:0.02}, uSat:{value:0.72} },
  vertexShader:`varying vec2 vUv; void main(){vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
  fragmentShader:`uniform sampler2D tDiffuse; uniform float uTime,uGrain,uVignette,uLift,uSat; varying vec2 vUv;
  float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233))+uTime*91.7)*43758.5453);}
  void main(){ vec3 c=texture2D(tDiffuse,vUv).rgb;
    float l=dot(c,vec3(.2126,.7152,.0722));
    c=mix(vec3(l),c,uSat);                                  // restrained saturation
    c+= (1.-smoothstep(.0,.45,l))*vec3(-.01,.005,.03);       // cool steel-blue shadows
    c+= smoothstep(.55,1.,l)*vec3(.03,.015,-.01);            // warm amber highlights
    c=c*(1.-uLift)+uLift;                                   // lifted film blacks
    float d=distance(vUv,vec2(.5)); c*=mix(1.,smoothstep(.85,.25,d),uVignette*.55);
    c+=(h(vUv*1000.)-.5)*uGrain;                            // per-frame grain (seeded by time)
    gl_FragColor=vec4(c,1.); }`
};
```
Set `film.uniforms.uTime.value = Math.floor(t*FPS)` each frame so the grain changes every frame but stays deterministic.

For 16:9 output, add **2.39:1 letterbox bars** as black bands in the shader. For 9:16, don't letterbox. Use tall compositions instead (low horizon, vertical lines, subject in the upper third).

**Title cards:** a separate scene: black, white text drawn on a `CanvasTexture` plane. Use wide letter-spacing (0.4em), capitals, a thin sans-serif such as `Helvetica Neue, Arial`, and a 12-frame fade-in, a hold, then a hard cut. Keep on-screen text minimal and centred.

---

## 6. Rendering frames

`render.mjs`:
```js
import { chromium } from 'playwright'; import fs from 'fs';
const [W,H,FPS,DUR] = [1080,1920,24,Number(process.argv[2]??30)];
const only = process.argv[3]?.split(',').map(Number);   // optional: test frames
fs.mkdirSync('frames',{recursive:true});
const b = await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
const pg = await b.newPage({viewport:{width:W,height:H}});
pg.on('console',m=>console.log('[page]',m.text()));
await pg.goto('http://localhost:8080/scene.html'); await pg.waitForFunction('window.ready===true');
const list = only ?? [...Array(Math.round(DUR*FPS)).keys()];
for (const f of list){
  const data = await pg.evaluate(t=>{ window.renderFrame(t); return document.querySelector('canvas').toDataURL('image/jpeg',0.95); }, f/FPS);
  fs.writeFileSync(`frames/${String(f).padStart(6,'0')}.jpg`, Buffer.from(data.split(',')[1],'base64'));
  if (f%48===0) console.log('frame',f);
}
await b.close();
```
- **Test stills first:** `node render.mjs 30 36,120,240` and look at them with Read.
- Software GL is slow. Keep shadow maps at 2048–4096, particles under 20k and geometry modest. For long renders, run in the background and split the frame ranges across 2–4 processes.
- Set `window.ready=true` only after fonts and textures have loaded.

---

## 7. The score (synthesized, original, royalty-free)

`score.py` builds every layer with numpy at 48kHz, using cue times read from `timeline.json`:

```python
import numpy as np, json
from scipy.io import wavfile
from scipy.signal import butter, sosfilt
SR=48000; DUR=30; t=np.arange(int(SR*DUR))/SR; mix=np.zeros_like(t)
rng=np.random.default_rng(7)
def env(x,a,d): return np.clip(x/a,0,1)*np.exp(-np.maximum(x-a,0)/d)
def place(sig,at,gain=1.):
    i=int(at*SR); n=min(len(sig),len(mix)-i); mix[i:i+n]+=sig[:n]*gain
# tick: short bright click, speeds up with tension
def tick(): x=np.arange(int(.03*SR))/SR; return (rng.standard_normal(len(x))*env(x,.0005,.004))
# boom: deep brass/sub hit on hard cuts to wide shots + title cards
def boom(L=4.):
    x=np.arange(int(L*SR))/SR; f=55*np.exp(-x*.6)+28
    s=np.sin(2*np.pi*np.cumsum(f)/SR)+.5*np.sin(2*np.pi*np.cumsum(f*2)/SR)
    return np.tanh(1.8*s)*env(x,.01,1.3)
# Shepard-style rising tone: endless climb
def shepard(start,end,gain=.12):
    x=t[(t>=start)&(t<end)]-start; out=np.zeros_like(x); base=55; oct=7
    for k in range(oct):
        pos=((k+x/ (end-start)*2) % oct)/oct          # each octave slides up and wraps
        f=base*2**(pos*oct); amp=np.exp(-((pos-.5)**2)/.045)
        out+=amp*np.sin(2*np.pi*np.cumsum(f)/SR)
    place(out/oct*gain*np.clip(x/2,0,1),start)
# wind/room tone: filtered noise bed
wind=sosfilt(butter(2,[80,900],'bandpass',fs=SR,output='sos'),rng.standard_normal(len(t)))*.05
mix+=wind
# --- arrange to the shot list (example) ---
shepard(4,24)
ticks=np.concatenate([np.arange(2,12,1.0),np.arange(12,20,.5),np.arange(20,24,.25)])
for a in ticks: place(tick(),a,.35)
for a in [0.2,12.0,26.0]: place(boom(),a,.8)
mix[int(24*SR):int(25.2*SR)]=0                        # SILENCE DROP before the climax
mix/=np.max(np.abs(mix))*1.12
wavfile.write('score.wav',SR,(mix*32767).astype(np.int16))
```
Rules: booms land on **hard cuts to wide shots** and on the title card. Ticks accelerate as the cuts get faster. The rising tone runs under the whole build. There's **0.5–1.5s of total silence** right before the climax, then slam back in with a boom. If the user supplies a voiceover, duck the score by about 6dB under it.

---

## 8. Encode and mux

```bash
ffmpeg -y -framerate 24 -i frames/%06d.jpg -i score.wav \
  -c:v libx264 -preset veryfast -crf 17 -pix_fmt yuv420p -movflags +faststart \
  -c:a aac -b:a 256k -af loudnorm=I=-14:TP=-1.5:LRA=9 -shortest film.mp4
```
Then check it: `ffmpeg -i film.mp4 -vf "select='not(mod(n\,120))'" -vsync 0 check_%02d.jpg` and look at the frames. Name the delivered file plainly, for example `Nolan Reel - Title.mp4`.

---

## 9. Million-dollar checklist (check the stills, not the code)

- [ ] Does the opening frame show epic scale, with a hook in the first 1.5s?
- [ ] Is there at least one tiny-figure-in-a-vast-world shot and at least one extreme close-up?
- [ ] Is the fog or haze visible, with depth layered from foreground to background?
- [ ] Is there one motivated key light with real shadow and no flat, evenly lit frames?
- [ ] Is the grade cool and restrained, with warmth only on human or practical light? Grain visible but subtle?
- [ ] Do the camera moves ease in and out? No linear motion, no crash zooms, and handheld only where it's motivated?
- [ ] Are all cuts hard, with shot lengths shrinking toward the climax?
- [ ] Is the score in sync: booms on cuts, ticks accelerating, a silence drop, then the release?
- [ ] Does it end on a held image, then black with a clean title card?
- [ ] Did you look at the final MP4 frames yourself before sending?

## Honest limits (tell the user when relevant)

Code-built scenes look like **stylised, moody CGI cinema**, not photoreal live action. Realistic human faces and complex characters aren't feasible this way, so lean on silhouettes, scale, light, objects and environments. That's also where this style is strongest. For a photoreal person, suggest combining these shots with AI-generated or filmed footage, using the shot plan from nolan-cinematic-director.
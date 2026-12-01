# Tinker Row: handoff

Where things stand, how to run everything on your own machine, and what's planned next.

## Current state (v1, playable)

- **Live build:** https://claude.ai/artifact/RXXPVo8Cb2CRx7UP8iLKmr (private to you until you share it).
- **Loop:** counter → scan → unscrew 4 screws → swipe the hatch off → pull the burnt part → seat the right part from
  the tray → hatch back on → drive the screws → power switch → payout.
- **Story:** 7 days, 3 customers a day, 5 regulars, 4 relics. After day 7 the shop runs in endless mode.
- **Upgrades:** Power Driver, Long-range Probe, Parts Sorter, Polished Tip Jar.
- **Sound panel:** Thock / Clack / Ceramic button feel, four volume sliders, haptics toggle, a test button for each sound.
- **Save:** browser `localStorage`, key `tinkerrow.save.v1`.
- **Tested:** one full repair, automated on an emulated iPhone 13, no errors. The sounds have been measured but
  not listened to. Tune them by ear in the sound panel.

## Run it locally

```
python3 TinkerRow/tools/make_play.py            # rebuild web/play.html after editing web/index.html
python3 -m http.server -d TinkerRow/web 8000    # then open http://localhost:8000/play.html
```

To play on your phone, open `http://<your-computer-ip>:8000/play.html` while the phone is on the same Wi-Fi.

## Regenerate the assets

| What | Command | Needs | Time (4 CPU cores) |
|---|---|---|---|
| Parts (+ burnt) | `python TinkerRow/art/render_parts.py` | `pip install bpy` (Blender 5.x as a module, Python 3.13) or `blender -b -P ...` | ~10 min |
| Droids | `python TinkerRow/art/render_droids.py` | same | ~6 min |
| Chassis, hatch, tools | `python TinkerRow/art/render_props.py` | same | ~18 min |
| Shop | `python TinkerRow/art/render_shop.py` (`only=front` / `only=bench`) | same | ~12 min |
| Sounds + music | `python TinkerRow/audio/make_sounds.py` | `pip install numpy scipy` | ~5 s |

Every art script accepts `--quick` (16 samples, for previews) and `only=name1,name2`.

Pitfalls already found and fixed (keep these in mind when adding scenes):
- `import bpy` must come before `import bmesh`.
- Lights set `visible_camera = False` and `visible_transmission = False`. Otherwise big fill lights show up as white discs, even through glass.
- The tilted ortho camera is built from an explicit basis (image up = world +Y). `to_track_quat` rotates the image.
- The game sizes its canvas from `document.documentElement.clientWidth`, not `innerWidth`. On mobile, `innerWidth` grows when anything overflows, which creates a feedback loop.

## Automated playtest

```
npm i playwright && npx playwright install chromium
python3 -m http.server -d TinkerRow/web 8765 &
node TinkerRow/tools/playtest.js        # screenshots land in TinkerRow/tools/shots/
```

The game exposes `window.__tinker` (state, layout, `socketPos`, `screwPos`, `traySlot`, `buttons`) so the test can
aim its gestures.

## Next round (requested: more variety, refined animations)

The feedback was that it gets repetitive. The plan below is ready to build.

### 1. New issue types, each with its own fix
The job model changes from "N burnt sockets" to a list of **issues**. The scanner finds all of them, and you fix them in any order.

| Issue | Where | Fix | Alternative |
|---|---|---|---|
| Burnt part | a socket | pull it, seat a new part from the tray | none |
| Snapped wire | a gap in the wiring loom | **Soldering iron**: hold on the gap. The tip heats, then the solder blob grows. Letting go early leaves a cold joint you must redo | none |
| Loose connector | dangling cable near the top connector strip | drag the plug to the port. It's keyed: tap to flip it 180°, then it latches with a click-clack | none |
| Grime / corrosion | over a healthy part | **Brush**: scrub back and forth. A scratch-off mask erases the grime, then a sparkle | replace the part from the tray (costs parts) |
| Debris | 3–6 bits scattered on the board | **Tweezers**: drag each bit to the scrap bin. Themed per droid: tea leaves (Pim), sand and rust flakes (Gus), sequins (Volta), feathers and letters (Tick), rain droplets (Rook) | none |
| Out of tune | a servo, gear, crystal or lens | **Tuner**: a dial overlay over a scope. Turn it with notched detents until the wave runs clean, hold still 0.5 s, and it locks | none |
| Drained cell | a battery | **Charger**: hold to charge, release in the green band (85–100%). Overcharging sparks and drops it to 40% | swap in a new cell from the tray (costs parts) |

- **Tool belt:** slides in at the bottom once the hatch is off: Tweezers, Brush, Iron, Tuner, Charger. With no tool selected you use your hands. Using the wrong tool gives a gentle hint and no penalty.
- **Receipt:** gets a **Parts used** line (−5 cr per tray part), so in-place fixes are worth more.
- **Progressive introduction:** day 1 burnt; day 2 adds grime and debris; day 3 wire; day 4 plug; day 5 tune; day 6 charge. From day 4, jobs have 2–3 mixed issues. The first job that uses a new type shows a one-card tutorial.

### 2. Fastener variety
- Per droid: Phillips screws (Pim, Volta), hex bolts (Gus, Rook: more turns, deeper ticks), thumbscrews (Tick: fewer turns).
- From day 3, sometimes one fastener is **rusted in**: twisting it only creaks. Tap it 3 times to knock it loose (knock sound, rust flakes), then twist.

### 3. Animation polish
- Counter ↔ bench: a camera pan. Snapshot the old frame and slide the scenes vertically, instead of a fade.
- At the counter: the droid shows its fault with a periodic glitch (horizontal slice offset and flicker) and smoke puffs. On payout it does a happy hop with squash and stretch, and sparkles.
- Hatch: lifts with a 1.03–1.06 scale and a growing shadow, tilts as it slides away, and slams back down with a slight squash and dust puffs.
- Screws: motion-blur ghosts while spinning, an arc out, then two bounces in the dish.
- Pulling a part: a wobble that grows with tension, then it pops free with a burst. Burnt parts tumble into the scrap bin and bounce.
- Seating a part: it drops from 1.15× scale with a squash and an overshoot settle. The clips flash. Tray parts bob gently, and the target socket glows when a part is held over it.
- Power on: LEDs light up around the sockets in sequence, the chassis glow breathes, and the droid's eyes flicker back on at the counter.
- Payout: receipt rows slide in one at a time, the total counts up with ticks, and coins bounce in the jar.
- Ambience: dust motes drift in the bench lamp light, and the lamp flickers occasionally.

### Assets the next round needs
- **New Blender script `art/render_tools.py`:** reuse `stage()` and `camera()` from `render_props.py`, at 200 px per unit, the same as the chassis. Contents:
  - tools: soldering iron, wire brush, tweezers, charger clamp, tuning knob
  - fasteners: hex bolt, thumbscrew (same framing as `screw.png`)
  - connector: plug with a key notch
  - debris: tea leaves, sand, rust flakes, sequins, feather, letter, water drops
- **Drawn on the canvas, no art files:** wires and frayed ends, solder blobs, the grime noise mask, the charge meter, and the scope and dial ring.
- **New sounds in `audio/make_sounds.py`:** solder sizzle (loop), scrub (3 takes), tweezer pick, knock (3 takes), rusty creak, dial detent, plug latch, charger hum (loop, pitch rides with charge), sparkle/shine, and a glitch chirp at the counter.

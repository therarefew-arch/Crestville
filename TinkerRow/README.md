# Tinker Row

A cozy sci-fi droid repair shop for your phone. You've inherited your Aunt Maren's repair
shop on Tinker Row, in rainy Crestville, under a ringed planet. The regulars bring their
droids in, and each one comes back with the same strange burn marks.

**Play it:** open `web/play.html` from any static web server (see below), or use the
published Artifact link.

## The loop

Each customer takes about a minute:

1. **At the counter.** A droid tells you what's wrong, and you get a repair ticket.
2. **Scan.** Drag the probe over the closed hatch. The static crackles louder as you get
   close to a fault, then locks on.
3. **Unscrew.** Twist each of the four screws out with a circular finger motion, or press
   and hold. Every 40° is a ratchet click. Screws pop free and land in the dish.
4. **Open.** Swipe the hatch off.
5. **Pull.** Drag the burnt part out. It resists, then comes free in a burst of sparks.
   Toss it in the scrap bin. Pulling a healthy part counts as a slip.
6. **Replace.** Find the matching new part in your tray and drag it into the empty socket.
   It seats with a heavy click and the clips latch. A wrong part won't fit.
7. **Close up.** Drag the hatch back on, drop the screws in, and drive them home.
8. **Power on.** Flip the switch.
9. **Get paid.** You earn a repair fee, a speed tip and a bonus for careful hands.

Three customers make a day. After each day there's a shop log entry and upgrades to buy:
Power Driver, Long-range Probe, Parts Sorter and Polished Tip Jar. The story runs over
seven days. You find four Old Earth relics hidden inside droids, and the rain finally
stops. After that the shop stays open with endless customers.

## How it's made

Everything is generated from code in this folder. There are no asset packs and no sample
libraries.

| Folder | What it makes |
|---|---|
| `art/render_parts.py` | 16 machine parts plus 4 relics, modelled in Blender and rendered with Cycles. Each part also gets a *burnt* version (charred, with glowing cracks). |
| `art/render_droids.py` | The five regulars (Pim, Gus, Volta, Tick, Officer Rook), each in a worried and a happy pose. |
| `art/render_props.py` | Each droid's open chassis and hatch, plus the screw, screwdriver, scanner, power toggle, credit chip and parts tray. Also writes `props.json` with socket and screw positions. |
| `art/render_shop.py` | The shopfront (rainy window, neon city, ringed planet, shelves, lamp), the counter as its own layer, and the top-down workbench. |
| `audio/make_sounds.py` | Every sound, synthesised with modal synthesis: ratchet clicks, screw pops and drops, hatch clunks, part pulls, latching seats, scanner static, chimes, the door bell, coins, rain and a 16-bar jazz loop. |
| `web/` | The game: `index.html` (the page), `game.js`, `story.js`, `play.html` (standalone wrapper) and `assets/`. |

### Re-rendering the art

You need Blender 4.2 or newer. Either run the scripts inside Blender:

```
blender -b -P TinkerRow/art/render_parts.py
```

or install Blender as a Python module (`pip install bpy`) and run them directly:

```
python TinkerRow/art/render_parts.py            # full quality
python TinkerRow/art/render_parts.py --quick    # fast preview
python TinkerRow/art/render_parts.py only=gear,tube
```

### Regenerating the sounds

```
pip install numpy scipy
python TinkerRow/audio/make_sounds.py
```

### Running the game locally

```
python3 TinkerRow/tools/make_play.py          # rebuilds web/play.html from web/index.html
python3 -m http.server -d TinkerRow/web 8000
```

Then open `http://localhost:8000/play.html`. On a phone on the same network, use your
computer's IP address instead of `localhost`.

## Sound

The sound panel (speaker icon, top right) lets you pick the button feel: **Thock** (deep,
lubed keyboard), **Clack** (bright) or **Ceramic** (glassy). It also has volume controls for
clicks, jazz radio and rain, a haptics toggle for Android, and a test button for every sound.
Each button press and release is a separate sound, the way a keyswitch goes down and then
comes back up. Each play also gets a slightly different pitch and level, so repeated taps
never sound identical.

## Picking this up

See [HANDOFF.md](HANDOFF.md) for the current state, local setup, the automated playtest and the plan for the next round.

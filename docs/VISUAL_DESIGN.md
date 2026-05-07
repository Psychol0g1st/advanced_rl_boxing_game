# 2D Visual Design Guidelines

This document defines the minimal, clean visual style for the top-down 2D boxing arena.

## 1. Camera and Projection

- **Top-down orthographic** camera looking straight along the Y axis
- No perspective distortion — all circles remain perfect circles regardless of position
- The entire ring fits in view; fighters are large enough to read body language

## 2. Arena Background

```text
background: warm beige / light gray   (#f4f5ef or oklch(0.97 0.014 95.32))
ring: off-white circle                 (#faf9f6)
ring outline: dark gray stroke         (#4a4a4a, 3px)
outer area: slightly darker beige      (#e8e4dc)
```

The ring is a single large disc mesh with a dark outline torus or edge highlight.

## 3. Fighters

Each fighter is a group of procedural Babylon.js meshes (discs / cylinders flattened on Y):

### Body
- Large circle, radius = `bodyRadius`
- **Blue fighter:** blue/purple fill (`#6366f1`)
- **Red fighter:** pink/red fill (`#f43f5e`)
- Soft outline, same hue but darker

### Head
- Smaller circle, radius = `headRadius`
- Offset forward from body center by `headOffset`
- Same hue as body, slightly lighter
- When stunned: light gray overlay or opacity pulse

### Fists
- Tiny circles, radius = `fistRadius`
- Left and right, positioned at base + extension
- **Inactive:** opacity 0.35, small radius
- **Extending / active:** opacity 1.0, full radius, bright highlight
- **Retracting / cooldown:** opacity 0.5

## 4. Status Bars

Each fighter shows two small horizontal bars floating near the body:

```text
top bar: head health / consciousness
bottom bar: stamina / body energy
```

Simplified display:

- **Green bar:** stamina (bottom)
- **White/blue/pink bar:** head health (top) — tinted to match fighter hue

Bars shrink from right to left as values decrease. No text labels; pure visual.

## 5. Minimalism Rules

- No textures — flat pastel colors only
- No shadows — the top-down view makes them unnecessary
- No particle effects in PoC — punches are communicated by fist color/state
- No complex animations — movement is interpolated linearly between physics ticks
- Clean 2D look: pastel colors, thin outlines, generous whitespace

## 6. Debug Overlay (Optional)

For development, toggleable debug lines:

- Fighter facing direction arrow (short ray from body center)
- Velocity vector arrow
- Punch reach radius circle (faint, while punching)
- Collision radius circles (very faint, toggled)

## 7. GUI Layer

The SvelteKit DOM layer sits above the canvas and can show:

- Episode timer
- Score / win counters
- Agent policy name (e.g., "PPO v12 vs Scripted")
- Pause / step / reset controls
- Speed multiplier (1×, 2×, 4×)

Keep the DOM overlay minimal and translucent so it does not obscure the ring.

#!/usr/bin/env python3
"""
Earn-A-Pint — Pint Glass Sprite Generator
==========================================
Generates 5 RGBA PNG sprites for the Garmin Forerunner 255 data field.

Outputs (100×140 px each, transparent background):
  resources/drawables/pint_empty.png    0%   fill
  resources/drawables/pint_low.png     25%   fill
  resources/drawables/pint_medium.png  50%   fill
  resources/drawables/pint_high.png    75%   fill
  resources/drawables/pint_full.png   100%   fill + foam head

Technique: draw at 4× (400×560), downsample with LANCZOS for smooth edges.
"""

from PIL import Image, ImageDraw
import math
import random
import os

# ── Output dimensions ──────────────────────────────────────────────────────────
W, H = 100, 140          # final sprite size
S    = 4                 # super-sampling factor
SW, SH = W * S, H * S   # working canvas: 400 × 560
CX = SW // 2             # horizontal centre

# ── Nonic pint glass inner-edge profile (4× pixel space) ──────────────────────
# A nonic (no-nick) pint glass: wide rim, tapers down, slight bulge ~40% from top,
# continues tapering to a slightly flared base.
# Each entry: (y, inner_half_width)
# Y=0 = top of canvas.  Glass sits in the middle band of the canvas (leaves
# room above for foam and below for the glass base slab).
INNER = [
    (112,  144),   # rim top          → 28 px at 1×
    (144,  133),   # rim shoulder
    (200,  118),   # upper body
    (268,  109),   # above nonic
    (300,  114),   # nonic bump peak
    (332,  107),   # below nonic
    (400,   99),   # lower body
    (460,   95),   # just above base
    (480,   97),   # base floor inner → 120 px at 1×
]

WALL      = 14   # glass-wall thickness (4× px) ≈ 3.5 px at 1×
BASE_SLAB = 26   # bottom slab height (4× px)   ≈ 6.5 px at 1×

Y_TOP = INNER[0][0]   # 112
Y_BOT = INNER[-1][0]  # 480


# ── Geometry helpers ───────────────────────────────────────────────────────────

def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _interp_hw(y: int) -> float:
    """Return inner glass half-width at pixel row y (4× space)."""
    if y <= INNER[0][0]:
        return INNER[0][1]
    if y >= INNER[-1][0]:
        return INNER[-1][1]
    for i in range(len(INNER) - 1):
        y0, w0 = INNER[i]
        y1, w1 = INNER[i + 1]
        if y0 <= y <= y1:
            t = (y - y0) / (y1 - y0)
            return _lerp(w0, w1, t)
    return INNER[-1][1]


def _inner(y: int):
    """Return (left_x, right_x) of inner glass edge at row y."""
    hw = _interp_hw(y)
    return int(CX - hw), int(CX + hw)


def _outer(y: int):
    """Return (left_x, right_x) of outer glass edge at row y."""
    hw = _interp_hw(y) + WALL
    return int(CX - hw), int(CX + hw)


# ── Colour palette ─────────────────────────────────────────────────────────────
BEER_SURFACE  = (242, 168,  32, 230)   # bright golden-amber at beer surface
BEER_DEPTH    = (140,  68,   8, 230)   # deep amber at glass base
SHIMMER_LINE  = (255, 215,  85, 165)   # surface shimmer

GLASS_TINT    = (185, 220, 255,  24)   # barely-visible glass fill
GLASS_EDGE    = (200, 228, 255, 215)   # glass outline
GLASS_EDGE_DIM= (200, 228, 255,  75)   # inner rim, softer

HIGHLIGHT_PLY = (255, 255, 255,  58)   # side-wall reflection polygon
HIGHLIGHT_LN  = (255, 255, 255,  88)   # bright edge line on left wall

FOAM_BASE     = (247, 242, 224, 250)   # creamy foam fill
FOAM_BUMP     = (253, 250, 238, 254)   # foam bump circles
FOAM_BUMP2    = (255, 253, 244, 254)   # second-row bumps (lighter)
FOAM_SHADOW   = (210, 200, 175, 115)   # shadow at base of foam
FOAM_HI       = (255, 255, 255, 108)   # foam highlight glint


# ── Sprite renderer ────────────────────────────────────────────────────────────

def make_sprite(fill: float) -> Image.Image:
    """
    Render one pint glass sprite at fill level 0.0–1.0.
    fill=1.0 adds a foam head on top.
    Returns a 100×140 RGBA image.
    """
    canvas = Image.new('RGBA', (SW, SH), (0, 0, 0, 0))
    draw   = ImageDraw.Draw(canvas)

    inner_h = Y_BOT - Y_TOP   # 368 px (4× space)

    # ── 1. BEER FILL ──────────────────────────────────────────────────────────
    if fill > 0.0:
        beer_px   = int(inner_h * min(fill, 1.0))
        y_surface = Y_BOT - beer_px                        # top of beer

        # Solid base polygon (ensures no gaps between gradient bands)
        base_poly = []
        for y in range(y_surface, Y_BOT + 1):
            lx, rx = _inner(y)
            base_poly.append((lx, y))
        for y in range(Y_BOT, y_surface - 1, -1):
            lx, rx = _inner(y)
            base_poly.append((rx, y))
        if len(base_poly) > 2:
            draw.polygon(base_poly, fill=BEER_DEPTH)

        # Vertical gradient: row-by-row horizontal lines
        for y in range(y_surface, Y_BOT + 1):
            t   = (Y_BOT - y) / max(beer_px, 1)           # 1.0 at surface
            r   = int(_lerp(BEER_DEPTH[0], BEER_SURFACE[0], t))
            g   = int(_lerp(BEER_DEPTH[1], BEER_SURFACE[1], t))
            b   = int(_lerp(BEER_DEPTH[2], BEER_SURFACE[2], t))
            a   = int(_lerp(BEER_DEPTH[3], BEER_SURFACE[3], t))
            lx, rx = _inner(y)
            draw.line([(lx, y), (rx, y)], fill=(r, g, b, a))

        # Side-wall darkening: the edges of the beer appear darker (refraction)
        # Draw narrow dark strips on the inner left and right edges of beer
        edge_dark = (100, 48, 5, 80)
        for y in range(y_surface, Y_BOT + 1):
            lx, rx = _inner(y)
            w = rx - lx
            edge_w = max(S, int(w * 0.06))
            draw.line([(lx, y), (lx + edge_w, y)], fill=edge_dark)
            draw.line([(rx - edge_w, y), (rx, y)], fill=edge_dark)

        # Carbonation bubbles (deterministic, 12 scattered dots)
        rng = random.Random(7)      # fixed seed → same bubbles every run
        if beer_px > S * 18:
            n_bubbles = 10
            for _ in range(n_bubbles):
                xf  = rng.uniform(0.20, 0.80)
                yf  = rng.uniform(0.12, 0.88)
                by  = y_surface + int(beer_px * yf)
                by  = min(by, Y_BOT - S)
                lx, rx = _inner(by)
                bx  = int(_lerp(lx, rx, xf))
                br  = rng.randint(S, S + 3)
                ba  = rng.randint(75, 120)
                draw.ellipse([bx - br, by - br, bx + br, by + br],
                             fill=(228, 182, 58, ba))

        # Beer surface shimmer (bright horizontal glow at surface)
        lx_s, rx_s = _inner(y_surface)
        for dy in range(5):
            a = max(0, SHIMMER_LINE[3] - dy * 38)
            draw.line([(lx_s, y_surface + dy), (rx_s, y_surface + dy)],
                      fill=(SHIMMER_LINE[0], SHIMMER_LINE[1], SHIMMER_LINE[2], a))

    # ── 2. FOAM HEAD (full glass only) ────────────────────────────────────────
    if fill >= 1.0:
        lx_rim, rx_rim = _inner(Y_TOP)
        fw = rx_rim - lx_rim                               # foam width = inner rim width

        foam_h     = int(SH * 0.086)                       # ~12 px at 1×
        foam_base  = Y_TOP                                 # foam rests on rim
        foam_top   = foam_base - foam_h

        # Base blob: fat ellipse, slightly overlapping glass rim
        draw.ellipse(
            [lx_rim, foam_base - foam_h,
             rx_rim, foam_base + foam_h // 5],
            fill=FOAM_BASE
        )

        # Bumpy top row: 7 overlapping hemispheres
        n_bumps = 7
        bump_r  = int(foam_h * 0.50)
        bump_cy = foam_base - int(foam_h * 0.60)
        for i in range(n_bumps):
            bx     = lx_rim + int((i + 0.5) * fw / n_bumps)
            offset = int(bump_r * 0.20 * math.sin(i * 2.09))
            by     = bump_cy + offset
            draw.ellipse([bx - bump_r, by - bump_r, bx + bump_r, by + bump_r],
                         fill=FOAM_BUMP)

        # Second (smaller) row of bumps between the first row
        bump_r2 = int(bump_r * 0.66)
        for i in range(n_bumps - 1):
            bx  = lx_rim + int((i + 1.0) * fw / n_bumps)
            by  = bump_cy - bump_r + bump_r2 // 2
            draw.ellipse([bx - bump_r2, by - bump_r2, bx + bump_r2, by + bump_r2],
                         fill=FOAM_BUMP2)

        # Subtle shadow at foam base (foam touching the beer)
        draw.rectangle(
            [lx_rim, foam_base - S * 3, rx_rim, foam_base + S * 2],
            fill=FOAM_SHADOW
        )

        # Specular highlight on foam surface (left-centre glint)
        hi_x1 = lx_rim + int(fw * 0.14)
        hi_x2 = lx_rim + int(fw * 0.32)
        draw.ellipse(
            [hi_x1, foam_top + S * 2, hi_x2, foam_top + S * 6],
            fill=FOAM_HI
        )

    # ── 3. GLASS WALLS ────────────────────────────────────────────────────────
    # Left wall fill (outer-left → inner-left, going down then back up)
    lw_poly  = [(ox, y) for y in range(Y_TOP, Y_BOT + 1) for lx, rx in [_inner(y)] for ox in [lx - WALL]]
    lw_poly += [(_inner(y)[0], y) for y in range(Y_BOT, Y_TOP - 1, -1)]
    if len(lw_poly) > 2:
        draw.polygon(lw_poly, fill=GLASS_TINT)

    # Right wall fill (outer-right → inner-right)
    rw_poly  = [(rx + WALL, y) for y in range(Y_TOP, Y_BOT + 1) for lx, rx in [_inner(y)]]
    rw_poly += [(_inner(y)[1], y) for y in range(Y_BOT, Y_TOP - 1, -1)]
    if len(rw_poly) > 2:
        draw.polygon(rw_poly, fill=GLASS_TINT)

    # Bottom slab
    lx_b, rx_b = _inner(Y_BOT)
    y_slab_bot = Y_BOT + BASE_SLAB
    draw.polygon(
        [(lx_b - WALL, Y_BOT), (rx_b + WALL, Y_BOT),
         (rx_b + WALL, y_slab_bot), (lx_b - WALL, y_slab_bot)],
        fill=GLASS_TINT
    )

    # ── 4. GLASS OUTLINES ─────────────────────────────────────────────────────
    line_w = S * 2      # 8 px at 4× = 2 px at 1×

    # Outer left and right walls
    draw.line([(_outer(y)[0], y) for y in range(Y_TOP, Y_BOT + 1)],
              fill=GLASS_EDGE, width=line_w)
    draw.line([(_outer(y)[1], y) for y in range(Y_TOP, Y_BOT + 1)],
              fill=GLASS_EDGE, width=line_w)

    # Base bottom line
    draw.line([(lx_b - WALL, y_slab_bot), (rx_b + WALL, y_slab_bot)],
              fill=GLASS_EDGE, width=line_w)

    # Rim ellipse (top opening)
    lx_to, rx_to = _outer(Y_TOP)
    rim_vr = int(SH * 0.015)    # vertical radius
    draw.ellipse([lx_to, Y_TOP - rim_vr, rx_to, Y_TOP + rim_vr],
                 outline=GLASS_EDGE, width=line_w)

    # Inner rim line (softer, inside the outer rim)
    lx_ti, rx_ti = _inner(Y_TOP)
    draw.ellipse([lx_ti, Y_TOP - rim_vr // 2, rx_ti, Y_TOP + rim_vr // 2],
                 outline=GLASS_EDGE_DIM, width=S)

    # ── 5. GLASS REFLECTIONS / HIGHLIGHTS ─────────────────────────────────────
    # Left-side vertical reflection strip (10–17 % from inner-left edge)
    hi_poly  = [(_inner(y)[0] + int((_inner(y)[1] - _inner(y)[0]) * 0.10), y)
                for y in range(Y_TOP, Y_BOT + 1)]
    hi_poly += [(_inner(y)[0] + int((_inner(y)[1] - _inner(y)[0]) * 0.17), y)
                for y in range(Y_BOT, Y_TOP - 1, -1)]
    if len(hi_poly) > 2:
        draw.polygon(hi_poly, fill=HIGHLIGHT_PLY)

    # Thin bright edge line at very left inner wall
    draw.line([(_inner(y)[0] + S, y) for y in range(Y_TOP, Y_BOT + 1)],
              fill=HIGHLIGHT_LN, width=S)

    # Thin secondary highlight strip on right side (subtle, much dimmer)
    rhi_poly  = [(_inner(y)[1] - int((_inner(y)[1] - _inner(y)[0]) * 0.06), y)
                 for y in range(Y_TOP, Y_BOT + 1)]
    rhi_poly += [(_inner(y)[1] - int((_inner(y)[1] - _inner(y)[0]) * 0.10), y)
                 for y in range(Y_BOT, Y_TOP - 1, -1)]
    if len(rhi_poly) > 2:
        draw.polygon(rhi_poly, fill=(255, 255, 255, 22))

    # ── 6. DOWNSAMPLE ─────────────────────────────────────────────────────────
    return canvas.resize((W, H), Image.LANCZOS)


# ── Main ───────────────────────────────────────────────────────────────────────

SPRITES = [
    (0.00, 'pint_empty'),
    (0.25, 'pint_low'),
    (0.50, 'pint_medium'),
    (0.75, 'pint_high'),
    (1.00, 'pint_full'),
]

if __name__ == '__main__':
    # Resolve output path relative to this script's location
    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_dir = os.path.dirname(script_dir)
    out_dir = os.path.join(project_dir, 'resources', 'drawables')
    os.makedirs(out_dir, exist_ok=True)

    for fill, name in SPRITES:
        sprite = make_sprite(fill)
        path   = os.path.join(out_dir, f'{name}.png')
        sprite.save(path, 'PNG', optimize=False)
        bar = '#' * int(fill * 20) + '-' * (20 - int(fill * 20))
        print(f'  [{bar}] {int(fill*100):3d}%  ->  {path}')

    print(f'\nAll 5 sprites saved to {out_dir}')
    print(f'Dimensions: {W}×{H} px, RGBA, transparent background')

#!/usr/bin/env python3
"""Build a vertical Instagram Reel for 1183 Blue Lake Way."""
import os, subprocess, sys, shutil

SRC = "/home/user/sffd/reel_assets/clips"
WORK = "/tmp/claude-0/s/301634614482/scratchpad/work"
OUT = "/home/user/sffd/reel_assets/1183_Blue_Lake_Way_Reel.mp4"

FONT_BLACK = "/usr/share/fonts/opentype/inter/InterDisplay-Black.otf"
FONT_BOLD = "/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf"
FONT_MED = "/usr/share/fonts/opentype/inter/InterDisplay-Medium.otf"
FONT_SEMI = "/usr/share/fonts/opentype/inter/InterDisplay-SemiBold.otf"

W, H, FPS = 1080, 1920, 30
XF = 0.20  # transition length

# (file, start, length, zoom_direction)  zoom: "in" | "out" | "none"
BEATS = [
    ("1793ab24-DJI_20261217_143015_822_video.mov",  8.50, 3.00, "in"),   # 1  front exterior + TITLE
    ("7363b31f-IMG_6396.mov",                       1.60, 1.30, "out"),  # 2  front, 2nd angle (4K)
    ("7b867f0e-DJI_20261217_145604_638_video.mov",  0.30, 1.20, "in"),   # 3  driveway / landscaping
    ("00551d68-DJI_20261217_143101_105_video.mov",  7.90, 1.50, "in"),   # 4  walkway -> front doors
    ("c80ea10d-DJI_20261217_145859_880_video.mov",  1.00, 1.50, "out"),  # 5  step inside, live-edge slab
    ("05974072-DJI_20261217_143152_297_video.mov", 11.10, 1.50, "in"),   # 6  entry -> living
    ("14ce4649-DJI_20261217_145213_163_video.mov",  0.30, 1.30, "out"),  # 7  living room seating
    ("fa13e7aa-DJI_20261217_145400_911_video.mov",  2.30, 1.40, "in"),   # 8  living -> dining, vaulted
    ("97030832-DJI_20261217_145335_185_video.mov",  2.90, 1.40, "out"),  # 9  dining + chandelier + slider
    ("1ccca66d-DJI_20261217_145043_330_video.mov",  0.90, 1.60, "in"),   # 10 kitchen hero
    ("ae35e4a4-DJI_20261217_145438_860_video.mov",  1.30, 1.40, "out"),  # 11 kitchen quartz + ovens
    ("442da9a5-DJI_20261217_145454_371_video.mov",  1.10, 1.40, "in"),   # 12 kitchen sink + window
    ("eaee6736-DJI_20261217_145520_712_video.mov",  0.50, 1.50, "out"),  # 13 cooktop -> shelving -> fireplace
    ("591de69d-DJI_20261217_145115_623_video.mov",  0.50, 1.30, "in"),   # 14 fireplace
    ("e8d2ab92-DJI_20261217_145150_918_video.mov",  0.70, 1.20, "out"),  # 15 wine bar nook
    ("172380c7-DJI_20261217_145130_970_video.mov",  0.50, 1.60, "in"),   # 16 primary bedroom
    ("be5cfdcf-DJI_20261217_143422_689_video.mov",  1.10, 1.50, "out"),  # 17 primary bath
    ("7efcc559-DJI_20261217_145256_215_video.mov",  1.70, 1.40, "in"),   # 18 bath 2 - glass shower
    ("6d81a3bc-DJI_20261217_145232_814_video.mov",  1.30, 1.40, "out"),  # 19 bath 3 - vanity
    ("4ea9be44-DJI_20261217_143517_815_video.mov",  0.60, 1.30, "in"),   # 20 deck + pergola
    ("65caac69-DJI_20261217_143640_179_video.mov",  0.60, 1.50, "out"),  # 21 pool
    ("06dea483-DJI_20261217_143707_391_video.mov",  3.00, 2.40, "in"),   # 22 pool glide - payoff
    ("2f77788a-DJI_20261217_143559_861_video.mov",  1.10, 1.20, "out"),  # 23 citrus tree / yard
]

# whip-style and punch transitions, cycled
TRANSITIONS = [
    "slideleft", "zoomin", "slideright", "smoothup", "slideleft",
    "zoomin", "slideright", "fadeblack", "slideleft", "zoomin",
    "slideright", "smoothleft", "slideleft", "zoomin", "slideright",
    "fadeblack", "slideleft", "zoomin", "slideright", "smoothup",
    "zoomin", "fade",
]

ENDCARD_LEN = 4.0


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        print("FAILED:", " ".join(cmd[:12]), "...", file=sys.stderr)
        print(p.stderr[-3000:], file=sys.stderr)
        sys.exit(1)
    return p


def probe_duration(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    return float(p.stdout.strip())


def esc(t):
    return t.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\u2019").replace("%", "\\%")


ZOOM = 0.14  # 14% push over the length of a beat

# beat index -> (base_zoom, y_bias). Reframes shots whose subject sits high in
# the frame so the house fills the Reel instead of the road in front of it.
# y_bias is a fraction of the scaled height; negative moves the crop window up.
REFRAME = {
    0: (1.28, -0.10),   # front exterior: drop most of the foreground asphalt
    1: (1.16, -0.07),   # front, second angle
}


def zoom_filter(direction, length, base=1.0, bias=0.0):
    """Smooth continuous push-in / pull-out via a per-frame scale, then centre crop.

    Done with scale(eval=frame) rather than zoompan: zoompan re-times the stream
    when its fps option disagrees with the trimmed input's timebase, which
    silently stretched every segment ~20x.
    """
    cover = (f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,"
             f"crop={W}:{H}")
    if direction == "none" and base == 1.0 and bias == 0.0:
        return cover
    p = f"min(1,t/{length})"
    if direction == "in":
        wexpr = f"{W}*({base}+{ZOOM}*{p})"
    elif direction == "out":
        wexpr = f"{W}*({base}+{ZOOM}*(1-{p}))"
    else:
        wexpr = f"{W}*{base}"
    place = (f"crop={W}:{H}:x='(in_w-out_w)/2':"
             f"y='max(0,min(in_h-out_h,(in_h-out_h)/2+({bias})*in_h))'")
    dyn = f"scale=w='trunc(({wexpr})/2)*2':h=-2:eval=frame:flags=bicubic,{place}"
    return f"{cover},{dyn}"


def build_segments():
    os.makedirs(WORK, exist_ok=True)
    paths = []
    for i, (f, start, length, zdir) in enumerate(BEATS):
        src = os.path.join(SRC, f)
        if not os.path.exists(src):
            print(f"MISSING SOURCE: {src}", file=sys.stderr)
            sys.exit(1)
        dst = os.path.join(WORK, f"seg_{i:02d}.mp4")
        if os.path.exists(dst) and os.path.getsize(dst) > 10000:
            paths.append(dst)
            print(f"  seg {i:02d}  cached")
            continue
        base, bias = REFRAME.get(i, (1.0, 0.0))
        vf = f"{zoom_filter(zdir, length, base, bias)},setsar=1,format=yuv420p"
        run(["ffmpeg", "-v", "error", "-ss", f"{start}", "-t", f"{length}",
             "-i", src, "-an", "-vf", vf,
             "-c:v", "libx264", "-preset", "medium", "-crf", "16",
             "-pix_fmt", "yuv420p", "-y", dst])
        actual = probe_duration(dst)
        if abs(actual - length) > 0.08:
            print(f"  seg {i:02d} DURATION MISMATCH: wanted {length:.2f}s, "
                  f"got {actual:.2f}s", file=sys.stderr)
            sys.exit(1)
        paths.append(dst)
        print(f"  seg {i:02d}  {actual:.2f}s  {zdir:4s}  {f[:46]}")
    return paths


def build_endcard():
    """End card built over a softly blurred, darkened pool frame."""
    still = os.path.join(WORK, "endcard_bg.png")
    run(["ffmpeg", "-v", "error", "-ss", "4.2", "-i",
         os.path.join(SRC, "06dea483-DJI_20261217_143707_391_video.mov"),
         "-frames:v", "1",
         "-vf", (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                 "gblur=sigma=28,eq=brightness=-0.22:saturation=0.85"),
         "-y", still])

    lines = [
        (FONT_BLACK, 86, "TODD GOFORTH", 0.330, "#FFFFFF"),
        (FONT_MED, 34, "DRE #02082732", 0.400, "#E8E2D6"),
        (FONT_BOLD, 44, "1183 Blue Lake Way", 0.492, "#FFFFFF"),
        (FONT_MED, 36, "Concord, CA 94521", 0.545, "#E8E2D6"),
        (FONT_SEMI, 33, "3 BD  |  3 BA  |  2,313 SQ FT  |  POOL", 0.615, "#FFFFFF"),
        (FONT_MED, 31, "10,454 SQ FT LOT", 0.658, "#E8E2D6"),
        (FONT_BLACK, 62, "$1,099,000", 0.730, "#FFFFFF"),
        (FONT_BOLD, 38, "DM FOR A PRIVATE TOUR", 0.830, "#F2C94C"),
    ]
    draws = []
    for font, size, text, ypct, color in lines:
        draws.append(
            f"drawtext=fontfile='{font}':text='{esc(text)}':fontsize={size}:"
            f"fontcolor={color}:x='(w-text_w)/2':y={int(H*ypct)}:"
            f"alpha='min(1,max(0,(t-0.15)*3))'"
        )
    # thin rule above the price
    draws.append(
        f"drawbox=x={W//2-120}:y={int(H*0.705)}:w=240:h=2:color=#F2C94C@0.8:t=fill"
    )
    vf = ",".join(draws) + f",fps={FPS},format=yuv420p,setsar=1"
    dst = os.path.join(WORK, "seg_end.mp4")
    run(["ffmpeg", "-v", "error", "-loop", "1", "-t", f"{ENDCARD_LEN}", "-i", still,
         "-vf", vf, "-c:v", "libx264", "-preset", "medium", "-crf", "16",
         "-pix_fmt", "yuv420p", "-y", dst])
    print(f"  endcard  {ENDCARD_LEN:.2f}s")
    return dst


def add_title(seg0):
    """Animated listing text over the opening exterior shot."""
    L = BEATS[0][2]
    lines = [
        (FONT_BLACK, 96, "JUST LISTED", 0.080, "#FFFFFF", 0.15),
        (FONT_BOLD, 46, "1183 Blue Lake Way", 0.175, "#FFFFFF", 0.42),
        (FONT_MED, 36, "Concord, CA 94521", 0.228, "#EFEAE0", 0.52),
        (FONT_SEMI, 33, "3 BD  |  3 BA  |  2,313 SQ FT  |  POOL", 0.295, "#FFFFFF", 0.78),
        (FONT_BLACK, 60, "$1,099,000", 0.350, "#F2C94C", 0.95),
    ]
    draws = [
        # scrim so type stays legible over sky
        f"drawbox=x=0:y=0:w={W}:h={int(H*0.46)}:color=black@0.30:t=fill",
    ]
    fo_start, fo_end = L - 0.45, L - 0.20   # fade the type out before the cut
    for font, size, text, ypct, color, delay in lines:
        draws.append(
            f"drawtext=fontfile='{font}':text='{esc(text)}':fontsize={size}:"
            f"fontcolor={color}:x='(w-text_w)/2':"
            f"y='{int(H*ypct)}+(1-min(1,max(0,(t-{delay})*6)))*34':"
            f"alpha='min(min(1,max(0,(t-{delay})*6)),"
            f"min(1,max(0,({fo_end}-t)/({fo_end}-{fo_start}))))'"
        )
    draws.append(
        f"drawbox=x={W//2-110}:y={int(H*0.272)}:w=220:h=2:color=#F2C94C@0.9:t=fill:"
        f"enable='between(t,0.70,{fo_start})'"
    )
    vf = ",".join(draws) + f",fps={FPS},format=yuv420p,setsar=1"
    dst = os.path.join(WORK, "seg_00_titled.mp4")
    run(["ffmpeg", "-v", "error", "-i", seg0, "-vf", vf,
         "-c:v", "libx264", "-preset", "medium", "-crf", "16",
         "-pix_fmt", "yuv420p", "-y", dst])
    print("  title overlay applied")
    return dst


def xfade_chain(paths, lengths):
    inputs = []
    for p in paths:
        inputs += ["-i", p]
    parts = []
    cur = "0:v"
    offset = 0.0
    for i in range(1, len(paths)):
        tr = TRANSITIONS[(i - 1) % len(TRANSITIONS)]
        offset += lengths[i - 1] - XF
        lbl = f"x{i}"
        parts.append(f"[{cur}][{i}:v]xfade=transition={tr}:duration={XF}:"
                     f"offset={offset:.4f}[{lbl}]")
        cur = lbl
    fc = ";".join(parts)
    total = sum(lengths) - XF * (len(paths) - 1)
    # gentle polish: slight contrast/saturation lift for a punchy social look
    fc += f";[{cur}]eq=contrast=1.06:saturation=1.10:brightness=0.012,"
    fc += f"unsharp=5:5:0.5:5:5:0.0,format=yuv420p[vout]"
    cmd = (["ffmpeg", "-v", "error"] + inputs +
           ["-filter_complex", fc, "-map", "[vout]",
            "-c:v", "libx264", "-preset", "slow", "-crf", "19",
            "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.1",
            "-movflags", "+faststart", "-r", str(FPS), "-y", OUT])
    run(cmd)
    return total


def main():
    if "--clean" in sys.argv and os.path.isdir(WORK):
        shutil.rmtree(WORK)
    os.makedirs(WORK, exist_ok=True)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)

    print("Rendering segments...")
    segs = build_segments()
    segs[0] = add_title(segs[0])
    end = build_endcard()

    paths = segs + [end]
    lengths = [b[2] for b in BEATS] + [ENDCARD_LEN]

    print("Chaining transitions...")
    total = xfade_chain(paths, lengths)
    print(f"\nDone -> {OUT}  (~{total:.1f}s)")


if __name__ == "__main__":
    main()

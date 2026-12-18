#!/usr/bin/env python3
"""1183 Blue Lake Way - Instagram Reel, v2.

Beat-grid edit (120 BPM), motion-blurred eased whip transitions, zoom-through
into the house, consistent grade, animated room labels, living end card.

Everything is computed in frames at 30 fps so cuts land exactly on the grid.
"""
import os, sys, subprocess, shutil

SRC = "/home/user/sffd/reel_assets/clips"
WORK = "/tmp/claude-0/s/301634614482/scratchpad/work_v2"
OUT = "/home/user/sffd/reel_assets/1183_Blue_Lake_Way_Reel_v2.mp4"

F = "/usr/share/fonts/opentype/inter/"
FONT_BLACK = F + "InterDisplay-Black.otf"
FONT_XBOLD = F + "InterDisplay-ExtraBold.otf"
FONT_BOLD = F + "InterDisplay-Bold.otf"
FONT_SEMI = F + "InterDisplay-SemiBold.otf"
FONT_MED = F + "InterDisplay-Medium.otf"

W, H, FPS = 1080, 1920, 30
BPM = 120
BEAT = int(FPS * 60 / BPM)          # 15 frames per beat
GOLD = "#E9C46A"

PUSH = 0.05                          # gentle 5% push so camera motion leads
SUPERSAMPLE = 16                     # temporal supersampling for motion blur

# Transition durations in frames (even, so each side gets half)
TR = {"cut": 0, "whipL": 8, "whipR": 8, "whipU": 8, "zoom": 10, "dissolve": 16}

# Footage grade: clean bright whites, a touch of warmth, gentle S-curve.
GRADE = ("colortemperature=temperature=5900:mix=0.35:pl=0.6,"
         "eq=contrast=1.06:brightness=0.02:saturation=1.12:gamma=1.06,"
         "curves=m='0/0 0.25/0.235 0.75/0.775 1/1',"
         "vignette=angle=0.42:mode=forward")

# (file, src_start_s, beats, push_dir, transition_out, label)
BEATS = [
    ("1793ab24-DJI_20261217_143015_822_video.mov",  8.00, 6, "in",  "whipL", None),   # front + TITLE
    ("7363b31f-IMG_6396.mov",                       1.40, 2, "out", "cut",   None),   # front angle 2
    ("7b867f0e-DJI_20261217_145604_638_video.mov",  0.30, 2, "in",  "cut",   None),   # driveway
    ("00551d68-DJI_20261217_143101_105_video.mov",  7.80, 3, "in",  "zoom",  None),   # front doors
    ("c80ea10d-DJI_20261217_145859_880_video.mov",  0.90, 3, "out", "cut",   "STEP INSIDE"),
    ("05974072-DJI_20261217_143152_297_video.mov", 11.00, 2, "in",  "cut",   None),   # entry -> living
    ("14ce4649-DJI_20261217_145213_163_video.mov",  0.30, 2, "out", "cut",   None),   # living seating
    ("fa13e7aa-DJI_20261217_145400_911_video.mov",  2.20, 2, "in",  "cut",   None),   # living -> dining
    ("97030832-DJI_20261217_145335_185_video.mov",  2.80, 3, "out", "whipR", None),   # dining
    ("1ccca66d-DJI_20261217_145043_330_video.mov",  0.80, 3, "in",  "cut",   "THE KITCHEN"),
    ("ae35e4a4-DJI_20261217_145438_860_video.mov",  1.30, 2, "out", "cut",   None),   # ovens
    ("442da9a5-DJI_20261217_145454_371_video.mov",  1.10, 2, "in",  "cut",   None),   # sink + window
    ("eaee6736-DJI_20261217_145520_712_video.mov",  0.50, 2, "out", "cut",   None),   # cooktop -> fireplace
    ("591de69d-DJI_20261217_145115_623_video.mov",  0.40, 2, "in",  "cut",   None),   # fireplace
    ("e8d2ab92-DJI_20261217_145150_918_video.mov",  0.60, 2, "out", "whipL", None),   # wine bar
    ("172380c7-DJI_20261217_145130_970_video.mov",  0.40, 4, "in",  "cut",   "PRIMARY SUITE"),
    ("be5cfdcf-DJI_20261217_143422_689_video.mov",  1.00, 2, "out", "cut",   None),   # primary bath
    ("7efcc559-DJI_20261217_145256_215_video.mov",  1.60, 2, "in",  "cut",   "3 FULL BATHS"),
    ("6d81a3bc-DJI_20261217_145232_814_video.mov",  1.20, 2, "out", "whipR", None),   # bath 3
    ("4ea9be44-DJI_20261217_143517_815_video.mov",  0.50, 2, "in",  "cut",   None),           # deck
    ("65caac69-DJI_20261217_143640_179_video.mov",  0.50, 3, "out", "cut",   "PRIVATE POOL"),
    ("06dea483-DJI_20261217_143707_391_video.mov",  2.80, 6, "in",  "cut",   None),   # pool glide (hero)
    ("2f77788a-DJI_20261217_143559_861_video.mov",  1.00, 2, "out", "dissolve", None),  # citrus
    ("ENDCARD",                                     6.50, 8, "in",  None,    None),
]
ENDCARD_SRC = "06dea483-DJI_20261217_143707_391_video.mov"

# Opening reframe: lose most of the foreground asphalt
REFRAME = {0: (1.28, -0.10), 1: (1.16, -0.07)}


# ---------------------------------------------------------------- helpers
def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        print("FAILED:", " ".join(cmd[:10]), "...", file=sys.stderr)
        print(p.stderr[-2500:], file=sys.stderr)
        sys.exit(1)
    return p


def probe(path, what="format=duration"):
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", what,
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    return p.stdout.strip()


def nframes(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams",
                        "v:0", "-show_entries", "stream=nb_read_frames", "-of",
                        "csv=p=0", path], capture_output=True, text=True)
    return int(p.stdout.strip())


def esc(t):
    return t.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\u2019").replace("%", "\\%")


def track(t, sp="\u2009"):
    """Fake letter-spacing with thin spaces (drawtext has no tracking)."""
    return sp.join(list(t)).replace(sp + " " + sp, "\u2002")


def enc(dst, extra=None):
    return (extra or []) + ["-c:v", "libx264", "-preset", "medium", "-crf", "14",
                            "-pix_fmt", "yuv420p", "-an", "-y", dst]


EASE = "if(lt(P,0.5),4*P*P*P,1-pow(-2*P+2,3)/2)"   # easeInOutCubic


# ---------------------------------------------------------------- footage
def push_chain(direction, total_frames, base=1.0, bias=0.0):
    T = total_frames / FPS
    p = f"min(1,t/{T:.4f})"
    if direction == "in":
        wexpr = f"{W}*({base}+{PUSH}*{p})"
    else:
        wexpr = f"{W}*({base}+{PUSH}*(1-{p}))"
    return (f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
            f"scale=w='trunc(({wexpr})/2)*2':h=-2:eval=frame:flags=bicubic,"
            f"crop={W}:{H}:x='(in_w-out_w)/2':"
            f"y='max(0,min(in_h-out_h,(in_h-out_h)/2+({bias})*in_h))'")


def render_extended(i, src, start_s, h_in, h_out, n, direction):
    """Render beat i with handles on both sides for transitions."""
    total = h_in + n + h_out
    ss = start_s - h_in / FPS
    dur = float(probe(src))
    need_end = ss + total / FPS + 0.05
    if ss < 0:
        ss = 0.0
    if need_end > dur:
        ss = max(0.0, dur - total / FPS - 0.08)
    base, bias = REFRAME.get(i, (1.0, 0.0))
    vf = f"{push_chain(direction, total, base, bias)},{GRADE},setsar=1,format=yuv420p"
    dst = os.path.join(WORK, f"ext_{i:02d}.mp4")
    if os.path.exists(dst) and nframes(dst) == total:
        return dst
    run(["ffmpeg", "-v", "error", "-ss", f"{ss:.4f}", "-i", src, "-an", "-vf", vf,
         "-frames:v", str(total), "-r", str(FPS)] + enc(dst))
    got = nframes(dst)
    if got != total:
        print(f"  ext {i:02d}: frame count {got} != {total}", file=sys.stderr)
        sys.exit(1)
    return dst


def cut_piece(src, a, b, dst):
    """Frames [a, b) of src."""
    run(["ffmpeg", "-v", "error", "-i", src, "-vf",
         f"trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS"] + enc(dst))
    return dst


# ---------------------------------------------------------------- transitions
def whip(a_clip, b_clip, d, direction, dst):
    """Eased whip pan with real motion blur.

    The outgoing and incoming shots are laid side by side, a camera window
    sweeps across them on an easeInOutCubic curve at 8x frame rate, and the
    sub-frames are averaged back to 30 fps, which smears the move exactly as a
    fast physical pan would.
    """
    S = SUPERSAMPLE
    T = d / FPS
    P = f"min(1,max(0,t/{T:.5f}))"
    ease = EASE.replace("P", "(" + P + ")")
    if direction in ("whipL", "whipR"):
        stack = "hstack=inputs=2"
        if direction == "whipL":       # new shot arrives from the right
            order, crop = "[a][b]", f"crop={W}:{H}:x='{W}*({ease})':y=0"
        else:                          # new shot arrives from the left
            order, crop = "[b][a]", f"crop={W}:{H}:x='{W}*(1-({ease}))':y=0"
    else:                              # whipU: new shot arrives from below
        stack = "vstack=inputs=2"
        order, crop = "[a][b]", f"crop={W}:{H}:x=0:y='{H}*({ease})'"
    fc = (f"[0:v]fps={FPS*S},setpts=N/({FPS*S}*TB)[a];"
          f"[1:v]fps={FPS*S},setpts=N/({FPS*S}*TB)[b];"
          f"{order}{stack},{crop},tmix=frames={S},"
          f"select='not(mod(n+1\\,{S}))',setpts=N/({FPS}*TB),fps={FPS}[v]")
    run(["ffmpeg", "-v", "error", "-i", a_clip, "-i", b_clip,
         "-filter_complex", fc, "-map", "[v]", "-frames:v", str(d)] + enc(dst))
    return dst


def zoom_through(a_clip, b_clip, d, dst):
    """Punch through: outgoing shot accelerates into a zoom, incoming shot
    lands from oversize and settles, with supersampled motion blur."""
    S = SUPERSAMPLE
    h = d // 2
    T = h / FPS
    pa = f"min(1,t/{T:.5f})"
    za = f"1+0.9*pow({pa},3)"                 # ease-in, ends at 1.9x
    zb = f"1+0.9*pow(1-min(1,t/{T:.5f}),3)"   # starts 1.9x, ease-out to 1x
    def chain(z):
        return (f"fps={FPS*S},setpts=N/({FPS*S}*TB),"
                f"scale=w='trunc({W}*({z})/2)*2':h=-2:eval=frame,"
                f"crop={W}:{H}")
    fc = (f"[0:v]trim=start_frame={h}:end_frame={d},setpts=PTS-STARTPTS,{chain(za)}[a];"
          f"[1:v]trim=start_frame=0:end_frame={h},setpts=PTS-STARTPTS,{chain(zb)}[b];"
          f"[a][b]concat=n=2:v=1:a=0,tmix=frames={S},"
          f"select='not(mod(n+1\\,{S}))',setpts=N/({FPS}*TB),fps={FPS}[v]")
    # a_clip/b_clip are each d frames (both handles); use A's 2nd half? No:
    # A tail = frames [0,d) where cut is at h; for a zoom we show A up to the
    # cut and B after it, so use A[0:h] and B[h:d].
    fc = (f"[0:v]trim=start_frame=0:end_frame={h},setpts=PTS-STARTPTS,{chain(za)}[a];"
          f"[1:v]trim=start_frame={h}:end_frame={d},setpts=PTS-STARTPTS,{chain(zb)}[b];"
          f"[a][b]concat=n=2:v=1:a=0,tmix=frames={S},"
          f"select='not(mod(n+1\\,{S}))',setpts=N/({FPS}*TB),fps={FPS}[v]")
    run(["ffmpeg", "-v", "error", "-i", a_clip, "-i", b_clip,
         "-filter_complex", fc, "-map", "[v]", "-frames:v", str(d)] + enc(dst))
    return dst


def dissolve(a_clip, b_clip, d, dst):
    T = d / FPS
    fc = (f"[0:v][1:v]xfade=transition=fade:duration={T:.5f}:offset=0,"
          f"fps={FPS}[v]")
    run(["ffmpeg", "-v", "error", "-i", a_clip, "-i", b_clip,
         "-filter_complex", fc, "-map", "[v]", "-frames:v", str(d)] + enc(dst))
    return dst


# ---------------------------------------------------------------- graphics
def title_overlay(src, n_frames, dst):
    L = n_frames / FPS
    fo0, fo1 = L - 0.55, L - 0.30
    out = f"min(1,max(0,({fo1:.3f}-t)/({fo1-fo0:.3f})))"
    def ain(d):
        return f"min(1,max(0,(t-{d})*5))"
    draws = [f"drawbox=x=0:y=0:w={W}:h=640:color=black@0.36:t=fill"]
    steps = 16
    for k in range(steps):
        a = 0.36 * (1 - (k + 1) / (steps + 1))
        draws.append(f"drawbox=x=0:y={640 + k*24}:w={W}:h=24:color=black@{a:.3f}:t=fill")
    lines = [
        # font, size, text, y, color, delay, rise
        (FONT_SEMI, 30, track("FOR SALE  ·  CONCORD, CA"), 250, GOLD, 0.10, 24),
        (FONT_BLACK, 112, "JUST LISTED", 296, "#FFFFFF", 0.22, 40),
        (FONT_BOLD, 48, "1183 Blue Lake Way", 456, "#FFFFFF", 0.55, 28),
        (FONT_MED, 34, "Concord, CA 94521", 518, "#ECE6DA", 0.65, 28),
        (FONT_SEMI, 32, "3 BD   |   3 BA   |   2,313 SQ FT   |   POOL", 612, "#FFFFFF", 0.95, 24),
        (FONT_BLACK, 74, "$1,099,000", 670, GOLD, 1.15, 30),
    ]
    for font, size, text, y, color, d, rise in lines:
        a = f"min({ain(d)},{out})"
        draws.append(
            f"drawtext=fontfile='{font}':text='{esc(text)}':fontsize={size}:"
            f"fontcolor={color}:x='(w-text_w)/2':"
            f"y='{y}+(1-pow({ain(d)},0.5))*{rise}':alpha='{a}':"
            f"shadowcolor=black@0.35:shadowx=0:shadowy=3")
    # gold rule that draws outward from centre
    grow = f"min(1,max(0,(t-0.80)*4))"
    draws.append(
        f"drawbox=x='{W//2}-130*{grow}':y=580:w='max(1,260*{grow})':h=3:"
        f"color={GOLD}@0.95:t=fill:enable='between(t,0.80,{fo0:.3f})'")
    vf = ",".join(draws) + ",format=yuv420p"
    run(["ffmpeg", "-v", "error", "-i", src, "-vf", vf] + enc(dst))
    return dst


def render_endcard(n, h_in):
    """End card over the moving pool, blurred and darkened, text staggered in."""
    total = h_in + n
    src = os.path.join(SRC, ENDCARD_SRC)
    ss = BEATS[-1][1] - h_in / FPS
    T = total / FPS
    bg = (f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
          f"scale=w='trunc({W}*(1.06+0.05*min(1,t/{T:.3f}))/2)*2':h=-2:eval=frame,"
          f"crop={W}:{H},{GRADE},gblur=sigma=26,"
          f"eq=brightness=-0.20:saturation=0.9")
    t0 = h_in / FPS + 0.10            # text starts after the dissolve settles
    def ain(d):
        return f"min(1,max(0,(t-{t0 + d:.3f})*4))"
    lines = [
        (FONT_SEMI, 30, track("PRESENTED BY"), 560, GOLD, 0.00, 20),
        (FONT_BLACK, 96, "TODD GOFORTH", 606, "#FFFFFF", 0.10, 30),
        (FONT_BOLD, 36, track("STRATEGY IN REAL ESTATE"), 722, "#FFFFFF", 0.25, 20),
        (FONT_MED, 32, "DRE #02082732", 776, "#ECE6DA", 0.32, 20),
        (FONT_BOLD, 50, "1183 Blue Lake Way", 880, "#FFFFFF", 0.55, 24),
        (FONT_MED, 36, "Concord, CA 94521", 944, "#ECE6DA", 0.65, 24),
        (FONT_SEMI, 32, "3 BD   |   3 BA   |   2,313 SQ FT   |   POOL", 1032, "#FFFFFF", 0.85, 20),
        (FONT_MED, 31, "10,454 SQ FT LOT", 1082, "#ECE6DA", 0.95, 20),
        (FONT_BLACK, 84, "$1,099,000", 1184, "#FFFFFF", 1.20, 28),
        (FONT_BOLD, 38, track("DM FOR A PRIVATE TOUR"), 1370, GOLD, 1.60, 20),
    ]
    draws = []
    for font, size, text, y, color, d, rise in lines:
        draws.append(
            f"drawtext=fontfile='{font}':text='{esc(text)}':fontsize={size}:"
            f"fontcolor={color}:x='(w-text_w)/2':"
            f"y='{y}+(1-pow({ain(d)},0.5))*{rise}':alpha='{ain(d)}':"
            f"shadowcolor=black@0.4:shadowx=0:shadowy=3")
    g1 = f"min(1,max(0,(t-{t0+0.40:.3f})*4))"
    g2 = f"min(1,max(0,(t-{t0+1.05:.3f})*4))"
    draws.append(f"drawbox=x='{W//2}-90*{g1}':y=836:w='max(1,180*{g1})':h=3:"
                 f"color={GOLD}@0.9:t=fill:enable='gte(t,{t0+0.40:.3f})'")
    draws.append(f"drawbox=x='{W//2}-90*{g2}':y=1150:w='max(1,180*{g2})':h=3:"
                 f"color={GOLD}@0.9:t=fill:enable='gte(t,{t0+1.05:.3f})'")
    vf = bg + "," + ",".join(draws) + ",setsar=1,format=yuv420p"
    dst = os.path.join(WORK, f"ext_{len(BEATS)-1:02d}.mp4")
    if os.path.exists(dst) and nframes(dst) == total:
        return dst
    run(["ffmpeg", "-v", "error", "-ss", f"{ss:.4f}", "-i", src, "-an", "-vf", vf,
         "-frames:v", str(total), "-r", str(FPS)] + enc(dst))
    return dst


def label_filters(labels):
    """Lower-third room labels on the final timeline.

    Sits above Instagram's caption/button zone. Each label sits on a dark caption
    box so it reads over white walls and tile; box and text fade together.
    """
    out = []
    x0, y0 = 84, 1318
    for text, t_in, t_out, c_in, c_out in labels:
        a_in = f"min(1,max(0,(t-{t_in:.3f})*5))"
        a_out = f"min(1,max(0,({t_out:.3f}-t)*5))"
        a = f"min({a_in},{a_out})"
        slide = f"(1-pow({a_in},0.4))*-36"
        grow = f"min(1,max(0,(t-{t_in:.3f})*6))"
        out.append(f"drawbox=x='{x0}-20+{slide}':y={y0 - 2}:w='max(1,90*{grow})':h=6:color={GOLD}@0.95:t=fill:"
                   f"enable='between(t,{t_in:.3f},{t_out - 0.12:.3f})'")
        out.append(f"drawtext=fontfile='{FONT_XBOLD}':text='{esc(track(text))}':fontsize=50:"
                   f"fontcolor=#FFFFFF:x='{x0}+{slide}':y={y0 + 24}:alpha='{a}':"
                   f"box=1:boxcolor=black@0.62:boxborderw=20:"
                   f"enable='between(t,{t_in:.3f},{t_out:.3f})'")
    return out


# ---------------------------------------------------------------- build
def main():
    if "--clean" in sys.argv and os.path.isdir(WORK):
        shutil.rmtree(WORK)
    os.makedirs(WORK, exist_ok=True)

    n = [b[2] * BEAT for b in BEATS]
    tr = [TR[b[4]] if b[4] else 0 for b in BEATS]           # transition after beat i
    h_out = [t // 2 for t in tr]
    h_in = [0] + h_out[:-1]

    print(f"Timeline: {sum(n)} frames = {sum(n)/FPS:.2f}s on a {BPM} BPM grid")

    # 1) extended renders
    ext = []
    for i, b in enumerate(BEATS):
        if b[0] == "ENDCARD":
            ext.append(render_endcard(n[i], h_in[i]))
            print(f"  ext {i:02d}  endcard")
            continue
        ext.append(render_extended(i, os.path.join(SRC, b[0]), b[1],
                                   h_in[i], h_out[i], n[i], b[3]))
        print(f"  ext {i:02d}  {n[i]/FPS:.2f}s  {b[4] or '':8s} {b[0][:40]}")

    # 2) title on the opening shot (before it is split)
    ext[0] = title_overlay(ext[0], h_in[0] + n[0] + h_out[0],
                           os.path.join(WORK, "ext_00_title.mp4"))

    # 3) bodies and transitions
    pieces = []
    labels = []
    t_global = 0
    for i, b in enumerate(BEATS):
        body_a = 2 * h_in[i]
        body_b = h_in[i] + n[i] - h_out[i]
        body = cut_piece(ext[i], body_a, body_b, os.path.join(WORK, f"body_{i:02d}.mp4"))
        pieces.append(body)
        if b[5]:
            t_in = (t_global + h_in[i] + 4) / FPS
            t_out = (t_global + n[i] - h_out[i] - 2) / FPS
            c_in = (t_global + 0.5) / FPS
            c_out = (t_global + n[i] - 0.5) / FPS
            labels.append((b[5], t_in, t_out, c_in, c_out))
        t_global += n[i]
        if tr[i]:
            d = tr[i]
            a_tail = cut_piece(ext[i], h_in[i] + n[i] - h_out[i], h_in[i] + n[i] + h_out[i],
                               os.path.join(WORK, f"atail_{i:02d}.mp4"))
            b_head = cut_piece(ext[i + 1], 0, 2 * h_in[i + 1],
                               os.path.join(WORK, f"bhead_{i+1:02d}.mp4"))
            dst = os.path.join(WORK, f"tr_{i:02d}.mp4")
            kind = b[4]
            if kind.startswith("whip"):
                whip(a_tail, b_head, d, kind, dst)
            elif kind == "zoom":
                zoom_through(a_tail, b_head, d, dst)
            else:
                dissolve(a_tail, b_head, d, dst)
            got = nframes(dst)
            if got != d:
                print(f"  transition {i}: {got} frames != {d}", file=sys.stderr)
                sys.exit(1)
            pieces.append(dst)
            print(f"  tr  {i:02d}  {kind}")

    # 4) concat, labels, polish, silent audio track
    lst = os.path.join(WORK, "list.txt")
    with open(lst, "w") as fh:
        for p in pieces:
            fh.write(f"file '{p}'\n")
    total = sum(n)
    vf = ",".join(label_filters(labels)) + \
        ",unsharp=5:5:0.35:5:5:0,format=yuv420p"
    run(["ffmpeg", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst,
         "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
         "-vf", vf, "-map", "0:v", "-map", "1:a", "-frames:v", str(total),
         "-shortest", "-c:v", "libx264", "-preset", "slow", "-crf", "17",
         "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.2",
         "-c:a", "aac", "-b:a", "128k", "-r", str(FPS),
         "-movflags", "+faststart", "-y", OUT])
    got = nframes(OUT)
    print(f"\nDone -> {OUT}\n  {got} frames = {got/FPS:.2f}s (expected {total})")
    print("  labels:", [(l[0], round(l[1], 2)) for l in labels])


if __name__ == "__main__":
    main()

"""Experimental scene-only contours. Input is an upright, reviewed photo frame."""
import numpy as np
from PIL import Image, ImageFilter


def circle_votes(gray):
    """Vote along both gradient normals for possible centers of large circles."""
    height, width = gray.shape
    gy, gx = np.gradient(gray)
    magnitude = np.hypot(gx, gy)
    y, x = np.nonzero(magnitude > max(3, np.percentile(magnitude, 75)))
    if not len(x):
        return []
    dx = gx[y, x] / magnitude[y, x]
    dy = gy[y, x] / magnitude[y, x]
    size = min(height, width)
    candidates = []
    for radius in range(round(.17*size), round(.47*size), 2):
        cx = np.rint(np.concatenate([x+radius*dx, x-radius*dx])).astype(int)
        cy = np.rint(np.concatenate([y+radius*dy, y-radius*dy])).astype(int)
        inside = (cx>=radius) & (cx<width-radius) & (cy>=radius) & (cy<height-radius)
        votes = np.bincount(cy[inside]*width+cx[inside], minlength=height*width)
        votes = votes.reshape(height, width)
        # Accumulate a small neighborhood around each candidate.
        sums = np.pad(votes, 2).cumsum(0).cumsum(1)
        counts = sums[4:,4:] - sums[4:,:-4] - sums[:-4,4:] + sums[:-4,:-4]
        j, i = np.unravel_index(counts.argmax(), counts.shape)
        candidates.append((int(counts[j,i]), float(i)+.5, float(j)+.5, radius))
    return sorted(candidates, reverse=True)


def arc_fit(gray, candidate):
    _, cx, cy, radius = candidate
    gy, gx = np.gradient(gray)
    angles = np.deg2rad(np.arange(0, 360, 2))
    dx, dy = np.cos(angles), np.sin(angles)
    for reach in (4, 3, 2):
        radii = radius + np.arange(-reach, reach+1)[:, None]
        x = np.rint(cx + radii*dx).astype(int).clip(0, gray.shape[1]-1)
        y = np.rint(cy + radii*dy).astype(int).clip(0, gray.shape[0]-1)
        normal = np.abs(gx[y,x]*dx + gy[y,x]*dy)
        tangent = np.abs(gy[y,x]*dx - gx[y,x]*dy)
        strength = normal - 2*tangent
        best = np.argmax(strength, axis=0)
        hits = strength[best, np.arange(len(angles))] > 4
        if hits.mean() < .4:
            return None
        xx = cx + radii[best[hits],0]*dx[hits]
        yy = cy + radii[best[hits],0]*dy[hits]
        matrix = np.column_stack((2*xx, 2*yy, np.ones_like(xx)))
        cx, cy, constant = np.linalg.lstsq(matrix, xx**2+yy**2, rcond=None)[0]
        radius = np.sqrt(constant+cx**2+cy**2)
    return cx, cy, radius, hits


def stair_edges(image, arc, radius):
    """Continue an open rim only when both jambs, landing and flared sides agree."""
    gray = np.asarray(image.convert("L"), dtype=float)
    height, width = gray.shape
    left, right = arc[[0, -1], 0]
    start = arc[0, 1]
    depth = height - 1 - start
    if not .65 * radius < depth < 2 * radius:
        return arc
    delta = max(1, round(.015 * radius))
    if left < radius + delta or right + radius + delta >= width:
        return arc

    # Look for a horizontal landing supported on both sides of the opening.
    rows = np.arange(round(start + .18 * radius), round(start + .45 * radius))
    offsets = np.arange(round(.06 * radius), round(.32 * radius))
    sides = []
    for edge, sign in [(left, -1), (right, 1)]:
        cols = round(edge) + sign * offsets
        contrast = gray[rows[:, None]+delta, cols] - gray[rows[:, None]-delta, cols]
        sides.append(np.median(abs(contrast), axis=1))
    common = np.minimum(*sides)
    if common.max() < 15:
        return arc
    landing = rows[common.argmax()]

    # Score outward-sloping edges together so the better lit side cannot
    # compensate for an unsupported line on the other side.
    def support(x, y):
        x = np.rint(x).astype(int)
        d = gray[y, x+delta] - gray[y, x-delta]
        return np.mean(abs(d).clip(0, 60), axis=-1)

    jamb = np.arange(round(start), landing)
    edges = []
    reach = round(.04 * radius)
    for edge in (left, right):
        cols = round(edge) + np.arange(-reach, reach+1)
        scores = support(cols[:, None], jamb)
        if scores.max() < 10:
            return arc
        edges.append(cols[scores.argmax()])
    left, right = edges
    y = np.linspace(landing, height-1, min(128, height-landing)).round().astype(int)
    widths, slopes = np.meshgrid(np.arange(.25, .56, .01), np.arange(.15, .51, .02))
    spread = widths[..., None] * radius + slopes[..., None] * (y - landing)
    if spread.max() + delta >= min(left, width-1-right):
        return arc
    a, b = support(left-spread, y), support(right+spread, y)
    paired = np.minimum(a.max(axis=1), b.max(axis=1))
    if paired.max() < 22:
        return arc
    slope = paired.argmax()
    left_run = spread[slope, a[slope].argmax()]
    right_run = spread[slope, b[slope].argmax()]
    if abs(left_run[0] - right_run[0]) > .1 * radius:
        return arc

    def side(edge, sign, best):
        return [[edge, landing], [edge+sign*best[0], landing],
                [edge+sign*best[-1], height-1]]
    return np.vstack((side(left, -1, left_run)[::-1], arc, side(right, 1, right_run)))


def doorway(image):
    scale = min(1, 320/max(image.size))
    thumbnail = image.convert("L").resize(tuple(max(2, round(v*scale)) for v in image.size))
    gray = np.asarray(thumbnail.filter(ImageFilter.GaussianBlur(.8)), dtype=float)
    fits = []
    for candidate in circle_votes(gray)[:5]:
        fit = arc_fit(gray, candidate)
        if fit is not None:
            fits.append(fit)
    # An open arch needs evidence around its sides and top, plus a gap below.
    arc = np.abs(np.arange(0, 360, 2) - 90) > 30
    rings = [(x, y, r, hits[arc].mean(), hits[~arc].mean()) for x, y, r, hits in fits
             if hits[arc].mean() >= .80 and hits[~arc].mean() <= .18]
    for x, y, r, support, gap in sorted(rings, key=lambda ring: ring[2]):
        if not any(other > r*1.06 and np.hypot(x-u, y-v) < r*.10 for u,v,other,_,_ in rings):
            continue
        # A uniform center cannot establish that there is a view through the arch.
        yy, xx = np.indices(gray.shape)
        core = gray[np.hypot(xx-x, yy-y) < .7*r]
        if core.std() < 12:
            continue
        angles = np.deg2rad(np.arange(120,421))
        path = np.column_stack((x+r*np.cos(angles), y+r*np.sin(angles))) / scale
        path = stair_edges(image, path, r/scale)
        return dict(status="candidate", kind="arch", path=path.round(2).tolist(),
                    radius=r/scale, support=support, gap_support=gap)
    return dict(status="withheld", reason="no_supported_arch")


def layer_profile(image):
    """Track a transition toward a more colorful, softer layer at the lower edge."""
    small = image.resize((192, 144), Image.Resampling.BOX)
    rgb = np.asarray(small, dtype=float)
    chroma = np.ptp(rgb, axis=2)
    gray = np.asarray(small.convert("L"), dtype=float)
    detail = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1]))
    # Median pooling keeps isolated strokes from determining the boundary.
    bands = np.median(chroma.reshape(144, 32, 6), axis=2)
    cumulative = np.vstack((np.zeros(32), np.cumsum(bands, axis=0)))
    rows = np.arange(72, 126)
    signal = (cumulative[rows+9] - 2*cumulative[rows] + cumulative[rows-9]) / 9
    middle = np.median(signal, axis=1).argmax()
    line = rows[middle]
    top = detail[line-18:line-4].mean()
    bottom = detail[line+5:line+18].mean()
    return signal, middle, float(np.median(signal[middle])), float(bottom/max(top, .1))


def foreground(image):
    signal, middle, rise, ratio = layer_profile(image)
    quarters = np.median(signal[middle].reshape(4, 8), axis=1)
    if rise < 15 or ratio > .85 or min(quarters) < 5:
        return dict(status="withheld", reason="no_continuous_lower_band")

    # Maximize the local chroma transition with a smoothness cost. No guide
    # coordinates enter either the path search or the decision to show it.
    rows = np.arange(max(0, middle-7), min(len(signal), middle+8))
    evidence = signal[rows].clip(0, 2*rise) / rise
    cost = (rows[:, None] - rows[None, :])**2 * .12
    best = evidence[:, 0]
    parent = []
    for column in evidence[:, 1:].T:
        scores = best[:, None] - cost
        parent.append(scores.argmax(axis=0))
        best = column + scores.max(axis=0)
    route = [best.argmax()]
    for step in reversed(parent):
        route.append(step[route[-1]])
    heights = (rows[route[::-1]] + 72) * image.height / 144
    centers = (np.arange(len(heights)) + .5) * image.width / len(heights)
    path = [[0, heights[0]], *np.column_stack((centers, heights)).tolist(),
            [image.width, heights[-1]]]
    return dict(status="candidate", kind="layer", path=path, chroma_rise=rise,
                detail_ratio=ratio, quarter_support=quarters.tolist())


def leading_lines(image):
    """Look for two straight, inward-facing edges of a bright lower corridor."""
    width, height = image.size
    h = round(320 * height / width)
    depth = round(h * .12)
    if not 16 <= depth <= 58:
        return None
    gray = image.convert("L").resize((320, h)).filter(ImageFilter.GaussianBlur(.7))
    bottom_up = np.asarray(gray, dtype=float)[::-1]
    strip = bottom_up[:depth]
    # Wider contrast tests support on soft borders. A shorter baseline
    # helps center the line on the edge when ranking supported candidates.
    gradient = strip[:, 8:] - strip[:, :-8]
    fine = strip[:, 6:-2] - strip[:, 2:-6]
    rows = np.arange(depth)
    origins = np.arange(5, 315)
    shifts = np.arange(round(depth * .25), round(depth * 2.5))
    edges = []
    for sign in (1, -1):
        # Search from the bottom up. Each side needs consistent local contrast.
        x = origins[:, None, None] + sign * np.rint(shifts[:, None] * rows / (depth-1)).astype(int)
        cols = (x-4).clip(0, gradient.shape[1]-1)
        contrast = sign * gradient[rows, cols]
        valid = ((x >= 4) & (x < 316)).all(axis=-1) & ((contrast > 24).mean(axis=-1) >= .9)
        if not valid.any():
            return None
        scores = np.where(valid, (contrast + sign * fine[rows, cols]).mean(axis=-1), -np.inf)
        best = np.unravel_index(scores.argmax(), scores.shape)
        edges.append(x[best])

    left, right = edges
    gap = right - left
    if gap[0] < 50 or not 10 <= gap[-1] <= .65 * gap[0]:
        return None
    # A pair of isolated strokes cannot establish a continuous bright interior.
    sample_x = left[:, None] + np.rint(gap[:, None] * np.linspace(.2, .8, 7)).astype(int)
    interior = np.median(strip[rows[:, None], sample_x], axis=1)
    outside = np.maximum(strip[rows, left-4], strip[rows, right+4])
    if (interior > outside + 12).mean() < .8:
        return None

    # The lower strip seeds the two directions. Follow them until the
    # narrowing interior loses support or the two samples would overlap.
    end = depth - 1
    slopes = (np.array([left[-1], right[-1]]) - [left[0], right[0]]) / end
    origin = np.array([left[0], right[0]])
    hits = np.array([(gradient[rows, left-4] > 24).sum(),
                     (gradient[rows, right-4] < -24).sum()])
    confirmed = hits.copy()
    for k in range(depth, h):
        a, b = np.rint(origin + slopes*k).astype(int)
        radius = min(4, (b-a)//2)
        if radius < 2:
            break
        row = bottom_up[k]
        bright = row[(a+b)//2] > max(row[a-radius], row[b+radius]) + 12
        supported = np.array([row[a+radius]-row[a-radius],
                              row[b-radius]-row[b+radius]]) > 24
        # Bridge only a short interruption with fresh evidence on both sides.
        hits += supported
        if bright and supported.all():
            end = k
            confirmed = hits.copy()
        elif k-end > 2:
            break

    def segment(x, slope):
        return [[round(float((x+slope*k+.5)*width/320), 2), round((h-k-.5)*height/h, 2)]
                for k in (0, end)]

    return dict(status="candidate", kind="leading", path=segment(left[0], slopes[0]),
                contours=dict(right=segment(right[0], slopes[1])),
                support=(confirmed/(end+1)).tolist())


def symmetry(image):
    """Look for a vertical reflection with a sustained pair of matching edges."""
    gray = image.convert("L").resize((192, 144)).filter(ImageFilter.GaussianBlur(1.4))
    gray = np.asarray(gray, dtype=float)
    dy, dx = np.gradient(gray)
    if dx.std() < 2:
        return None
    best = None
    # Require at least three quarters of the frame to participate.
    for axis in range(72, 121):
        n = min(axis, 192-axis)
        a, b = dx[:, axis-n:axis], -dx[:, axis:axis+n][:, ::-1]
        energy = (a*a + b*b).sum()
        if not energy:
            continue
        score = 2*(a*b).sum()/energy
        if score < .45 or (best and score <= best[0]):
            continue
        left, right = gray[:, axis-n:axis], gray[:, axis:axis+n][:, ::-1]
        if np.mean((left-right)**2) > .2*(left.var()+right.var()):
            continue
        best = score, axis, n, a, b
    if not best:
        return None

    score, axis, n, a, b = best
    # Only mark an uninterrupted run, away from the axis itself.
    strength = np.minimum(abs(a), abs(b)) * (a*b > 0)
    match = None
    for col in range(n-20):
        changes = np.diff(np.r_[False, strength[:, col] > 4, False].astype(int))
        for start, end in zip(np.flatnonzero(changes == 1), np.flatnonzero(changes == -1)):
            if end-start < gray.shape[0] // 3:
                continue
            # A curved rim can stay inside the blur radius. Check that
            # the local edge direction is predominantly vertical on each side.
            pair = [axis-n+col, axis+n-1-col]
            tilt = abs(dy[start:end, pair] / dx[start:end, pair])
            if np.any(np.median(tilt, axis=0) > .18):
                continue
            rank = strength[start:end, col].clip(max=12).sum()
            if match is None or rank > match[0]:
                match = rank, axis-n+col+.5, start, end
    if match is None:
        return None
    _, x, start, end = match
    w, h = image.size

    def vertical(u, top, bottom):
        return [[round(u*w/192, 2), round(y*h/144, 2)] for y in (top, bottom)]

    return dict(status="candidate", kind="symmetry", path=vertical(axis, 0, 144),
                contours=dict(left=vertical(x, start, end), right=vertical(2*axis-x, start, end)),
                support=float(score))


def detect(image):
    if min(image.size) < 96:
        return dict(status="withheld", reason="small_frame")
    arch = doorway(image)
    if arch["status"] == "candidate":
        return arch
    layer = foreground(image)
    if layer["status"] == "candidate":
        sequence = extra_contours(image, layer["path"])
        if sequence:
            layer["contours"] = sequence
    else:
        return leading_lines(image) or symmetry(image) or layer
    return layer


def curved_span(gray):
    """Find a bowed bright strip with repeated light/dark intervals beneath it."""
    # Sample in 6-pixel columns on a 480-pixel-wide view.
    bands = gray.reshape(len(gray), 80, 6).mean(axis=2)
    score = np.minimum(bands[5:-6] - bands[:-11], bands[5:-6] - bands[11:])
    peak = score.max(axis=0)
    heights = score.argmax(axis=0) + 5
    breaks = (abs(np.diff(heights)) > 3) | (peak[:-1] < 48) | (peak[1:] < 48)
    runs = np.split(np.arange(80), np.flatnonzero(breaks) + 1)
    for run in sorted(runs, key=len, reverse=True):
        if len(run) < 12 or np.ptp(heights[run]) < 5:
            continue
        x = run * 6 + 3
        fit = np.polyfit(x, heights[run], 2)
        if abs(fit[0]) * np.ptp(x)**2 / 4 < 1.5:
            continue
        if max(abs(np.polyval(fit, x) - heights[run])) > 3:
            continue

        # Extend only while a nearby brightness peak supports the fitted curve.
        def endpoint(start, step):
            k = start
            while 0 <= k + step < len(peak):
                col = k + step
                y = round(np.polyval(fit, col * 6 + 3))
                if y < 7 or y + 8 >= len(gray) or score[y-7:y-2, col].max() < 32:
                    break
                k = col
            return k * 6 + 3

        u = np.arange(endpoint(run[0], -1), endpoint(run[-1], 1) + 1)
        v = np.polyval(fit, u)
        if v.max() + 18 >= len(gray) or v.min() < 0:
            continue
        profile = gray[v.round().astype(int) + np.arange(8, 18)[:, None], u].mean(axis=0)
        low, high = np.percentile(profile, [10, 90])
        if high - low < 60:
            continue
        bright = profile > (low + high) / 2
        changes = np.flatnonzero(bright[:-1] != bright[1:])
        if len(changes) >= 12:
            return np.column_stack((u, v)), len(changes)


def upper_contour(gray):
    """Find a continuous first drop from a bright upper region."""
    bands = gray.reshape(len(gray), 80, 6).mean(axis=2)
    top = bands[:len(gray)//2]
    drops = (top[:-4] > 165) & (top[:-4] - top[4:] > 35)
    if not drops.any(axis=0).all():
        return None
    y = drops.argmax(axis=0) + 3
    if max(abs(np.diff(y))) > 12 or np.ptp(y) < 5:
        return None
    # Suppress isolated one-column jumps without flattening the whole skyline.
    padded = np.pad(y, 1, mode="edge")
    y = np.median([padded[:-2], padded[1:-1], padded[2:]], axis=0)
    return np.column_stack(([0, *range(3, 480, 6), 480], [y[0], *y, y[-1]]))


def extra_contours(image, foreground_path):
    """Only sequence distinct contours in upper, middle and lower positions."""
    w, h = image.size
    height = round(h * 480 / w)
    if height < 24:
        return None
    gray = np.asarray(image.convert("L").resize((480, height)), dtype=float)
    span = curved_span(gray)
    if span is None:
        return None
    ridge = upper_contour(gray)
    if ridge is None:
        return None
    curve, changes = span
    scale = np.array([w / 480, h / height])
    curve = curve * scale
    ridge = ridge * scale
    x, y = curve.T
    upper = np.interp(x, *ridge.T)
    lower = np.interp(x, *np.asarray(foreground_path).T)
    if np.any(y <= upper) or np.any(y >= lower):
        return None
    return dict(span=curve.round(2).tolist(), upper=ridge.round(2).tolist(),
                brightness_changes=changes)

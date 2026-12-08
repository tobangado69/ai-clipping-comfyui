"""Reframe wajah: sampel wajah -> posisi x crop 9:16 -> ekspresi crop ffmpeg. Perencana murni; deteksi memakai OpenCV Haar."""
import statistics

MIN_HOLD = 1.5  # detik; kamera tidak pindah lagi sebelum selama ini (mencegah goyang akibat salah deteksi)
DEADZONE = 0.04  # bagian lebar frame; gerak lebih kecil dari ini diabaikan supaya kamera tidak bergetar


def plan_x(samples, width, crop_w):
    """samples: [(t, pusat_x wajah atau None)] terurut. Mengembalikan [(t, x)] piecewise-constant, [] bila tak ada wajah."""
    pts = [(t, c) for t, c in samples if c is not None]
    if not pts:
        return []
    xs = [c for _, c in pts]
    # median 3 titik: satu sampel nyasar dibuang, pindah kamera yang bertahan >= 2 sampel tetap diikuti
    sm = [statistics.median(xs[max(0, i - 1):i + 2]) if 0 < i < len(xs) - 1 else xs[i] for i in range(len(xs))]
    clamp = lambda c: int(min(max(c - crop_w / 2, 0), width - crop_w))
    out, cur = [(0.0, clamp(sm[0]))], sm[0]
    for (t, _), c in zip(pts[1:], sm[1:]):
        if abs(c - cur) > DEADZONE * width and t - out[-1][0] >= MIN_HOLD:
            cur = c
            out.append((round(t, 2), clamp(c)))
    return out


def crop_filter(segments, crop_w):
    """Ekspresi x bertingkat; koma di dalam tanda kutip tidak memutus filtergraph."""
    expr = str(segments[0][1])
    for t, x in segments[1:]:
        expr = f"if(gte(t,{t}),{x},{expr})"
    return f"crop=w={crop_w}:h=ih:x='{expr}':y=0"


def detect_centers(video, start, end, fps=2.0):
    """[(t relatif klip, pusat x wajah terbesar atau None)], plus (lebar, tinggi) video. Gagal -> ([], None)."""
    import cv2
    cap = cv2.VideoCapture(video)
    try:
        w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        if not w or not h or det.empty():
            return [], None
        out, t = [], start
        while t < end:
            cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
            ok, frame = cap.read()
            if ok:
                small = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (w // 2, h // 2))
                faces = det.detectMultiScale(small, 1.1, 5, minSize=(h // 20, h // 20))
                big = max(faces, key=lambda f: f[2] * f[3]) if len(faces) else None
                out.append((t - start, None if big is None else (big[0] + big[2] / 2) * 2))  # *2: deteksi di setengah resolusi
            t += 1 / fps
        return out, (w, h)
    finally:
        cap.release()


def face_crop(video, start, end):
    """Filter crop mengikuti wajah, atau None bila tak ada wajah / video sudah sempit (pakai crop tengah)."""
    try:
        samples, dims = detect_centers(video, start, end)
    except Exception:
        return None
    if not dims:
        return None
    w, h = dims
    crop_w = int(h * 9 / 16) // 2 * 2
    if crop_w >= w:
        return None
    seg = plan_x(samples, w, crop_w)
    return crop_filter(seg, crop_w) if seg else None

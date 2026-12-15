"""Local diagnostics for generated files. No identity data is sent or retained as vectors.

Report separate proxies, never a 'realism score'. Only match the central subject of
generated tests to the synthetic Alex references. No face matching on scene sources.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import urllib.request

import cv2 as cv
import numpy as np

from runner import sha

CV_REV = "48b10fa505aeb51fbd127fc60a5c660040e823b7"
CV_TOOLS = {
    "face_detection_yunet/face_detection_yunet_2023mar.onnx":
        "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    "face_recognition_sface/face_recognition_sface_2021dec.onnx":
        "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
}
ROOT = Path(__file__).resolve().parents[2]


def models(tools):
    tools.mkdir(parents=True, exist_ok=True)
    for name, digest in CV_TOOLS.items():
        path = tools / Path(name).name
        if not path.exists():
            part = path.with_suffix(".partial")
            url = f"https://media.githubusercontent.com/media/opencv/opencv_zoo/{CV_REV}/models/{name}"
            urllib.request.urlretrieve(url, part)
            if sha(part) != digest:
                raise ValueError(f"{name} checksum failed")
            part.replace(path)
        if sha(path) != digest:
            raise ValueError(f"{name} checksum failed")
        yield str(path)


def read(path):
    img = cv.imread(str(path))
    if img is None:
        raise IOError(path)
    return img


class Locations:
    """Local geometry only. Does not load identification weights."""
    def __init__(self, tool_dir):
        detector = next(models(tool_dir))
        self.det = cv.FaceDetectorYN.create(detector, "", (512, 512), 0.75)

    def prominent(self, bgr):
        """Return plausible central faces by size. No identity processing here."""
        h, w = bgr.shape[:2]
        for width in (512, 896):
            size = (width, round(h * width / w))
            self.det.setInputSize(size)
            _, faces = self.det.detect(cv.resize(bgr, size, interpolation=cv.INTER_AREA))
            if faces is None:
                continue
            faces[:, :14] *= w / width
            # Reject very small and off-center detections to avoid background guests.
            eligible = [f for f in faces if f[2] >= .052*w and f[3] >= .05*h
                        and .14*w <= f[0]+f[2]/2 <= .86*w and f[1]+f[3]/2 <= .68*h]
            if eligible:
                return sorted(eligible,key=lambda x: float(x[2]*x[3]),reverse=True)
        return []


class Portrait(Locations):
    def __init__(self, tool_dir, refs, reserve=None):
        detector, recognizer = models(tool_dir)
        self.det = cv.FaceDetectorYN.create(detector, "", (512, 512), 0.75)
        self.rec = cv.FaceRecognizerSF.create(recognizer, "")
        self.refs = {}
        for file in sorted(refs.glob("persona_*.png")):
            face, feature = self.features(read(file))
            if face is None:
                raise ValueError(f"Unable to calibrate on {file}")
            self.refs[file.stem.removeprefix("persona_")] = feature
        if len(self.refs) != 6:
            raise ValueError(f"Expected 6 references in {refs}")
        self.reserve = []
        if reserve:
            training = {sha(p) for p in (ROOT / "training/datasets").rglob("*.png")}
            supplied = {sha(p) for p in refs.glob("persona_*.png")}
            if not training:
                raise ValueError("Missing training data for reserve check")
            used = set()
            for path in sorted(reserve.glob("*.png")):
                digest = sha(path)
                if digest in (used | training | supplied):
                    raise ValueError(f"Duplicate or training reference {path.name}")
                used.add(digest)
                box, feat = self.features(read(path))
                if box is None:
                    raise ValueError(f"Unusable reserve reference {path.name}")
                self.reserve.append(feat)
            if len(self.reserve) != 6:
                raise ValueError(f"Expected six separate reference candidates in {reserve}")

    def features(self, bgr):
        faces=self.prominent(bgr)
        if not faces:
            return None, None
        box=faces[0]
        p = self.rec.feature(self.rec.alignCrop(bgr, box)).flatten().copy()
        return box, p / np.linalg.norm(p)

    def people(self, bgr):
        faces=self.prominent(bgr)
        return comparable_faces(faces)

    def summary(self, image):
        box, f = self.features(image)
        if box is None:
            return dict(face_detected=False)
        similarities = {k:float(v @ f) for k,v in self.refs.items()}
        # Descriptive only. The common non-frontal angles may include a supplied
        # reference or a LoRA training image. The reserve never enters a prompt.
        angles = [v for k, v in similarities.items() if not k.startswith("front")]
        reserve = [float(v @ f) for v in self.reserve]
        x, y, w, h = np.rint(box[:4]).astype(int)
        lum = cv.cvtColor(image, cv.COLOR_BGR2GRAY)
        roi = lum[max(0, y):y+h, max(0, x):x+w]
        spread = np.ptp(np.percentile(roi, [10, 90]))
        eyepoints = box[4:8].reshape(2, 2)
        angle = np.degrees(np.arctan2(*(eyepoints[1]-eyepoints[0])[::-1]))
        local = cv.resize(roi, (112, 144), interpolation=cv.INTER_AREA).astype(np.float32)
        return dict(face_detected=True, face_box=f"{x},{y},{w},{h}",
                    alex_other_angles=round(float(np.median(angles)), 4),
                    alex_reserve=round(float(np.median(reserve)), 4) if reserve else None,
                    alex_front=round(similarities['front_neutral'], 4),
                    eye_tilt=round(float(angle), 1),
                    face_luma=round(float(roi.mean()), 2), face_range=round(float(spread), 2),
                    face_detail=round(float(np.mean(abs(local-cv.GaussianBlur(local,(5,5),1.0)))), 3))


def comparable_faces(faces):
    """Count faces over 62 percent of the largest area. Never compare identities."""
    if not len(faces):
        return 0
    sizes=[float(x[2]*x[3]) for x in faces]
    threshold=.62*max(sizes)
    return sum(area>threshold for area in sizes)


def band_summary(gray):
    """Fixed side strips. Contrast-normalized fine energy relative to coarser edges.

    This can change with subject placement, scene content, sharpening and noise.
    Compare like with like and confirm on pictures.
    """
    s1 = cv.GaussianBlur(gray, (7, 7), 1.0)
    s2 = cv.GaussianBlur(gray, (19, 19), 3.0)
    fine = abs(gray - s1)
    mid = abs(s1 - s2)
    h, w = gray.shape
    if w != 1080:
        raise ValueError("Normalize diagnostic frames to width 1080")
    roi = np.s_[round(h*160/1350):round(h*1010/1350)]
    x = np.r_[42:236, 844:1038]
    def strength(values):
        return np.mean(np.minimum(values[roi][:, x], 40))
    small, large = strength(fine), strength(mid)
    # Detect a suspicious jump in local texture at x = 25%, compared to nearby bands.
    # A real pole or wall edge may also trigger this. Always check the source.
    def ratio(a, b):
        return (np.mean(fine[roi, a:b])+.03) / (np.mean(mid[roi, a:b])+.1)
    a, b = ratio(188,260), ratio(280,352)
    return dict(side_fine=round(float(small), 4), side_mid=round(float(large), 4),
                side_ratio=round(float(small/(large+.1)),4),
                quarter_right_left=round(float(b/a), 4))


def pixels(img):
    h,w = img.shape[:2]
    frame = cv.resize(img, (1080,round(1080*h/w)), interpolation=cv.INTER_AREA)
    gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY).astype(np.float32)
    hsv = cv.cvtColor(frame, cv.COLOR_BGR2HSV)
    return dict(width=w, height=h, pixels_sha=hashlib.sha256(img.tobytes()).hexdigest(),
                mean_luma=round(float(gray.mean()), 3),
                luma_sd=round(float(gray.std()), 3),
                dark_pct=round(float((gray < 5).mean()*100), 3),
                light_pct=round(float((gray > 250).mean()*100), 3),
                sat=round(float(hsv[:,:,1].mean()), 2),
                **band_summary(gray))


def pair(before, after):
    if before.shape != after.shape:
        return {}
    h,w = before.shape[:2]
    delta = cv.absdiff(before, after).astype(np.float32)
    side = delta[int(.12*h):int(.75*h), np.r_[:int(.22*w),int(.78*w):w]]
    return dict(delta_rgb=round(float(delta.mean()), 3),
                side_delta=round(float(side.mean()), 3),
                side_over_16_pct=round(float((side.mean(axis=-1)>16).mean()*100), 3))


def stages(lab, batch, verify=True):
    manifests = sorted((lab / batch).glob("*/result.json"))
    if not manifests:
        raise ValueError(f"No completed cases in {lab / batch}")
    for path in manifests:
        row = json.loads(path.read_text())
        if row.get('status') != 'success' or not row.get("files"):
            raise ValueError(path)
        if verify:
            graph = json.loads((path.parent / "prompt.json").read_text())
            actual = hashlib.sha256(json.dumps(graph, sort_keys=True, allow_nan=False).encode()).hexdigest()
            if actual != row["graph_sha256"]:
                raise ValueError(f"Changed graph in {path.parent}")
        for stage, item in row["files"].items():
            file = path.parent / item["file"]
            if file.resolve().parent != path.parent.resolve() or (verify and sha(file) != item["sha256"]):
                raise ValueError(f"Changed image {file}")
            yield file, dict(batch=batch, case=row["case"], seed=row["params"]["seed"],
                             variant=row["params"]["variant"], scene=row["params"]["scene"],
                             seconds=row["seconds"], stage=stage)


def archive(root):
    """Read the actual API controls from each PNG, not a regenerated matrix."""
    from PIL import Image
    samples = set()
    for path in sorted(root.glob("config_*/seed_*.png")):
        with Image.open(path) as im:
            api = json.loads(im.info["prompt"])
        def inp(k):
            return api[str(k)]["inputs"]
        seed = int(inp(5)["value"])
        key = (path.parent.name, seed)
        if key in samples:
            raise ValueError(f"Duplicate {key}")
        samples.add(key)
        yield path, dict(batch="archive", case=f"{key[0]}-{seed}", seed=seed, variant=key[0],
                         scene="beach", stage="final", mode=inp(61)["mode"],
                         alex=inp(56)["value"], sampler=inp(4)["sampler_name"],
                         steps=inp(4)["steps"], cfg=inp(4)["cfg"],
                         scheduler=inp(4)["scheduler"], color=inp(64)["value"],
                         general=inp(6)["strength_model"], fame=inp(7)["strength_model"],
                         engine=inp(8)["strength_model"], fourth=inp(62)["strength_model"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab", type=Path)
    parser.add_argument("batches", nargs="+")
    parser.add_argument("--refs", type=Path, default=ROOT / "assets/persona_refs")
    parser.add_argument("--reserve", type=Path,
                        help="Six synthetic persona photos disjoint from training files and inputs")
    parser.add_argument("--out", default="diagnostics.csv")
    args = parser.parse_args()
    cv.setNumThreads(2)
    portrait = Portrait(args.lab / "tools", args.refs, args.reserve)
    rows, seen = [], {}
    for batch in args.batches:
        items = archive(args.lab / batch) if batch == "archive" else stages(args.lab, batch)
        prior = {}
        prev_case = None
        for path, meta in items:
            if meta["case"] != prev_case:
                prior, prev_case = {}, meta["case"]
            img = read(path)
            info = pixels(img)
            name = meta["stage"]
            if name in ("scene","identity","final"):
                info["large_faces"]=portrait.people(img)
            if name in ("identity", "grade", "final", "post"):
                if info["pixels_sha"] not in seen:
                    seen[info["pixels_sha"]] = portrait.summary(img)
                info.update(seen[info["pixels_sha"]])
            parent = {"identity": "scene", "grade": "identity", "final": "grade"}.get(name)
            if parent in prior:
                info.update(pair(prior[parent], img))
            prior[name] = img
            rows.append({**meta, **info, "path": str(path.relative_to(args.lab))})
    fields = dict.fromkeys(k for row in rows for k in row)
    with (args.lab / args.out).open("w", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Verified {len(rows)} files across {len(set((r['batch'],r['case']) for r in rows))} cases")


if __name__ == "__main__":
    main()

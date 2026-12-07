"""Reference only: front reading orientation, not licence field extraction."""
import csv
import io
import os
import subprocess

import cv2


def orient_dl_front(image):
    variants = [
        image,
        cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE),
        cv2.rotate(image, cv2.ROTATE_180),
        cv2.rotate(image, cv2.ROTATE_90_COUNTERCLOCKWISE),
    ]
    scores = []
    try:
        for variant in variants:
            gray = cv2.cvtColor(variant, cv2.COLOR_BGR2GRAY)
            h, w = gray.shape
            scale = min(1.0, 800 / max(h, w))
            gray = cv2.resize(
                gray, (int(w * scale), int(h * scale)),
                interpolation=cv2.INTER_AREA,
            )
            ok, encoded = cv2.imencode(".png", gray)
            if not ok:
                return image, 0
            result = subprocess.run(
                ["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "11", "tsv"],
                input=encoded.tobytes(), capture_output=True, check=True,
                timeout=4, env={**os.environ, "OMP_THREAD_LIMIT": "1"},
            )
            confidence = []
            for row in csv.DictReader(
                io.StringIO(result.stdout.decode("utf-8", errors="replace")),
                delimiter="\t",
            ):
                word = row.get("text") or ""
                conf = float(row["conf"])
                if conf >= 60 and sum(c.isalpha() for c in word) >= 3:
                    confidence.append(conf)
            scores.append((len(confidence), sum(confidence)))
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return image, 0
    ranked = sorted(range(4), key=lambda i: scores[i], reverse=True)
    best, second = ranked[:2]
    if scores[best][0] < 3 or scores[best][0] - scores[second][0] < 2:
        return image, 0
    return variants[best], best * 90


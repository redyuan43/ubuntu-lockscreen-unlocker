#!/usr/bin/env python3
"""
Single-purpose face recognition helper for the lockscreen daemon.

This script runs inside the EMEET virtualenv, checks for a target face within
an explicit timeout window, and exits with a stable status code:

0: target user recognized
1: no target user recognized before timeout
2: configuration or runtime error
130: interrupted by signal
"""

from __future__ import annotations

import argparse
import logging
import signal
import sys
import time
from pathlib import Path
from threading import Event


STOP_EVENT = Event()
LOGGER = logging.getLogger("face_unlock_recognizer")


def _signal_handler(signum, _frame) -> None:
    LOGGER.info("Received signal %s, stopping recognition helper", signum)
    STOP_EVENT.set()


def configure_logging(level_name: str) -> None:
    level = getattr(logging, str(level_name).upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.StreamHandler()],
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Timed face recognition helper for lockscreen unlock")
    parser.add_argument("--project-path", required=True, help="Path to the EMEET PIXY project")
    parser.add_argument("--camera", type=int, required=True, help="OpenCV camera index")
    parser.add_argument("--device", default="", help="Preferred video device path, e.g. /dev/video0")
    parser.add_argument("--target-label", required=True, help="Target face label to match")
    parser.add_argument("--gallery-path", required=True, help="Face gallery JSON path")
    parser.add_argument("--rec-model-path", required=True, help="Recognition model path")
    parser.add_argument("--match-threshold", type=float, default=0.45, help="Cosine similarity threshold")
    parser.add_argument("--min-face-ratio", type=float, default=0.05, help="Minimum face area ratio")
    parser.add_argument("--timeout-sec", type=float, default=5.0, help="Recognition timeout in seconds")
    parser.add_argument("--width", type=int, default=1280, help="Camera capture width")
    parser.add_argument("--height", type=int, default=720, help="Camera capture height")
    parser.add_argument("--log-level", default="INFO", help="Logging level")
    return parser


def _open_camera(cv2_module, camera_index: int, device_path: str, width: int, height: int):
    capture = None
    candidates = []

    if device_path:
        candidates.append(device_path)
    candidates.append(camera_index)

    for source in candidates:
        if hasattr(cv2_module, "CAP_V4L2"):
            capture = cv2_module.VideoCapture(source, cv2_module.CAP_V4L2)
            if capture.isOpened():
                capture.set(cv2_module.CAP_PROP_FRAME_WIDTH, width)
                capture.set(cv2_module.CAP_PROP_FRAME_HEIGHT, height)
                LOGGER.info("Opened camera source via V4L2: %s", source)
                return capture
            capture.release()

        capture = cv2_module.VideoCapture(source)
        if capture.isOpened():
            capture.set(cv2_module.CAP_PROP_FRAME_WIDTH, width)
            capture.set(cv2_module.CAP_PROP_FRAME_HEIGHT, height)
            LOGGER.info("Opened camera source via default backend: %s", source)
            return capture
        capture.release()

    return None


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    configure_logging(args.log_level)

    signal.signal(signal.SIGINT, _signal_handler)
    signal.signal(signal.SIGTERM, _signal_handler)

    project_path = Path(args.project_path).expanduser().resolve()
    gallery_path = Path(args.gallery_path).expanduser().resolve()
    model_path = Path(args.rec_model_path).expanduser().resolve()
    device_path = str(Path(args.device).expanduser()) if args.device else ""

    if not project_path.is_dir():
        LOGGER.error("EMEET project path does not exist: %s", project_path)
        return 2
    if not gallery_path.is_file():
        LOGGER.error("Face gallery does not exist: %s", gallery_path)
        return 2
    if not model_path.is_file():
        LOGGER.error("Recognition model does not exist: %s", model_path)
        return 2
    if args.timeout_sec <= 0:
        LOGGER.error("timeout-sec must be positive")
        return 2

    sys.path.insert(0, str(project_path))

    try:
        import cv2

        from emeet_pixy.vision import (
            ArcFaceEmbedder,
            FaceEmbeddingConfig,
            FaceMeshConfig,
            FaceRecognizer,
            FaceRecognizerConfig,
            MediaPipeFaceMeshDetector,
            load_gallery,
        )
    except Exception as exc:  # pragma: no cover - import errors are runtime-environment specific
        LOGGER.error("Failed to import EMEET dependencies: %s", exc)
        return 2

    try:
        gallery = load_gallery(gallery_path)
        if len(gallery) == 0:
            LOGGER.error("Face gallery is empty: %s", gallery_path)
            return 2
        if gallery.get(str(args.target_label)) is None:
            LOGGER.error("Target label %r not found in gallery %s", args.target_label, gallery_path)
            return 2
    except Exception as exc:
        LOGGER.error("Failed to load face gallery: %s", exc)
        return 2

    try:
        embedder = ArcFaceEmbedder(
            FaceEmbeddingConfig(model_path=str(model_path)),
            logger=LOGGER,
        )
    except Exception as exc:
        LOGGER.error("Failed to load recognition model: %s", exc)
        return 2

    capture = None
    recognizer = None

    try:
        mesh_cfg = FaceMeshConfig(max_faces=3, refine_landmarks=True)
        recog_cfg = FaceRecognizerConfig(
            target_label=str(args.target_label),
            match_threshold=float(args.match_threshold),
            min_face_ratio=float(args.min_face_ratio),
            show_all_matches=False,
        )
        recognizer = FaceRecognizer(
            MediaPipeFaceMeshDetector(mesh_cfg),
            gallery,
            embedder,
            config=recog_cfg,
            logger=LOGGER,
        )

        capture = _open_camera(cv2, int(args.camera), device_path, int(args.width), int(args.height))
        if capture is None or not capture.isOpened():
            LOGGER.error("Unable to open camera (device=%s, index=%s)", device_path or "n/a", args.camera)
            return 2

        LOGGER.info(
            "Recognition helper started: device=%s camera=%s target=%s timeout=%.1fs",
            device_path or "n/a",
            args.camera,
            args.target_label,
            args.timeout_sec,
        )

        deadline = time.monotonic() + float(args.timeout_sec)
        last_status = ""
        last_status_log_at = 0.0
        read_failures = 0

        while time.monotonic() < deadline:
            if STOP_EVENT.is_set():
                LOGGER.info("Recognition helper interrupted before completion")
                return 130

            ok, frame = capture.read()
            if not ok or frame is None:
                read_failures += 1
                now = time.monotonic()
                if read_failures == 1 or now - last_status_log_at >= 1.0:
                    LOGGER.warning("Camera read failed (%s)", read_failures)
                    last_status_log_at = now
                time.sleep(0.1)
                continue

            read_failures = 0
            observation = recognizer.detect(frame)
            now = time.monotonic()
            status_text = recognizer.status_text
            if status_text != last_status or now - last_status_log_at >= 1.0:
                LOGGER.info("Recognition status: %s", status_text)
                last_status = status_text
                last_status_log_at = now

            if observation is not None and observation.is_target:
                LOGGER.info(
                    "Matched target user: label=%s similarity=%.2f ratio=%.3f",
                    observation.label or args.target_label,
                    observation.similarity,
                    observation.ratio,
                )
                return 0

            time.sleep(0.05)

        LOGGER.info("Recognition timed out without target match; last_status=%s", last_status or "UNKNOWN")
        return 1
    except Exception as exc:
        LOGGER.error("Recognition helper failed: %s", exc)
        return 2
    finally:
        if capture is not None:
            capture.release()
        if recognizer is not None:
            recognizer.close()


if __name__ == "__main__":
    sys.exit(main())

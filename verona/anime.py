"""Akari's authored geometry on the shared, unchanged Claire speech clock."""

import hashlib
import time

import numpy as np

from scripts.anime_claire import anime_warp, assemble
from .engine import Clip, QUANTIZATION, mesh_payload, pack_positions


def _edges(triangles):
    return np.unique(np.sort(np.concatenate(
        [triangles[:, [0, 1]], triangles[:, [1, 2]], triangles[:, [2, 0]]]),
        axis=1), axis=0).astype("<u4")


def prepare_anime(engine):
    if engine.identity != "Claire v2.3.1":
        raise ValueError("Akari requires Claire's neural engine, not another identity.")
    pose, faces, colors, receipt = assemble(engine.neutral, engine.triangles)
    skin_count, eye_count = receipt["skinVertices"], receipt["eyeVertices"]
    detail_start = skin_count + eye_count
    hair_start = detail_start + receipt["detailVertices"]
    rest = pose(engine.neutral, styled=False)
    anime_warp(rest)
    detail_faces = faces[np.all((faces >= detail_start) & (faces < hair_start), axis=1)] - eye_count
    skin_faces = np.vstack((engine.triangles, detail_faces)).astype("<u4")
    eye_faces = faces[np.all((faces >= skin_count) & (faces < detail_start), axis=1)] - skin_count
    hair_faces = faces[np.all(faces >= hair_start, axis=1)] - hair_start

    def skin_and_details(vertices):
        complete = pose(vertices, styled=False, include_hair=False)
        result = np.vstack((complete[:skin_count], complete[detail_start:hair_start]))
        anime_warp(result)
        return result

    binary, geometry = mesh_payload(
        skin_and_details(engine.neutral),
        np.vstack((engine.edges, _edges(detail_faces))),
        skin_faces, engine.center, engine.scale,
        hair_geometry=(rest[hair_start:], _edges(hair_faces), hair_faces),
        eye_geometry=(rest[skin_count:detail_start], eye_faces))
    paints = {
        "skin": np.vstack((colors[:skin_count], colors[detail_start:hair_start])).copy(),
        "eyes": colors[skin_count:detail_start].copy(),
        "hair": colors[hair_start:].copy(),
    }
    for first, last in receipt["detailBinding"]["browRanges"]:
        paints["skin"][skin_count + first:skin_count + last, 3] = -.5
    sclera = np.all(paints["eyes"][:, :3] == np.array([1., .97, .94], dtype="<f4"), axis=1)
    paints["eyes"][~sclera, 3] = 2
    paint_offsets = {}
    for name, paint in paints.items():
        paint_offsets[name] = len(binary)
        binary += paint.astype("<f4").tobytes()
    engine.mesh_bytes = binary
    engine.mesh_metadata = {
        **engine.mesh_metadata, **geometry, "bytes": len(binary),
        "appearance": "Akari / original adult anime-woman sculpt, teal optics and violet layered bob",
        "anime": {"paintOffsets": paint_offsets, "sourceSkinVertices": skin_count,
                  "detailVertices": receipt["detailVertices"],
                  "upperLidFit": receipt["upperLidFit"]},
        "deformation": "Unchanged complete Claire poses and skin-attached details; coordinated Akari map after live cosmetics",
    }
    generate = engine.generate

    def mapped(speech, expression="neutral", intensity=.35, stop=None, *, expression_gain=4):
        clip = generate(speech, expression, intensity, stop, expression_gain=expression_gain)
        started = time.perf_counter()
        motion = bytearray()
        for frame in np.frombuffer(clip.motion, dtype="<i2").reshape(-1, skin_count, 3):
            if stop is not None and stop.is_set():
                raise RuntimeError("Speech request was cancelled.")
            world = frame / QUANTIZATION * engine.scale + engine.center
            motion.extend(pack_positions(skin_and_details(world), engine.center, engine.scale))
        return Clip(clip.id, clip.audio, bytes(motion), {
            **clip.metadata, "vertices": geometry["vertices"],
            "appearance": engine.mesh_metadata["appearance"],
            "motionBytes": len(motion),
            "motionSha256": hashlib.sha256(motion).hexdigest(),
            "generationSeconds": clip.metadata["generationSeconds"] + time.perf_counter() - started,
        })

    engine.generate = mapped

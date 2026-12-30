#!/usr/bin/env python3
"""Generate the original, uncompressed paper resume-card GLB (glTF 2.0 binary).

This script is run ONCE to produce frontend/assets/original/resume-card.glb.
That file is the immutable master asset: never edit or overwrite it after creation.

Contents:
  * A 2.0 x 2.8 unit subdivided (32 x 44) slightly curled paper sheet with
    vertex normals, UVs, triangle indices and a warm-ivory PBR material.
  * 12 thin, slightly embossed flat bar meshes hugging the front face of the
    sheet, mimicking a header, an accent rule and resume text lines.

Only the Python standard library is used. Output is a spec-compliant GLB 2.0
with 4-byte aligned chunks/accessors and POSITION min/max bounds.
"""

from __future__ import annotations

import json
import math
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "original" / "resume-card.glb"

SHEET_W = 2.0
SHEET_H = 2.8
GRID_X = 32
GRID_Y = 44

# ---------------------------------------------------------------------------
# Surface definition: gentle cylindrical bow + curled top-right corner + wave
# ---------------------------------------------------------------------------


def surface_z(x: float, y: float) -> float:
    u = x / SHEET_W + 0.5
    v = y / SHEET_H + 0.5
    bow = 0.055 * (1.0 - (2.0 * u - 1.0) ** 2)
    corner = (
        0.095
        * (max(0.0, (u - 0.70) / 0.30) ** 2)
        * (max(0.0, (v - 0.72) / 0.28) ** 2)
    )
    wave = 0.011 * math.sin(2.0 * math.pi * u) * math.sin(math.pi * v)
    return bow + corner + wave


def surface_normal(x: float, y: float) -> tuple[float, float, float]:
    eps = 1e-4
    dzdx = (surface_z(x + eps, y) - surface_z(x - eps, y)) / (2.0 * eps)
    dzdy = (surface_z(x, y + eps) - surface_z(x, y - eps)) / (2.0 * eps)
    nx, ny, nz = -dzdx, -dzdy, 1.0
    length = math.sqrt(nx * nx + ny * ny + nz * nz)
    return nx / length, ny / length, nz / length


class MeshBuilder:
    """Accumulates interleaved-by-attribute geometry for one glTF mesh."""

    def __init__(self) -> None:
        self.positions: list[float] = []
        self.normals: list[float] = []
        self.uvs: list[float] = []
        self.indices: list[int] = []

    def vertex(
        self, x: float, y: float, z: float, u: float, v: float
    ) -> int:
        idx = len(self.positions) // 3
        nx, ny, nz = surface_normal(x, y)
        self.positions.extend((x, y, z))
        self.normals.extend((nx, ny, nz))
        self.uvs.extend((u, v))
        return idx

    def tri(self, a: int, b: int, c: int) -> None:
        self.indices.extend((a, b, c))


def build_sheet() -> MeshBuilder:
    m = MeshBuilder()
    grid: list[list[int]] = []
    for iy in range(GRID_Y + 1):
        v = iy / GRID_Y
        y = (v - 0.5) * SHEET_H
        row: list[int] = []
        for ix in range(GRID_X + 1):
            u = ix / GRID_X
            x = (u - 0.5) * SHEET_W
            row.append(m.vertex(x, y, surface_z(x, y), u, v))
        grid.append(row)

    for iy in range(GRID_Y):
        for ix in range(GRID_X):
            a = grid[iy][ix]
            b = grid[iy][ix + 1]
            c = grid[iy + 1][ix + 1]
            d = grid[iy + 1][ix]
            m.tri(a, b, c)
            m.tri(a, c, d)
    return m


def build_bar(
    x_left: float,
    y_center: float,
    width: float,
    height: float,
    lift: float = 0.0065,
    segments: int = 8,
) -> MeshBuilder:
    """A thin embossed strip following the paper surface (front-facing +Z)."""
    m = MeshBuilder()
    bottom: list[int] = []
    top: list[int] = []
    for i in range(segments + 1):
        t = i / segments
        x = x_left + width * t
        yb = y_center - height * 0.5
        yt = y_center + height * 0.5
        bottom.append(
            m.vertex(
                x,
                yb,
                surface_z(x, yb) + lift,
                t,
                0.0,
            )
        )
        top.append(
            m.vertex(
                x,
                yt,
                surface_z(x, yt) + lift,
                t,
                1.0,
            )
        )
    for i in range(segments):
        m.tri(bottom[i], bottom[i + 1], top[i + 1])
        m.tri(bottom[i], top[i + 1], top[i])
    return m


# Bar definitions: (x_left, y_center, width, height, material_index)
# Paper spans x in [-1, 1], y in [-1.4, 1.4].
BARS = [
    (-0.78, 1.08, 0.92, 0.072, 1),  # Name / header (dark ink)
    (-0.78, 0.96, 0.62, 0.030, 2),  # Role subtitle (muted ink)
    (-0.78, 0.84, 1.56, 0.012, 3),  # Cyan accent rule
    (-0.78, 0.62, 0.52, 0.036, 1),  # Section: Experience
    (-0.78, 0.51, 1.18, 0.018, 2),  # Bullet 1
    (-0.78, 0.44, 1.32, 0.018, 2),  # Bullet 2
    (-0.78, 0.37, 0.98, 0.018, 2),  # Bullet 3
    (-0.78, 0.17, 0.46, 0.036, 1),  # Section: Skills
    (-0.78, 0.06, 1.42, 0.018, 2),  # Skill line 1
    (-0.78, -0.01, 1.08, 0.018, 2),  # Skill line 2
    (-0.78, -0.25, 0.50, 0.036, 1),  # Section: Education
    (-0.78, -0.37, 1.26, 0.018, 2),  # Education line
]


def pad4(data: bytearray, pad_byte: int = 0) -> None:
    while len(data) % 4 != 0:
        data.append(pad_byte)


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)

    meshes: list[MeshBuilder] = [build_sheet()]
    mesh_materials: list[int] = [0]
    mesh_names: list[str] = ["ResumeSheet"]

    for i, (x, y, w, h, mat) in enumerate(BARS, start=1):
        meshes.append(build_bar(x, y, w, h))
        mesh_materials.append(mat)
        mesh_names.append(f"TextLine_{i:02d}")

    bin_chunk = bytearray()
    buffer_views: list[dict] = []
    accessors: list[dict] = []
    gltf_meshes: list[dict] = []
    nodes: list[dict] = []

    def add_view(payload: bytes, target: int) -> int:
        pad4(bin_chunk, 0)
        offset = len(bin_chunk)
        bin_chunk.extend(payload)
        view_index = len(buffer_views)
        buffer_views.append(
            {
                "buffer": 0,
                "byteOffset": offset,
                "byteLength": len(payload),
                "target": target,
            }
        )
        return view_index

    for mesh, name, material in zip(meshes, mesh_names, mesh_materials):
        pos = struct.pack(f"<{len(mesh.positions)}f", *mesh.positions)
        nrm = struct.pack(f"<{len(mesh.normals)}f", *mesh.normals)
        uv = struct.pack(f"<{len(mesh.uvs)}f", *mesh.uvs)
        idx = struct.pack(f"<{len(mesh.indices)}H", *mesh.indices)

        pos_view = add_view(pos, 34962)  # ARRAY_BUFFER
        nrm_view = add_view(nrm, 34962)
        uv_view = add_view(uv, 34962)
        idx_view = add_view(idx, 34963)  # ELEMENT_ARRAY_BUFFER

        xs = mesh.positions[0::3]
        ys = mesh.positions[1::3]
        zs = mesh.positions[2::3]

        pos_acc = len(accessors)
        accessors.append(
            {
                "bufferView": pos_view,
                "componentType": 5126,
                "count": len(xs),
                "type": "VEC3",
                "min": [min(xs), min(ys), min(zs)],
                "max": [max(xs), max(ys), max(zs)],
            }
        )
        nrm_acc = len(accessors)
        accessors.append(
            {
                "bufferView": nrm_view,
                "componentType": 5126,
                "count": len(mesh.normals) // 3,
                "type": "VEC3",
            }
        )
        uv_acc = len(accessors)
        accessors.append(
            {
                "bufferView": uv_view,
                "componentType": 5126,
                "count": len(mesh.uvs) // 2,
                "type": "VEC2",
            }
        )
        idx_acc = len(accessors)
        accessors.append(
            {
                "bufferView": idx_view,
                "componentType": 5123,
                "count": len(mesh.indices),
                "type": "SCALAR",
            }
        )

        primitive = {
            "attributes": {
                "POSITION": pos_acc,
                "NORMAL": nrm_acc,
                "TEXCOORD_0": uv_acc,
            },
            "indices": idx_acc,
            "material": material,
            "mode": 4,
        }
        mesh_index = len(gltf_meshes)
        gltf_meshes.append({"name": name, "primitives": [primitive]})
        nodes.append({"name": name, "mesh": mesh_index})

    pad4(bin_chunk, 0)

    gltf = {
        "asset": {
            "version": "2.0",
            "generator": "ResumeScope AI - generate_original_glb.py",
        },
        "scene": 0,
        "scenes": [{"name": "ResumeCardScene", "nodes": list(range(len(nodes)))}],
        "nodes": nodes,
        "meshes": gltf_meshes,
        "materials": [
            {
                "name": "WarmIvoryPaper",
                "pbrMetallicRoughness": {
                    "baseColorFactor": [0.949, 0.925, 0.871, 1.0],
                    "metallicFactor": 0.0,
                    "roughnessFactor": 0.86,
                },
                "doubleSided": True,
            },
            {
                "name": "InkDark",
                "pbrMetallicRoughness": {
                    "baseColorFactor": [0.149, 0.176, 0.231, 1.0],
                    "metallicFactor": 0.0,
                    "roughnessFactor": 0.72,
                },
                "doubleSided": True,
            },
            {
                "name": "InkMuted",
                "pbrMetallicRoughness": {
                    "baseColorFactor": [0.404, 0.435, 0.490, 1.0],
                    "metallicFactor": 0.0,
                    "roughnessFactor": 0.78,
                },
                "doubleSided": True,
            },
            {
                "name": "AccentCyan",
                "pbrMetallicRoughness": {
                    "baseColorFactor": [0.302, 0.808, 0.898, 1.0],
                    "metallicFactor": 0.1,
                    "roughnessFactor": 0.42,
                },
                "doubleSided": True,
            },
        ],
        "buffers": [{"byteLength": len(bin_chunk)}],
        "bufferViews": buffer_views,
        "accessors": accessors,
    }

    json_bytes = json.dumps(gltf, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    json_chunk = bytearray(json_bytes)
    pad4(json_chunk, 0x20)  # glTF JSON chunk padding uses spaces

    total_length = 12 + 8 + len(json_chunk) + 8 + len(bin_chunk)
    glb = bytearray()
    glb.extend(struct.pack("<4sII", b"glTF", 2, total_length))
    glb.extend(struct.pack("<I4s", len(json_chunk), b"JSON"))
    glb.extend(json_chunk)
    glb.extend(struct.pack("<I4s", len(bin_chunk), b"BIN\x00"))
    glb.extend(bin_chunk)

    assert len(glb) == total_length
    assert total_length % 4 == 0
    OUT.write_bytes(glb)
    print(f"Wrote {OUT} ({len(glb):,} bytes, {len(gltf_meshes)} meshes)")


if __name__ == "__main__":
    main()

"""Recreate the balance viewer data from the exported tower models.

Requires CuraEngine 5.0, its matching Cura 'definitions' directory, numpy,
trimesh, shapely and scipy. Example:
    python analyze_balance.py --engine CuraEngine --definitions /usr/share/cura/resources/definitions

The temporary toolpaths model deposited mass only. They are not printer jobs.
"""
import argparse
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import tempfile

import numpy as np
import trimesh
from scipy.spatial.transform import Rotation
from shapely import polygons, union_all
from shapely.geometry import MultiPoint

DIST = Path(__file__).resolve().parent / 'viewer' / 'dist'
LAYER = 0.2
FILAMENT = 1.75
DENSITY = 1.24  # Assumed PLA density in g/cm³.


def slice_part(name, folder, engine, definitions):
    settings = {
        'machine_center_is_zero': 'true', 'center_object': 'false',
        'machine_width': 300, 'machine_depth': 300, 'machine_height': 300,
        'adhesion_type': 'none', 'support_enable': 'false',
        'material_diameter': FILAMENT, 'machine_nozzle_size': 0.4,
        'layer_height': LAYER, 'layer_height_0': LAYER, 'wall_line_count': 3,
        'wall_thickness': 1.2, 'line_width': 0.4, 'wall_line_width_0': 0.4,
        'wall_line_width_x': 0.4, 'infill_sparse_density': 15,
        'infill_pattern': 'grid', 'infill_line_distance': 5.333, 'top_layers': 5,
        'bottom_layers': 5, 'skin_line_width': 0.4, 'relative_extrusion': 'true',
        'retraction_enable': 'false', 'machine_gcode_flavor': 'RepRap',
        'machine_start_gcode': '', 'machine_end_gcode': '',
    }
    output = folder / f'{name}.gcode'
    command = [engine, 'slice', '-m3', '-j', definitions / 'fdmprinter.def.json']
    for key, value in settings.items():
        command.extend(['-s', f'{key}={value}'])
    command.extend(['-e0', '-j', definitions / 'fdmextruder.def.json',
                    '-s', f'material_diameter={FILAMENT}', '-s', 'machine_nozzle_size=0.4',
                    '-l', DIST / 'files' / f'Zipfizz-{name}.stl', '-o', output])
    search = os.pathsep.join(map(str, (definitions, definitions.parent / 'extruders')))
    with (folder / 'slice.log').open('w') as log:
        run = subprocess.run(command, env={**os.environ, 'CURA_ENGINE_SEARCH_PATH': search},
                             stdout=log, stderr=subprocess.STDOUT)
    if run.returncode:
        raise RuntimeError((folder / 'slice.log').read_text()[-2400:])
    return output


def deposited(path):
    """Integrate each extruded segment at its midpoint and physical layer center."""
    total = mx = my = mz = 0.
    x = y = z = 0.
    relative = False
    with path.open() as lines:
        for line in lines:
            if line.startswith(('M83', 'M82')):
                relative = line.startswith('M83')
            if not line.startswith(('G0 ', 'G1 ')):
                continue
            args = {v[0]: float(v[1:]) for v in line.partition(';')[0].split()[1:]
                    if v[0] in 'XYZE'}
            nx, ny, nz = args.get('X', x), args.get('Y', y), args.get('Z', z)
            e = args.get('E', 0)
            if e > 0 and (nx != x or ny != y):
                if not relative or abs(z - nz) > 1e-5:
                    raise ValueError('Expected relative E and level extrusion moves')
                total += e
                mx += e * (x + nx) / 2
                my += e * (y + ny) / 2
                mz += e * (nz - LAYER / 2)
            x, y, z = nx, ny, nz
    mass = total * math.pi * (FILAMENT / 2)**2 * DENSITY / 1000
    return mass, np.array([mx, my, mz]) / total


def installed_plate_center(center):
    raw = (DIST / 'tower.glb').read_bytes()
    size, = struct.unpack_from('<I', raw, 12)
    scene = json.loads(raw[20:20 + size])
    node = next(n for n in scene['nodes'] if 'logo plate' in n['name'].lower())
    # Point coordinates are mm. glTF axes are Blender X, Z, -Y.
    gltf = Rotation.from_quat(node['rotation']).apply(center[[0, 2, 1]] * [1, 1, -1])
    gltf += np.array(node['translation']) * 1000
    return gltf[[0, 2, 1]] * [1, -1, 1]


def seated_centers():
    objects = trimesh.load(DIST / 'tower-loaded.glb').dump()
    axis = np.array([0, -1, 1]) / math.sqrt(2)
    across = np.array([0, 1, 1]) / math.sqrt(2)
    centers = []
    for index in range(24):
        name = f'Tube {index+1:02d}'
        v = np.vstack([g.vertices for g in objects if g.metadata['node'].startswith(name)])
        v = v[:, [0, 2, 1]] * [1000, -1000, 1000]
        center = np.zeros(3)
        for direction in (axis, across, np.array([1, 0, 0])):
            s = v @ direction
            center += direction * (s.min() + s.max()) / 2
        centers.append(center.round(3).tolist())
    return centers


def body(name, mass, center, seats):
    mesh = trimesh.load(DIST / 'files' / f'Zipfizz-{name}.stl')
    bottom = mesh.vertices[np.isclose(mesh.vertices[:, 2], 0, atol=1e-5), :2]
    ring = MultiPoint(bottom).convex_hull.exterior
    poly = list(ring.coords)[:-1]
    if not ring.is_ccw:
        poly.reverse()
    triangles = mesh.triangles[mesh.face_normals[:, 0] > 1e-5][:, :, 1:]
    side = union_all(polygons(triangles), grid_size=0.01).simplify(0.12)
    return dict(mass=round(mass, 4), center=center.round(5).tolist(),
                footprint=np.round(poly, 4).tolist(),
                side=np.round(side.exterior.coords[:-1], 3).tolist(), seatedCenters=seats)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine', default='CuraEngine')
    parser.add_argument('--definitions', required=True, type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        results = {name: deposited(slice_part(name, Path(tmp), args.engine, args.definitions))
                   for name in ('Tower', 'Fit-Test', 'Logo-Plate')}
    tower_mass, tower_center = results['Tower']
    plate_mass, plate_center = results['Logo-Plate']
    mass = tower_mass + plate_mass
    center = (tower_mass*tower_center + plate_mass*installed_plate_center(plate_center)) / mass
    seats = seated_centers()
    data = {'tower': body('Tower', mass, center, seats),
            'fixture': body('Fit-Test', *results['Fit-Test'], [seats[1]])}
    (DIST/'balance-data.json').write_text(json.dumps(data, separators=(',', ':'))+'\n')

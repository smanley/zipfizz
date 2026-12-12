"""Rebuild the print models and viewer assets with Blender in background mode.
Run: blender -b --factory-startup --python build_tower.py
Dimensions are millimetres. Preview tubes are illustrative.
"""
import json
import math
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
DIST = ROOT / 'viewer' / 'dist'
FILES = DIST / 'files'
BORE = 19.0
SOCKET_DEPTH = 50.0
TUBE_LENGTH = 90.0
TUBE_DIAMETER = 16.0
PITCH_X = 24.0
RISE = 25.4
SETBACK = 5.6
FIRST_Z = 45.6
FACE_HALF_RISE = 7.65
TOWER_HEIGHT = 236.0
ROWS = 8
BADGE_WIDTH = 52.0
BADGE_HEIGHT = 16.0
BADGE_DEPTH = 1.8
BADGE_RADIUS = 2.4
PLATE_CLEARANCE = 0.25  # On each edge, including the corner arcs.
PLATE_THICKNESS = 1.6
LOGO_RELIEF = 0.8
OUT = Vector((0, -1, 1)).normalized()
UP_FACE = Vector((0, 1, 1)).normalized()
X = Vector((1, 0, 0))

scene = bpy.context.scene
if bpy.data.filepath or set(obj.name for obj in scene.objects) != {'Camera', 'Light', 'Cube'}:
    raise RuntimeError('Run in a fresh Blender background process with --factory-startup.')
for obj in list(scene.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

scene.name = 'Zipfizz tower'
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 0.001
scene.unit_settings.length_unit = 'MILLIMETERS'
FILES.mkdir(parents=True, exist_ok=True)


def collection(name):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c


parts = collection('Print model')
tools = collection('Construction • cutters')


def material(name, rgb, roughness=0.42):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    shader = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs['Base Color'].default_value = (*rgb, 1)
    shader.inputs['Roughness'].default_value = roughness
    return m


white = material('Porcelain white filament', (0.88, 0.89, 0.91))
blue = material('Royal blue filament', (0.009, 0.059, 0.47))


def loft(name, rings, target):
    n = len(rings[0])
    vertices = [tuple(p) for ring in rings for p in ring]
    faces = [tuple(reversed(range(n)))]
    for k in range(len(rings)-1):
        for i in range(n):
            j = (i+1) % n
            a = k*n
            faces.append((a+i, a+j, a+j+n, a+i+n))
    faces.append(tuple(range(len(vertices)-n, len(vertices))))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    target.objects.link(obj)
    return obj


def profile_ring(z, half_width, front, rear, corner):
    w, c, f, r = half_width, corner, front, rear
    return [(x,y,z) for x,y in [(-w+c,f),(w-c,f),(w,f+c),(w,r-c),
                                 (w-c,r),(-w+c,r),(-w,r-c),(-w,f+c)]]


def bevel(obj, width):
    mod = obj.modifiers.new('Softened edges', 'BEVEL')
    mod.width = width
    mod.segments = 4
    mod.angle_limit = math.radians(18)


def subtract(obj, tool):
    mod = obj.modifiers.new(tool.name, 'BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.solver = 'EXACT'
    mod.object = tool
    tool.hide_set(True)
    tool.hide_render = True


def circles(point, profile, segments=96, phase=0.0):
    angles = [2*math.pi*i/segments + phase for i in range(segments)]
    return [[point + OUT*axial + radius*(X*math.cos(a) + UP_FACE*math.sin(a)) for a in angles]
            for axial, radius in profile]


def pocket(obj, name, point):
    r = BORE/2
    # The short flare eases insertion. The floor is perpendicular to the tube.
    profile = [(-SOCKET_DEPTH,r), (-0.8,r), (0.6,r+1.4), (6,r+1.4)]
    # Offset the facet angles between columns to avoid collinear vertices when
    # Blender triangulates the flat face shared by three circular openings.
    phase = math.radians(0.8) * point.x / PITCH_X
    subtract(obj, loft(name, circles(point, profile, phase=phase), tools))


def badge_ring(height, inset=0.0):
    radius = BADGE_RADIUS - inset
    cx = BADGE_WIDTH / 2 - BADGE_RADIUS
    cy = BADGE_HEIGHT / 2 - BADGE_RADIUS
    points = []
    for quadrant, (x, y) in enumerate([(cx, cy), (-cx, cy), (-cx, -cy), (cx, -cy)]):
        for step in range(13):
            angle = (quadrant + step / 12) * math.pi / 2
            points.append((x + radius * math.cos(angle), y + radius * math.sin(angle), height))
    return points


# Plinth rings: height, half-width, front, rear and corner chamfer (mm).
stations = [(0,54,-29,96,8),(0.9,55,-30,97,8.5),
            (4,55,-30,97,8.5),(5.1,54.4,-29.4,96.4,8.3),
            (6,54.4,-29.4,96.4,8.3),(22,40,-11,87,5)]
# Align the badge to the middle of the broad front facet of the plinth.
slope_start, slope_end = [Vector((0, front, z)) for z, _, front, _, _ in stations[-2:]]
slope = slope_end - slope_start
badge_center = (slope_start + slope_end) / 2
badge_tilt = math.atan2(slope.z, slope.y)
badge_normal = X.cross(slope).normalized()
mouths = []
for row in range(ROWS):
    cy, cz = SETBACK*row, FIRST_Z + RISE*row
    for delta in [-FACE_HALF_RISE,FACE_HALF_RISE]:
        z = cz+delta
        # Continuous slight taper in the tower sides and back.
        t = (z-22)/212
        stations.append((z, 40-2.15*t, cy+delta, 87-1.7*t, 4.4))
    mouths.extend(Vector((column*PITCH_X,cy,cz)) for column in (-1,0,1))
z, w, f, r, c = stations[-1]
stations.append((TOWER_HEIGHT,w-2.4,f+(TOWER_HEIGHT-z),r-2.4,3.4))
holder = loft('Tower • 24 pockets', [profile_ring(*s) for s in stations], parts)
holder.data.materials.append(white)
bevel(holder, 0.65)

badge_cut = loft('Logo plate recess', [badge_ring(-BADGE_DEPTH), badge_ring(2.0)], tools)
badge_cut.rotation_euler.x = badge_tilt
badge_cut.location = badge_center
subtract(holder, badge_cut)

for i, point in enumerate(mouths):
    pocket(holder, f'Pocket {i//3+1}.{i%3+1}', point)

holder['Bore diameter (mm)'] = BORE
holder['Socket depth (mm)'] = SOCKET_DEPTH
holder['Tube axis above horizontal (degrees)'] = 45
holder['Fit'] = 'Insert base first. Print the matching fit test to confirm your tube size.'


def select(objects):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]


def export_stl(obj, filename):
    select([obj])
    bpy.ops.wm.stl_export(filepath=str(FILES/filename), export_selected_objects=True,
                          use_scene_unit=False, apply_modifiers=True)


def review_mesh(original, destination):
    evaluated = original.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = bpy.data.meshes.new_from_object(evaluated)
    duplicate = bpy.data.objects.new(original.name + ' • preview', mesh)
    destination.objects.link(duplicate)
    return duplicate


select([holder])
for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        sp = area.spaces.active
        sp.clip_end = 5000
        sp.overlay.show_overlays = False
        sp.shading.color_type = 'MATERIAL'
        sp.shading.show_cavity = True
        sp.region_3d.view_rotation = Vector((-0.64,1,-0.44)).to_track_quat('-Z','Y')
        sp.region_3d.view_location = (0,31,114)
        sp.region_3d.view_distance = 385
        sp.region_3d.view_perspective = 'ORTHO'

badge_parts = collection('Logo plate')
plate = loft('Zipfizz logo plate', [badge_ring(z, PLATE_CLEARANCE) for z in (0, PLATE_THICKNESS)],
             badge_parts)
plate.data.materials.append(blue)
plate.data.materials.append(white)
export_stl(plate, 'Zipfizz-Logo-Plate-Blank.stl')

# The artwork includes the letters' counters and the hole in the circular emblem.
outlines = json.loads((ROOT / 'zipfizz-logo-outline.json').read_text())['contours']
curve = bpy.data.curves.new('Zipfizz lettering outlines', 'CURVE')
curve.dimensions = '2D'
curve.fill_mode = 'BOTH'
overlap = 0.1
curve.extrude = (LOGO_RELIEF + overlap) / 2
for outline in outlines:
    spline = curve.splines.new('POLY')
    spline.points.add(len(outline) - 1)
    for point, (x, y) in zip(spline.points, outline):
        point.co = (x, y, 0, 1)
    spline.use_cyclic_u = True
lettering = bpy.data.objects.new('Raised Zipfizz artwork', curve)
badge_parts.objects.link(lettering)
lettering.location.z = PLATE_THICKNESS + (LOGO_RELIEF - overlap) / 2
select([lettering])
bpy.ops.object.convert(target='MESH')
bm = bmesh.new()
bm.from_mesh(lettering.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(lettering.data)
bm.free()

union = plate.modifiers.new('Fuse raised logo to backing', 'BOOLEAN')
union.operation = 'UNION'
union.solver = 'EXACT'
union.object = lettering
select([plate])
bpy.ops.object.modifier_apply(modifier=union.name)
bpy.data.objects.remove(lettering, do_unlink=True)
for face in plate.data.polygons:
    face.material_index = int(any(plate.data.vertices[i].co.z > PLATE_THICKNESS + 0.001
                                  for i in face.vertices))
export_stl(plate, 'Zipfizz-Logo-Plate.stl')

# The downloaded plate lies flat. Its copy in the Blender assembly is seated in the recess.
plate.rotation_euler.x = badge_tilt
plate.location = badge_center - BADGE_DEPTH * badge_normal
select([holder])
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(FILES/'Zipfizz-Tower.blend'))
export_stl(holder,'Zipfizz-Tower.stl')

# A sloped back and underside follow the deeper bore to keep the test print small.
coupon = loft('One-socket fit test',
              [profile_ring(*s) for s in [(0,13,15,46,1.5), (18,13,1,46,1.5),
               (FIRST_Z-11,13,-11,32,1.5), (FIRST_Z+11,13,11,15,1.5)]], parts)
bevel(coupon,0.5)
pocket(coupon,'Fit test bore',mouths[1])
export_stl(coupon,'Zipfizz-Fit-Test.stl')

review = collection('Web preview')
model = review_mesh(holder,review)
# GLB uses metres. STL uses raw millimetres.
model.scale = (0.001,)*3
badge_model = review_mesh(plate, review)
badge_model.scale = model.scale
def glb(objects, filename):
    select(objects)
    bpy.ops.export_scene.gltf(filepath=str(DIST/filename),use_selection=True,
                              export_format='GLB',export_yup=True,export_animations=False)

badge_model.rotation_euler.x = math.pi / 2
glb([badge_model], 'logo-plate.glb')
badge_model.rotation_euler = plate.rotation_euler
badge_model.location = plate.location * 0.001
assembly = [model, badge_model]
glb(assembly,'tower.glb')
ivory = material('Natural tube', (0.86,0.83,0.71))
graphite = material('Ink band', (0.048,0.067,0.063))
caps = [material('Citrus',(0.66,0.84,0.15)),material('Tangerine',(0.98,0.32,0.054)),
        material('Berry',(0.48,0.17,0.42))]
tubes = []
for i,p in enumerate(mouths):
    # Measured outer envelope, with illustrative cap and label details.
    base = p - OUT*SOCKET_DEPTH
    radius = TUBE_DIAMETER / 2
    band_start = TUBE_LENGTH-19
    band_end = TUBE_LENGTH-15.5
    cap_start = TUBE_LENGTH-7
    profile = [(0,radius-0.6),(0.6,radius),(band_start,radius),(band_end,radius),
               (cap_start-2,radius),(cap_start-1.4,radius-0.5),
               (cap_start-0.5,radius-0.5),(cap_start,radius),
               (TUBE_LENGTH-0.7,radius),(TUBE_LENGTH,radius-0.6)]
    n=64
    tube = loft(f'Tube {i+1:02d}',circles(base,profile,n),review)
    for mat in [ivory, graphite, caps[i%3]]:
        tube.data.materials.append(mat)
    for face in tube.data.polygons:
        avg = sum((tube.data.vertices[j].co-base).dot(OUT) for j in face.vertices)/len(face.vertices)
        face.material_index = 2 if avg >= cap_start else (1 if band_start <= avg < band_end else 0)
        face.use_smooth = len(face.vertices)==4
    tube.scale = (0.001,)*3
    tubes.append(tube)
glb([*assembly,*tubes],'tower-loaded.glb')

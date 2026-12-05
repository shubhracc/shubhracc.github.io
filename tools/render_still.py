# Ray-traced still of a .glb with Blender Cycles (transparent background, soft
# shadow). Uses the CAD colours from colors.js, the same way the site does.
#
#   python render_still.py model.glb out.png --orbit 215 70 [--size 1200] [--samples 128] [--keep-colours]
#
# Needs Blender's Python module: pip install bpy  (Python 3.13 -> bpy 5.3)
import sys, math, re, argparse, colorsys, os
import bpy
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument("glb"); ap.add_argument("out")
ap.add_argument("--orbit", nargs=2, type=float, default=[35, 70], help="left-right and up-down angle, like the site")
ap.add_argument("--size", type=int, default=1200)
ap.add_argument("--samples", type=int, default=128)
ap.add_argument("--keep-colours", action="store_true")
ap.add_argument("--colors", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "colors.js"))
a = ap.parse_args()

# ---- CAD colours from colors.js ----
def load_cad_colours(path):
    txt = open(path).read()
    block = txt[txt.index("const CAD_COLORS"):]
    block = block[: block.index("};")]
    return {k: v for k, v in re.findall(r'(\w+):\s*"(#[0-9a-fA-F]{6})"', block)}
CAD = load_cad_colours(a.colors)
to_lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
to_srgb = lambda c: c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
def hex_lin(h): return [to_lin(int(h[i:i + 2], 16) / 255) for i in (1, 3, 5)]
def colour_name(r, g, b):  # same rules as main.js
    mx, mn = max(r, g, b), min(r, g, b); l = (mx + mn) / 2
    s = 0 if mx == mn else (mx - mn) / (1 - abs(2 * l - 1))
    if s < 0.18 or mx - mn < 0.06:
        return "white" if l > .88 else "lightgray" if l > .6 else "gray" if l > .33 else "darkgray" if l > .14 else "black"
    h = colorsys.rgb_to_hsv(r, g, b)[0] * 360
    if h < 15 or h >= 330: return "darkred" if l < .3 else "red"
    if h < 40: return "orange"
    if h < 70: return "yellow"
    if h < 170: return "green"
    if h < 255: return "lightblue" if l > .6 else "blue"
    if h < 290: return "purple"
    return "pink"

# ---- scene ----
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=a.glb)
for ob in list(bpy.data.objects):
    if ob.type == "MESH" and len(ob.data.polygons) == 0:  # CAD edge lines: not used in stills
        bpy.data.objects.remove(ob)
meshes = [o for o in bpy.data.objects if o.type == "MESH"]

for mat in bpy.data.materials:
    if not mat.use_nodes: continue
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not bsdf: continue
    if not a.keep_colours:
        r, g, b, al = bsdf.inputs["Base Color"].default_value
        name = colour_name(to_srgb(r), to_srgb(g), to_srgb(b))
        if name in CAD: bsdf.inputs["Base Color"].default_value = (*hex_lin(CAD[name]), al)
    # tiny rounded edges so highlights catch the corners, like a real part
    bev = nt.nodes.new("ShaderNodeBevel"); bev.inputs["Radius"].default_value = 0.0004; bev.samples = 6
    nt.links.new(bev.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.5

# bounds
pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
centre = (mn + mx) / 2; radius = (mx - mn).length / 2

# camera from the site's orbit angles (theta around vertical, phi from top)
th, ph = math.radians(a.orbit[0]), math.radians(a.orbit[1])
d_gltf = Vector((math.sin(ph) * math.sin(th), math.cos(ph), math.sin(ph) * math.cos(th)))
d = Vector((d_gltf.x, -d_gltf.z, d_gltf.y))
cam_data = bpy.data.cameras.new("cam"); cam_data.lens = 85
cam = bpy.data.objects.new("cam", cam_data); bpy.context.collection.objects.link(cam)
fov = 2 * math.atan(cam_data.sensor_width / (2 * cam_data.lens))
dist = radius / math.sin(fov / 2) * 1.02
cam.location = centre + d * dist
cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
bpy.context.scene.camera = cam

# lights: big soft key, fill, rim and a top light
def area(name, vec, power, size, tint=(1, 1, 1)):
    L = bpy.data.lights.new(name, "AREA"); L.energy = power * radius ** 2 * 55; L.size = size * radius; L.color = tint
    o = bpy.data.objects.new(name, L); bpy.context.collection.objects.link(o)
    o.location = centre + Vector(vec).normalized() * radius * 4
    o.rotation_euler = (centre - o.location).to_track_quat("-Z", "Y").to_euler()
right = d.cross(Vector((0, 0, 1))).normalized()
area("key", (-right * 1.0 + d * 0.8 + Vector((0, 0, 1.0))), 9, 3.0)
area("fill", (right * 1.2 + d * 0.6 + Vector((0, 0, 0.2))), 2.5, 4.0, (1, .97, .94))
area("rim", (-d * 1.0 + Vector((0, 0, 0.8))), 7, 2.0)
area("top", (0, 0, 1), 3, 4.0)
world = bpy.data.worlds.new("w"); world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.6, 0.6, 0.62, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.12
bpy.context.scene.world = world

# floor that only catches the shadow
bpy.ops.mesh.primitive_plane_add(size=radius * 30, location=(centre.x, centre.y, mn.z))
bpy.context.active_object.is_shadow_catcher = True

sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"
sc.cycles.samples = a.samples; sc.cycles.use_denoising = True
sc.render.film_transparent = True
sc.render.resolution_x = sc.render.resolution_y = a.size
sc.view_settings.view_transform = "AgX"
try: sc.view_settings.look = "AgX - Punchy"
except Exception: pass
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
sc.render.filepath = os.path.abspath(a.out)
bpy.ops.render.render(write_still=True)
print("wrote", a.out)

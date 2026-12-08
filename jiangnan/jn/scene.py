"""江南十二境 · 场景/渲染设置与公共材质表。"""
import bpy
import math
from . import mats as M
from .core import srgb

FPS = 24
DURATION = 27.144
N_FRAMES = 651  # 0..650


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    M._cache.clear()
    M.build_globals()
    M.build_world(sc)
    return sc


def setup_render(sc, w=1280, h=720, spp=20, mb=True, fast_gi=True, thr=0.05):
    sc.render.engine = 'CYCLES'
    c = sc.cycles
    c.device = 'CPU'; c.samples = spp
    c.use_adaptive_sampling = True; c.adaptive_threshold = thr; c.adaptive_min_samples = max(4, spp // 3)
    c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_prefilter = 'FAST'; c.denoising_quality = 'HIGH'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.max_bounces = 5; c.diffuse_bounces = 2; c.glossy_bounces = 3; c.transmission_bounces = 3
    c.transparent_max_bounces = 10; c.volume_bounces = 0
    c.sample_clamp_indirect = 3.0; c.sample_clamp_direct = 0.0
    c.caustics_reflective = False; c.caustics_refractive = False
    c.blur_glossy = 0.6
    c.use_light_tree = False; c.light_sampling_threshold = 0.03   # 灯少（<20）：均匀采样比光源树更快
    if fast_gi:
        c.use_fast_gi = True; c.fast_gi_method = 'REPLACE'; c.ao_bounces_render = 1
        sc.world.light_settings.distance = 12.0; sc.world.light_settings.ao_factor = 1.0
    c.volume_step_rate = 2.0; c.volume_max_steps = 96
    r = sc.render
    r.resolution_x = w; r.resolution_y = h; r.resolution_percentage = 100
    r.fps = FPS; r.use_persistent_data = True
    r.use_motion_blur = mb; r.motion_blur_shutter = 0.5
    r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGB'; r.image_settings.color_depth = '16'
    r.image_settings.compression = 15
    r.film_transparent = False
    r.threads_mode = 'AUTO'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = 0.0; sc.view_settings.gamma = 1.0
    sc.frame_start = 0; sc.frame_end = N_FRAMES - 1
    sc.unit_settings.system = 'METRIC'


def arch_mats(variant=0):
    """按 arch.py 的材质槽顺序返回材质表（与木雕机关同一套木/铜/金质感）。"""
    col = [('#3a110b', '#6e2616'), ('#2a120a', '#58301a'), ('#44140c', '#7a2c18'), ('#26150d', '#4c2c18')][variant % 4]
    return [
        M.tile('JN_Tile'),
        M.simple('JN_Ridge', '#14181a', rough=0.32, spec=0.7),
        M.wood('JN_WoodArch', '#1c0e07', '#47281a', scale=3.0, rough=0.4, coat=0.35),
        M.wood(f'JN_Column{variant % 4}', col[0], col[1], scale=2.0, rough=0.32, stretch=(4, 4, 0.3), coat=0.55),
        M.plaster('JN_Plaster'),
        M.stone('JN_Stone'),
        M.paper_window('JN_PaperWin'),
        M.wood('JN_Latt', '#190c06', '#3c2114', scale=6.0, rough=0.38, coat=0.4),
        M.simple('JN_Gold', '#c9a45c', rough=0.26, metal=1.0),
        M.simple('JN_Dark', '#0d0f10', rough=0.7),
    ]


def bridge_mats():
    m = arch_mats()
    m[1] = M.stone('JN_StoneTrim', color='#8d908a', brick=None, wet=0.55, moss=0.35, scale=1.6)
    m[5] = M.stone('JN_StoneBridge', color='#7c807a', brick=(0.92, 0.34), wet=0.6, axis='yz', moss=0.4)
    return m


def add_camera(sc, loc=(0, -10, 3), look=(0, 0, 1), lens=35.0):
    from mathutils import Vector
    cam = bpy.data.cameras.new('Cam'); ob = bpy.data.objects.new('Cam', cam)
    sc.collection.objects.link(ob); sc.camera = ob
    cam.lens = lens; cam.sensor_width = 36.0; cam.clip_start = 0.05; cam.clip_end = 5000
    look_at(ob, loc, look)
    return ob


def look_at(ob, loc, target, roll=0.0):
    from mathutils import Vector, Matrix
    loc = Vector(loc); d = (Vector(target) - loc).normalized()
    q = d.to_track_quat('-Z', 'Y')
    ob.rotation_mode = 'QUATERNION'
    if roll:
        q = q @ Matrix.Rotation(roll, 4, 'Z').to_quaternion()
    ob.location = loc; ob.rotation_quaternion = q


def add_sun(sc, energy=1.5, elev=40, azim=220, angle=20, color=(1, 0.97, 0.92)):
    l = bpy.data.lights.new('Sun', 'SUN'); l.energy = energy; l.angle = math.radians(angle); l.color = color
    ob = bpy.data.objects.new('Sun', l); sc.collection.objects.link(ob)
    e = math.radians(elev); a = math.radians(azim)
    from mathutils import Vector
    d = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))  # 指向太阳
    ob.rotation_mode = 'QUATERNION'; ob.rotation_quaternion = d.to_track_quat('Z', 'Y')
    return ob


def render_still(sc, path, frame=None):
    if frame is not None: sc.frame_set(frame)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)

"""江南十二境 · 程序化 PBR 材质库 + 全局烟雨雾系统。

所有材质末端都经过 JN_Fog 节点组：按相机距离与高度做解析高度雾，
雾参数（浓度/高度/颜色/虚空遮罩）由时间轴统一驱动。
"""
import bpy
import math
from .core import srgb

PAL = dict(
    mist='#aebfbb', mist_hi='#cfdad6', ink='#07090a', dai='#2a443d', jade='#6fa08c', moon='#d9e5e1',
    wood='#2c1a10', wood_hi='#5a3a22', bronze='#7d5f33', gold='#c9a45c',
    azurite='#2d5b7c', malachite='#3c8a70', ochre='#8a7a4f',
    tile='#22282b', plaster='#dedcd2', stone='#888b85', column='#4a2318',
)
_cache = {}


NOISE_MAX_DETAIL = 3.0


class NT:
    """节点树小型 DSL。"""

    def __init__(self, tree):
        self.t = tree; self.nodes = tree.nodes; self.links = tree.links

    def set(self, sock, v):
        if v is None: return
        if isinstance(v, bpy.types.NodeSocket): self.links.new(v, sock)
        elif isinstance(v, bpy.types.Node): self.links.new(v.outputs[0], sock)
        else:
            try: sock.default_value = v
            except Exception:
                if isinstance(v, (int, float)): sock.default_value = (v, v, v) if len(sock.default_value) == 3 else (v, v, v, 1)
                elif len(v) == 3 and len(sock.default_value) == 4: sock.default_value = (*v, 1)
                else: sock.default_value = v[:len(sock.default_value)]

    def n(self, typ, _in=None, **props):
        nd = self.nodes.new(typ)
        for k, v in props.items(): setattr(nd, k, v)
        if _in:
            for k, v in _in.items(): self.set(nd.inputs[k], v)
        return nd

    def math(self, op, a, b=None, c=None, clamp=False):
        nd = self.n('ShaderNodeMath', operation=op, use_clamp=clamp)
        self.set(nd.inputs[0], a)
        if b is not None: self.set(nd.inputs[1], b)
        if c is not None: self.set(nd.inputs[2], c)
        return nd.outputs[0]

    def vmath(self, op, a, b=None, scale=None):
        nd = self.n('ShaderNodeVectorMath', operation=op)
        self.set(nd.inputs[0], a)
        if b is not None: self.set(nd.inputs[1], b)
        if scale is not None: self.set(nd.inputs[3], scale)
        return nd.outputs[1] if op in ('LENGTH', 'DOT_PRODUCT', 'DISTANCE') else nd.outputs[0]

    def mix(self, fac, a, b, blend='MIX'):
        nd = self.n('ShaderNodeMix', data_type='RGBA', blend_type=blend)
        self.set(nd.inputs[0], fac); self.set(nd.inputs[6], a); self.set(nd.inputs[7], b)
        return nd.outputs[2]

    def mixf(self, fac, a, b):
        nd = self.n('ShaderNodeMix', data_type='FLOAT')
        self.set(nd.inputs[0], fac); self.set(nd.inputs[2], a); self.set(nd.inputs[3], b)
        return nd.outputs[0]

    def ramp(self, fac, stops, interp='LINEAR'):
        nd = self.n('ShaderNodeValToRGB'); cr = nd.color_ramp; cr.interpolation = interp
        while len(cr.elements) < len(stops): cr.elements.new(0.5)
        for e, (p, c) in zip(cr.elements, stops):
            e.position = p; e.color = c if len(c) == 4 else (*c, 1)
        self.set(nd.inputs[0], fac)
        return nd.outputs[0]

    def maprange(self, v, a, b, c=0.0, d=1.0, interp='LINEAR', clamp=True):
        nd = self.n('ShaderNodeMapRange', interpolation_type=interp, clamp=clamp)
        self.set(nd.inputs[0], v); self.set(nd.inputs[1], a); self.set(nd.inputs[2], b)
        self.set(nd.inputs[3], c); self.set(nd.inputs[4], d)
        return nd.outputs[0]

    def sep(self, v):
        nd = self.n('ShaderNodeSeparateXYZ'); self.set(nd.inputs[0], v); return nd.outputs

    def comb(self, x=0.0, y=0.0, z=0.0):
        nd = self.n('ShaderNodeCombineXYZ'); self.set(nd.inputs[0], x); self.set(nd.inputs[1], y); self.set(nd.inputs[2], z)
        return nd.outputs[0]

    def mapping(self, v, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
        nd = self.n('ShaderNodeMapping'); self.set(nd.inputs[0], v)
        nd.inputs[1].default_value = loc; nd.inputs[2].default_value = rot; nd.inputs[3].default_value = scale
        return nd.outputs[0]

    def noise(self, v, scale=5.0, detail=4.0, rough=0.55, w=None, dist=0.0, col=False):
        nd = self.n('ShaderNodeTexNoise', noise_dimensions='4D' if w is not None else '3D')
        self.set(nd.inputs['Vector'], v); nd.inputs['Scale'].default_value = scale
        nd.inputs['Detail'].default_value = min(detail, NOISE_MAX_DETAIL); nd.inputs['Roughness'].default_value = rough
        nd.inputs['Distortion'].default_value = dist
        if w is not None: self.set(nd.inputs['W'], w)
        return nd.outputs[1] if col else nd.outputs[0]

    def voronoi(self, v, scale=5.0, feature='F1', dim='3D', rand=1.0):
        nd = self.n('ShaderNodeTexVoronoi', feature=feature, voronoi_dimensions=dim)
        self.set(nd.inputs['Vector'], v); nd.inputs['Scale'].default_value = scale
        nd.inputs['Randomness'].default_value = rand
        return nd

    def bump(self, height, strength=0.3, dist=1.0, normal=None):
        nd = self.n('ShaderNodeBump'); self.set(nd.inputs['Height'], height)
        nd.inputs['Strength'].default_value = strength; nd.inputs['Distance'].default_value = dist
        if normal is not None: self.set(nd.inputs['Normal'], normal)
        return nd.outputs[0]

    def group(self, name, _in=None):
        nd = self.n('ShaderNodeGroup'); nd.node_tree = bpy.data.node_groups[name]
        if _in:
            for k, v in _in.items(): self.set(nd.inputs[k], v)
        return nd


# ----------------------------------------------------------------- 全局节点组
def build_globals():
    """创建 JN_Time 与 JN_Fog 节点组。

    两者都不含任何 K 帧：时间取自物体 color.alpha（Object Info），雾参数由摄影机世界坐标实时算出（公式见 atmos.py）。
    这样整部影片渲染期间着色器保持不变，Cycles 不必逐帧重编译并重新同步全部几何。"""
    from . import atmos as AT
    # --- 时间
    g = bpy.data.node_groups.new('JN_Time', 'ShaderNodeTree')
    g.interface.new_socket(name='Time', in_out='OUTPUT', socket_type='NodeSocketFloat')
    t = NT(g); o = t.n('NodeGroupOutput'); oi = t.n('ShaderNodeObjectInfo')
    t.links.new(t.math('MULTIPLY', oi.outputs['Alpha'], AT.TIME_SCALE), o.inputs[0])

    # --- 雾
    g = bpy.data.node_groups.new('JN_Fog', 'ShaderNodeTree')
    g.interface.new_socket(name='Shader', in_out='INPUT', socket_type='NodeSocketShader')
    s = g.interface.new_socket(name='Dev', in_out='INPUT', socket_type='NodeSocketFloat'); s.default_value = 0.0
    g.interface.new_socket(name='Shader', in_out='OUTPUT', socket_type='NodeSocketShader')
    t = NT(g)
    gi = t.n('NodeGroupInput'); go = t.n('NodeGroupOutput')
    sm = lambda x, a, b: t.maprange(x, a, b, 0.0, 1.0, 'SMOOTHSTEP')
    inv = lambda x: t.math('SUBTRACT', 1.0, x)
    mul = lambda a, b: t.math('MULTIPLY', a, b)
    add = lambda a, b: t.math('ADD', a, b)
    # 摄影机世界坐标（对任意光线类型都成立）
    vt = t.n('ShaderNodeVectorTransform', vector_type='POINT', convert_from='CAMERA', convert_to='WORLD'); vt.inputs['Vector'].default_value = (0, 0, 0)
    cx, cy, cz = t.sep(vt.outputs[0])
    rc = t.math('SQRT', add(mul(cx, cx), mul(cy, cy)))
    near0 = inv(sm(rc, 40.0, 100.0))
    void = mul(sm(cz, AT.GATE_Z - 4, AT.GATE_Z + 1.8), near0)
    devmute = mul(sm(cz, 41.0, AT.GATE_Z), near0)
    m = mul(sm(cz, 3.5, 9.0), sm(rc, 112.0, 124.0))
    hi = t.math('EXPONENT', t.math('DIVIDE', t.math('MAXIMUM', t.math('SUBTRACT', cz, 20.0), 0.0), -45.0))
    up = sm(cz, 60.0, 280.0); far = sm(rc, 170.0, 520.0); outz = sm(rc, 135.0, 165.0)
    mhi = mul(m, hi)
    rho = add(add(AT.RHO0, mul(devmute, AT.RHO_GATE)), mul(mhi, AT.RHO_MIST))
    mup = mul(m, up)
    h0 = t.math('SUBTRACT', t.math('SUBTRACT', 60.0, mul(m, 37.0)), mul(mup, 17.0))
    H = add(t.math('SUBTRACT', 25.0, mul(m, 20.5)), mul(mup, 2.0))
    rhou = mul(sm(rc, 250.0, 500.0), 0.00036)
    suna = mul(t.math('SUBTRACT', add(0.75, mul(mhi, 0.15)), mul(far, 0.2)), inv(devmute))
    fa = mul(sm(cx, 48.0, 58.0), inv(outz)); fb = t.math('MAXIMUM', sm(cx, 100.0, 108.0), outz)
    col = t.mix(fb, t.mix(fa, srgb(AT.C_LAKE), srgb(AT.C_CANAL)), srgb(AT.C_GARDEN))
    col = t.mix(mul(m, t.math('MINIMUM', mul(hi, 1.2), 1.0)), col, srgb(AT.C_MIST))
    col = t.mix(far, col, srgb(AT.C_FAR))
    col = t.mix(devmute, col, srgb(AT.C_GATE))
    gate_r = 2.4; gate_z = AT.GATE_Z

    geo = t.n('ShaderNodeNewGeometry'); cam = t.n('ShaderNodeCameraData')
    P = t.sep(geo.outputs['Position']); d = cam.outputs['View Distance']
    # 自摄影机指向着色点的单位方向（不依赖光线类型）
    Vx = t.math('DIVIDE', t.math('SUBTRACT', P[0], cx), d); Vy = t.math('DIVIDE', t.math('SUBTRACT', P[1], cy), d); Vz = t.math('DIVIDE', t.math('SUBTRACT', P[2], cz), d)

    def softplus(z):
        x = t.math('DIVIDE', t.math('SUBTRACT', h0, z), H)
        e = t.math('LOGARITHM', t.math('ADD', 1.0, t.math('EXPONENT', t.math('MINIMUM', x, 30.0))), math.e)
        return t.math('MAXIMUM', x, e)

    spc = softplus(cz); spp = softplus(P[2])
    dz = t.math('SUBTRACT', P[2], cz); adz = t.math('ABSOLUTE', dz)
    den = t.math('MULTIPLY', t.math('SIGN', dz), t.math('MAXIMUM', adz, 0.05))
    ratio = t.math('DIVIDE', t.math('MULTIPLY', H, t.math('SUBTRACT', spc, spp)), den)
    zm = t.math('MULTIPLY', t.math('ADD', P[2], cz), 0.5)
    xm = t.math('DIVIDE', t.math('SUBTRACT', h0, zm), H)
    dmid = t.math('DIVIDE', 1.0, t.math('ADD', 1.0, t.math('EXPONENT', t.math('MULTIPLY', t.n('ShaderNodeClamp', {0: xm, 1: -30.0, 2: 30.0}).outputs[0], -1.0))))
    w = t.maprange(adz, 0.05, 0.6, 0.0, 1.0, 'SMOOTHSTEP')
    avg = t.mixf(w, dmid, t.n('ShaderNodeClamp', {0: ratio, 1: 0.0, 2: 1.0}).outputs[0])
    tau = t.math('MULTIPLY', d, t.math('ADD', t.math('MULTIPLY', rho, avg), rhou))
    dev = gi.outputs['Dev']
    tau = t.math('MULTIPLY', tau, t.math('SUBTRACT', 1.0, t.math('MULTIPLY', dev, devmute)))
    fog = t.math('SUBTRACT', 1.0, t.math('EXPONENT', t.math('MULTIPLY', tau, -1.0)))
    # 虚空门洞遮罩（第一幕：只有透过月洞门的视线才看得见下方世界）
    sden = t.math('MINIMUM', dz, -0.01)
    k = t.math('DIVIDE', t.math('SUBTRACT', gate_z, cz), sden)      # 视线与门洞平面交点的参数（沿 P-c）
    hx = t.math('ADD', cx, t.math('MULTIPLY', t.math('SUBTRACT', P[0], cx), k)); hy = t.math('ADD', cy, t.math('MULTIPLY', t.math('SUBTRACT', P[1], cy), k))
    rr = t.math('SQRT', t.math('ADD', t.math('MULTIPLY', hx, hx), t.math('MULTIPLY', hy, hy)))
    inside = t.math('SUBTRACT', 1.0, t.maprange(rr, gate_r - 0.12, gate_r, 0.0, 1.0, 'SMOOTHSTEP'))
    voidk = t.math('MULTIPLY', t.math('MULTIPLY', void, t.math('SUBTRACT', 1.0, dev)), t.math('SUBTRACT', 1.0, inside))
    fogf = t.mixf(voidk, fog, 1.0)
    # 逆光方向的暖色散射（夕照穿雾）
    sg = t.math('POWER', t.math('MAXIMUM', add(add(mul(Vx, AT.SUN_DIR[0]), mul(Vy, AT.SUN_DIR[1])), mul(Vz, AT.SUN_DIR[2])), 0.0), 3.0)
    colm = t.mix(t.math('MULTIPLY', sg, suna, clamp=True), col, srgb(AT.C_SUN))
    colf = t.mix(voidk, colm, (0, 0, 0, 1))
    em = t.n('ShaderNodeEmission', {'Color': colf, 'Strength': 1.0})
    mx = t.n('ShaderNodeMixShader', {0: fogf, 1: gi.outputs['Shader'], 2: em.outputs[0]})
    t.links.new(mx.outputs[0], go.inputs[0])
    return g


def build_world(scene):
    w = bpy.data.worlds.new('JN_World'); scene.world = w
    try: w.use_nodes = True
    except Exception: pass
    t = NT(w.node_tree); t.nodes.clear()
    out = t.n('ShaderNodeOutputWorld')
    tc = t.n('ShaderNodeTexCoord'); d = t.sep(tc.outputs['Generated'])
    lp = t.n('ShaderNodeLightPath')

    def rgb(name, c):
        nd = t.n('ShaderNodeRGB'); nd.name = name; nd.outputs[0].default_value = c; return nd.outputs[0]

    def val(name, v):
        nd = t.n('ShaderNodeValue'); nd.name = name; nd.outputs[0].default_value = v; return nd.outputs[0]

    sky_h = rgb('sky_h', srgb(PAL['mist'])); sky_z = rgb('sky_z', srgb(PAL['mist_hi']))
    up = t.maprange(d[2], 0.0, 0.7, 0.0, 1.0, 'SMOOTHSTEP')
    camc = t.mix(up, sky_h, sky_z)
    # 终幕背光晕
    halo_c = rgb('halo_color', srgb('#3c5a5c')); halo_s = val('halo_strength', 0.0)
    hd = t.n('ShaderNodeCombineXYZ'); hd.name = 'halo_dir'; hd.inputs[0].default_value = 0.4; hd.inputs[1].default_value = 0.85; hd.inputs[2].default_value = -0.1
    dot = t.vmath('DOT_PRODUCT', t.vmath('NORMALIZE', tc.outputs['Generated']), t.vmath('NORMALIZE', hd.outputs[0]))
    hal = t.math('POWER', t.math('MAXIMUM', dot, 0.0), 3.0)
    camc = t.mix(t.math('MULTIPLY', hal, halo_s, clamp=True), camc, halo_c, 'ADD')
    sunc = rgb('fog_sun_color', srgb('#d9a56a')); suna = val('fog_sun_amount', 0.0)
    sdir = t.n('ShaderNodeCombineXYZ'); sdir.name = 'sun_dir'; sdir.inputs[0].default_value = -0.75; sdir.inputs[1].default_value = -0.5; sdir.inputs[2].default_value = 0.3
    sdot = t.vmath('DOT_PRODUCT', t.vmath('NORMALIZE', tc.outputs['Generated']), t.vmath('NORMALIZE', sdir.outputs[0]))
    sglow = t.math('POWER', t.math('MAXIMUM', sdot, 0.0), 3.0)
    camc = t.mix(t.math('MULTIPLY', sglow, suna, clamp=True), camc, sunc)
    lc = rgb('light_color', srgb('#bcd0d6')); ls = val('light_strength', 1.0)
    grad = t.maprange(d[2], -0.3, 0.9, 0.25, 1.25)
    bg_cam = t.n('ShaderNodeBackground', {'Color': camc, 'Strength': 1.0})
    bg_l = t.n('ShaderNodeBackground', {'Color': lc, 'Strength': t.math('MULTIPLY', ls, grad)})
    mx = t.n('ShaderNodeMixShader', {0: lp.outputs['Is Camera Ray'], 1: bg_l.outputs[0], 2: bg_cam.outputs[0]})
    t.links.new(mx.outputs[0], out.inputs['Surface'])
    return w


# ----------------------------------------------------------------- 材质构造
def _new(name):
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    t = NT(m.node_tree); t.nodes.clear()
    return m, t


def _finish(m, t, shader, dev=0.0, fog=True, disp=None):
    out = t.n('ShaderNodeOutputMaterial')
    if fog:
        f = t.group('JN_Fog', {'Shader': shader, 'Dev': dev})
        t.links.new(f.outputs[0], out.inputs['Surface'])
    else:
        t.links.new(shader, out.inputs['Surface'])
    if disp is not None: t.links.new(disp, out.inputs['Displacement'])
    return m


def _pbsdf(t, **kw):
    b = t.n('ShaderNodeBsdfPrincipled')
    for k, v in kw.items(): t.set(b.inputs[k], v)
    return b


def cached(fn):
    def wrap(*a, **k):
        key = (fn.__name__, a, tuple(sorted(k.items())))
        if key not in _cache: _cache[key] = fn(*a, **k)
        return _cache[key]
    return wrap


@cached
def simple(name, color, rough=0.6, metal=0.0, dev=0.0, emit=0.0, spec=0.5, var=0.0):
    m, t = _new(name)
    c = srgb(color) if isinstance(color, str) else color
    base = c
    if var:
        oi = t.n('ShaderNodeObjectInfo')
        hs = t.n('ShaderNodeHueSaturation', {'Color': c})
        t.set(hs.inputs['Hue'], t.maprange(oi.outputs['Random'], 0, 1, 0.5 - var * 0.25, 0.5 + var * 0.25))
        t.set(hs.inputs['Value'], t.maprange(oi.outputs['Random'], 0, 1, 1 - var, 1 + var))
        base = hs.outputs[0]
    b = _pbsdf(t, **{'Base Color': base, 'Roughness': rough, 'Metallic': metal, 'Specular IOR Level': spec})
    if emit:
        b.inputs['Emission Color'].default_value = c; b.inputs['Emission Strength'].default_value = emit
    return _finish(m, t, b.outputs[0], dev)


@cached
def wood(name, c1='#2c1a10', c2='#5a3a22', scale=1.0, rough=0.5, dev=0.0, polar=False, wear=0.0, stretch=(1, 1, 0.07), coat=0.3):
    """木材：沿纹理方向拉伸的噪声年轮 + 细腻凹凸。polar=True 时纹理沿圆环周向。"""
    m, t = _new(name)
    tc = t.n('ShaderNodeTexCoord'); p = tc.outputs['Object']
    if polar:
        x, y, z = t.sep(p)
        ang = t.math('ARCTAN2', y, x); r = t.math('SQRT', t.math('ADD', t.math('MULTIPLY', x, x), t.math('MULTIPLY', y, y)))
        p = t.comb(t.math('MULTIPLY', ang, 0.9), r, z)
        v = t.mapping(p, scale=(0.5 * scale, 6.0 * scale, 6.0 * scale))
    else:
        v = t.mapping(p, scale=tuple(s * scale for s in stretch))
    n1 = t.noise(v, 9.0, 6.0, 0.6, dist=0.6)
    n2 = t.noise(v, 55.0, 3.0, 0.5)
    wv = t.n('ShaderNodeTexWave', {'Vector': v, 'Scale': 3.0, 'Distortion': 6.0, 'Detail': 3.0, 'Detail Scale': 2.0}, wave_type='RINGS')
    f = t.math('ADD', t.math('MULTIPLY', n1, 0.65), t.math('MULTIPLY', wv.outputs['Factor'], 0.35))
    col = t.ramp(f, [(0.25, srgb(c1)), (0.75, srgb(c2))])
    col = t.mix(t.math('MULTIPLY', n2, 0.25), col, srgb(c1), 'MULTIPLY')
    rg = t.maprange(n1, 0.3, 0.8, rough + 0.12, rough - 0.1)
    if wear:
        geo = t.n('ShaderNodeNewGeometry')
        edge = t.maprange(geo.outputs['Pointiness'], 0.54, 0.66, 0.0, 1.0, 'SMOOTHSTEP')
        cav = t.maprange(geo.outputs['Pointiness'], 0.38, 0.48, 1.0, 0.0, 'SMOOTHSTEP')
        col = t.mix(t.math('MULTIPLY', edge, wear), col, srgb('#7a5332'))
        col = t.mix(t.math('MULTIPLY', cav, 0.7), col, srgb('#0c0705'))
    h = t.math('ADD', t.math('MULTIPLY', f, 0.6), t.math('MULTIPLY', n2, 0.4))
    b = _pbsdf(t, **{'Base Color': col, 'Roughness': rg, 'Normal': t.bump(h, 0.25, 0.02), 'Coat Weight': coat, 'Coat Roughness': 0.22})
    return _finish(m, t, b.outputs[0], dev)


@cached
def bronze(name='JN_Bronze', dev=0.0, base='#7d5f33', patina=0.55):
    m, t = _new(name)
    tc = t.n('ShaderNodeTexCoord'); p = tc.outputs['Object']
    n1 = t.noise(p, 2.2, 5.0, 0.6); n2 = t.noise(p, 30.0, 3.0, 0.6)
    geo = t.n('ShaderNodeNewGeometry')
    cav = t.maprange(geo.outputs['Pointiness'], 0.40, 0.50, 1.0, 0.0, 'SMOOTHSTEP')
    pm = t.maprange(t.math('ADD', n1, t.math('MULTIPLY', cav, 0.35)), 0.52, 0.72, 0.0, patina, 'SMOOTHSTEP')
    col = t.mix(pm, srgb(base), srgb('#3f7366'))
    col = t.mix(t.math('MULTIPLY', n2, 0.3), col, srgb('#2a1c0c'), 'MULTIPLY')
    metal = t.math('SUBTRACT', 1.0, t.math('MULTIPLY', pm, 0.8))
    rough = t.maprange(n1, 0.3, 0.75, 0.28, 0.6)
    b = _pbsdf(t, **{'Base Color': col, 'Metallic': metal, 'Roughness': rough, 'Normal': t.bump(n2, 0.15, 0.01)})
    return _finish(m, t, b.outputs[0], dev)


@cached
def tile(name='JN_Tile', color='#1b2226', dev=0.0, rough=0.3):
    """黛瓦（瓦垄为真实几何）：深青黑釉面 + 沿坡搭接线 + 苔痕。"""
    m, t = _new(name)
    tc = t.n('ShaderNodeTexCoord'); p = tc.outputs['Object']; x, y, z = t.sep(p)
    n1 = t.noise(p, 2.5, 5.0, 0.6); n2 = t.noise(p, 45.0, 2.0)
    course = t.math('FRACT', t.math('DIVIDE', z, 0.085))
    edge = t.maprange(course, 0.0, 0.12, 1.0, 0.0)
    col = t.mix(t.maprange(n1, 0.35, 0.75), srgb(color), srgb('#34424a'))
    col = t.mix(t.maprange(n1, 0.64, 0.8, 0.0, 0.45, 'SMOOTHSTEP'), col, srgb('#33453a'))
    col = t.mix(t.math('MULTIPLY', edge, 0.5), col, srgb('#07090a'))
    rg = t.maprange(n2, 0.3, 0.7, rough - 0.06, rough + 0.14)
    h = t.math('ADD', t.math('MULTIPLY', course, 0.6), t.math('MULTIPLY', n2, 0.15))
    b = _pbsdf(t, **{'Base Color': col, 'Roughness': rg, 'Normal': t.bump(h, 0.35, 0.02), 'Coat Weight': 0.35, 'Coat Roughness': 0.15})
    return _finish(m, t, b.outputs[0], dev)


@cached
def plaster(name='JN_Plaster', color='#e9e6da'):
    """粉墙：雨痕、墙脚潮湿、细微斑驳。"""
    m, t = _new(name)
    tc = t.n('ShaderNodeTexCoord'); p = tc.outputs['Object']; geo = t.n('ShaderNodeNewGeometry')
    wp = geo.outputs['Position']
    streak = t.noise(t.mapping(wp, scale=(2.2, 2.2, 0.12)), 3.0, 5.0, 0.7)
    blot = t.noise(wp, 0.7, 4.0, 0.6)
    z = t.sep(p)[2]
    damp = t.maprange(z, 0.0, 1.4, 1.0, 0.0, 'SMOOTHSTEP')
    col = t.mix(t.maprange(streak, 0.5, 0.85, 0.0, 0.22), srgb(color), srgb('#9aa29b'))
    col = t.mix(t.maprange(blot, 0.55, 0.85, 0.0, 0.14), col, srgb('#b9b6a4'))
    col = t.mix(t.math('MULTIPLY', damp, t.maprange(blot, 0.3, 0.8, 0.05, 0.5)), col, srgb('#6f7b68'))
    b = _pbsdf(t, **{'Base Color': col, 'Roughness': t.maprange(streak, 0.3, 0.8, 0.75, 0.5), 'Normal': t.bump(t.noise(wp, 18.0, 3.0), 0.12, 0.01)})
    return _finish(m, t, b.outputs[0])


@cached
def stone(name='JN_Stone', color='#888b85', brick=(1.1, 0.42), wet=0.5, scale=1.0, moss=0.3, axis='xz', damp=1.0):
    """石材：细灰缝条石（逐块色差）、雨痕、近水返潮与苔痕。brick=None 时为整块凿石。"""
    m, t = _new(name)
    tc = t.n('ShaderNodeTexCoord'); p = tc.outputs['Object']
    n1 = t.noise(p, 1.6 * scale, 3.0, 0.65); n2 = t.noise(p, 26.0 * scale, 2.0, 0.6)
    col = t.mix(t.maprange(n1, 0.3, 0.75), srgb(color), t.mix(0.55, srgb(color), srgb('#4b4f4b')))
    h = t.math('MULTIPLY', n2, 0.3)
    x, y, z = t.sep(p)
    if brick:
        if axis == 'xz': bp = t.comb(t.math('ADD', x, y), z, 0.0)
        elif axis == 'xy': bp = t.comb(x, y, 0.0)
        else: bp = t.comb(y, z, 0.0)
        br = t.n('ShaderNodeTexBrick', {'Vector': bp, 'Color1': (1, 1, 1, 1), 'Color2': (0.7, 0.72, 0.7, 1), 'Mortar': (0.34, 0.33, 0.31, 1),
                                        'Scale': 1.0, 'Mortar Size': 0.007, 'Mortar Smooth': 0.5, 'Bias': 0.0, 'Brick Width': brick[0], 'Row Height': brick[1]})
        col = t.mix(1.0, col, br.outputs['Color'], 'MULTIPLY')
        h = t.math('ADD', h, t.math('MULTIPLY', br.outputs['Factor'], -0.7))
    streak = t.noise(t.mapping(p, scale=(3.0, 3.0, 0.16)), 2.0, 2.0, 0.6)
    col = t.mix(t.maprange(streak, 0.42, 0.72, 0.0, 0.42, 'SMOOTHSTEP'), col, t.mix(1.0, col, srgb('#3a3d3b'), 'MULTIPLY'))
    geo = t.n('ShaderNodeNewGeometry'); nz = t.sep(geo.outputs['Normal'])[2]
    low = t.maprange(z, 0.1, 1.5, damp, 0.0, 'SMOOTHSTEP')
    mossm = t.math('MULTIPLY', t.maprange(n1, 0.5, 0.72, 0.0, 1.0, 'SMOOTHSTEP'), t.maprange(nz, 0.2, 0.9, 0.3, 1.0))
    mossm = t.math('MAXIMUM', t.math('MULTIPLY', mossm, moss), t.math('MULTIPLY', low, t.maprange(n1, 0.35, 0.6, 0.15, 0.75)))
    col = t.mix(mossm, col, srgb('#33492c'))
    col = t.mix(t.math('MULTIPLY', low, 0.45), col, t.mix(1.0, col, srgb('#555a58'), 'MULTIPLY'))
    rough = t.math('SUBTRACT', t.maprange(n1, 0.3, 0.8, 0.75 - wet * 0.5, 0.85 - wet * 0.3), t.math('MULTIPLY', low, 0.2))
    b = _pbsdf(t, **{'Base Color': col, 'Roughness': rough, 'Normal': t.bump(h, 0.45, 0.02)})
    return _finish(m, t, b.outputs[0])


def _rain_rings(t, pos, time, scale, strength=1.0):
    """雨滴涟漪高度场：Voronoi 细胞内随时间扩散的同心环。"""
    vo = t.voronoi(pos, scale, dim='2D')
    d = vo.outputs['Distance']; rnd = t.sep(vo.outputs['Color'])[0]
    ph = t.math('FRACT', t.math('ADD', t.math('MULTIPLY', time, 0.9), t.math('MULTIPLY', rnd, 7.31)))
    rr = t.math('MULTIPLY', ph, 0.55)
    x = t.math('SUBTRACT', d, rr)
    env = t.math('MULTIPLY', t.maprange(t.math('ABSOLUTE', x), 0.0, 0.09, 1.0, 0.0, 'SMOOTHSTEP'), t.math('SUBTRACT', 1.0, ph))
    env = t.math('MULTIPLY', env, t.maprange(rnd, 0.35, 0.5, 0.0, 1.0))
    return t.math('MULTIPLY', t.math('MULTIPLY', t.math('SINE', t.math('MULTIPLY', x, 70.0)), env), strength)


@cached
def water(name='JN_Water', deep='#14302d', shallow='#35574d', rough=0.035, ripple=1.0, rain=1.0, rain_scale=1.3, flow=(0.0, 0.0), static=False):
    m, t = _new(name)
    geo = t.n('ShaderNodeNewGeometry'); wp = geo.outputs['Position']
    time = 3.7 if static else t.group('JN_Time').outputs[0]
    drift = t.comb(t.math('MULTIPLY', time, flow[0]), t.math('MULTIPLY', time, flow[1]), 0.0)
    p = t.vmath('ADD', wp, drift)
    n1 = t.noise(p, 0.9, 3.0, 0.6, w=t.math('MULTIPLY', time, 0.25))
    n2 = t.noise(p, 5.5, 2.0, 0.5, w=t.math('MULTIPLY', time, 0.6))
    h = t.math('ADD', t.math('MULTIPLY', n1, 0.02 * ripple), t.math('MULTIPLY', n2, 0.004 * ripple))
    if rain:
        r1 = _rain_rings(t, wp, time, rain_scale, 0.004 * rain)
        r2 = _rain_rings(t, t.vmath('ADD', wp, (13.7, 5.1, 0)), t.math('ADD', time, 0.37), rain_scale * 1.9, 0.0025 * rain)
        h = t.math('ADD', h, t.math('ADD', r1, r2))
    lw = t.n('ShaderNodeLayerWeight', {'Blend': 0.35})
    col = t.mix(lw.outputs['Facing'], srgb(shallow), srgb(deep))
    b = _pbsdf(t, **{'Base Color': col, 'Roughness': rough, 'IOR': 1.333, 'Specular IOR Level': 0.9, 'Normal': t.bump(h, 1.0, 1.0)})
    return _finish(m, t, b.outputs[0])


@cached
def terrain(name='JN_Terrain', attr='Col', bump=0.5, dev=0.0):
    """地形：逐顶点绘制的青绿设色（numpy 预计算）+ 林相斑驳 + 陡坡竖向皴纹 + 多尺度凹凸。"""
    m, t = _new(name)
    a = t.n('ShaderNodeAttribute', attribute_name=attr)
    tc = t.n('ShaderNodeTexCoord'); p = tc.outputs['Object']
    geo = t.n('ShaderNodeNewGeometry'); nz = t.sep(geo.outputs['True Normal'])[2]
    n0 = t.noise(p, 0.05, 3.0, 0.6); n1 = t.noise(p, 0.8, 3.0, 0.65); n2 = t.noise(p, 6.0, 2.0, 0.6)
    streak = t.noise(t.mapping(p, scale=(0.55, 0.55, 0.07)), 1.0, 3.0, 0.65)
    steep = t.maprange(t.math('ABSOLUTE', nz), 0.6, 0.92, 1.0, 0.0, 'SMOOTHSTEP')
    col = a.outputs['Color']
    col = t.mix(t.maprange(n0, 0.38, 0.68, 0.0, 0.55, 'SMOOTHSTEP'), col, t.mix(1.0, col, (0.32, 0.42, 0.4, 1), 'MULTIPLY'))
    col = t.mix(t.math('MULTIPLY', steep, t.maprange(streak, 0.36, 0.6, 0.0, 0.75, 'SMOOTHSTEP')), col, srgb('#222a2a'))
    col = t.mix(t.math('MULTIPLY', steep, t.maprange(streak, 0.62, 0.8, 0.0, 0.3, 'SMOOTHSTEP')), col, srgb('#a9b8ae'))
    col = t.mix(t.maprange(n1, 0.3, 0.7, 0.0, 0.35), col, (0.02, 0.03, 0.03, 1), 'MULTIPLY')
    col = t.mix(t.maprange(n2, 0.4, 0.7, 0.0, 0.18), col, (1, 1, 0.9, 1), 'OVERLAY')
    h = t.math('ADD', t.math('ADD', t.math('MULTIPLY', n1, 0.7), t.math('MULTIPLY', n2, 0.3)), t.math('ADD', t.math('MULTIPLY', t.math('MULTIPLY', streak, steep), 1.6), t.math('MULTIPLY', n0, 2.0)))
    b = _pbsdf(t, **{'Base Color': col, 'Roughness': 0.8, 'Normal': t.bump(h, bump, 0.4)})
    return _finish(m, t, b.outputs[0], dev)


@cached
def foliage(name, color, var=0.18, rough=0.55, trans=0.0, dev=0.0, tip=None):
    m, t = _new(name)
    oi = t.n('ShaderNodeObjectInfo'); geo = t.n('ShaderNodeNewGeometry')
    c = srgb(color)
    hs = t.n('ShaderNodeHueSaturation', {'Color': c})
    t.set(hs.inputs['Hue'], t.maprange(oi.outputs['Random'], 0, 1, 0.5 - var * 0.2, 0.5 + var * 0.2))
    t.set(hs.inputs['Value'], t.maprange(oi.outputs['Random'], 0, 1, 1 - var, 1 + var))
    n = t.noise(geo.outputs['Position'], 2.5, 3.0, 0.6)
    col = t.mix(t.maprange(n, 0.3, 0.7, 0.0, 0.45), hs.outputs[0], (0.01, 0.02, 0.015, 1), 'MULTIPLY')
    if tip:
        col = t.mix(t.maprange(n, 0.55, 0.8, 0.0, 0.6), col, srgb(tip))
    b = _pbsdf(t, **{'Base Color': col, 'Roughness': rough, 'Specular IOR Level': 0.3})
    sh = b.outputs[0]
    if trans:
        tl = t.n('ShaderNodeBsdfTranslucent', {'Color': col})
        sh = t.n('ShaderNodeMixShader', {0: trans, 1: sh, 2: tl.outputs[0]}).outputs[0]
    return _finish(m, t, sh, dev)


@cached
def celadon(name='JN_Celadon', color='#9fc4b2'):
    """青瓷：温润釉面（清漆层 + 轻微次表面感）。"""
    m, t = _new(name)
    tc = t.n('ShaderNodeTexCoord'); n = t.noise(tc.outputs['Object'], 14.0, 3.0, 0.5)
    lw = t.n('ShaderNodeLayerWeight', {'Blend': 0.5})
    col = t.mix(t.maprange(n, 0.3, 0.7, 0.0, 0.15), srgb(color), srgb('#7fae9d'))
    col = t.mix(t.math('MULTIPLY', lw.outputs['Facing'], 0.35), col, srgb('#cfe6da'))
    b = _pbsdf(t, **{'Base Color': col, 'Roughness': 0.22, 'Coat Weight': 1.0, 'Coat Roughness': 0.04,
                     'Subsurface Weight': 0.0, 'Specular IOR Level': 0.6})
    return _finish(m, t, b.outputs[0])


@cached
def glow(name, color, strength=5.0, dev=0.0, base=None):
    m, t = _new(name)
    b = _pbsdf(t, **{'Base Color': srgb(base or color), 'Roughness': 0.6, 'Emission Color': srgb(color), 'Emission Strength': strength})
    m.cycles.emission_sampling = 'NONE'   # 小发光体不进入光源采样：照明由就近点光源承担
    return _finish(m, t, b.outputs[0], dev)


@cached
def lantern_paper(name='JN_Lantern', strength=4.2):
    """灯笼纸：竹骨竖棱 + 烛芯居中的明暗（中间亮、边缘与上下收口偏暗偏红），避免过曝成白球。"""
    m, t = _new(name)
    tc = t.n('ShaderNodeTexCoord'); x, y, z = t.sep(tc.outputs['Object'])
    lw = t.n('ShaderNodeLayerWeight', {'Blend': 0.45})
    rib = t.maprange(t.math('ABSOLUTE', t.math('SINE', t.math('MULTIPLY', t.math('ARCTAN2', y, x), 7.0))), 0.0, 0.2, 0.3, 1.0, 'SMOOTHSTEP')
    core = t.maprange(lw.outputs['Facing'], 0.0, 0.9, 1.15, 0.4)
    vert = t.maprange(t.math('ABSOLUTE', t.math('SUBTRACT', z, 0.01)), 0.04, 0.21, 1.0, 0.45, 'SMOOTHSTEP')
    e = t.math('MULTIPLY', t.math('MULTIPLY', rib, core), vert)
    col = t.mix(t.maprange(e, 0.25, 1.0, 0.0, 1.0), srgb('#e0481a'), srgb('#ffb060'))
    b = _pbsdf(t, **{'Base Color': srgb('#c8562a'), 'Roughness': 0.6, 'Emission Color': col, 'Emission Strength': t.math('MULTIPLY', e, strength)})
    m.cycles.emission_sampling = 'NONE'
    return _finish(m, t, b.outputs[0])


@cached
def paper_window(name='JN_PaperWin', strength=1.6, color='#ffb469'):
    """窗纸：室内烛光透出，逐窗明暗不一，纸面有纤维肌理。"""
    m, t = _new(name)
    tc = t.n('ShaderNodeTexCoord'); p = tc.outputs['Object']; x, y, z = t.sep(p)
    oi = t.n('ShaderNodeObjectInfo')
    cell = t.n('ShaderNodeTexWhiteNoise', {'Vector': t.comb(t.math('FLOOR', t.math('DIVIDE', t.math('ADD', x, y), 2.4)), t.math('FLOOR', t.math('DIVIDE', z, 3.3)), oi.outputs['Random'])})
    lit = t.maprange(cell.outputs['Value'], 0.2, 0.5, 0.05, 1.0, 'SMOOTHSTEP')
    n = t.noise(p, 2.2, 3.0, 0.6); fib = t.noise(t.mapping(p, scale=(40, 40, 6)), 3.0, 2.0)
    glow = t.math('MULTIPLY', t.math('MULTIPLY', strength, lit), t.maprange(n, 0.25, 0.8, 0.45, 1.15))
    col = t.mix(t.maprange(fib, 0.3, 0.7, 0.0, 0.25), srgb('#eadcb8'), srgb('#bfa878'))
    b = _pbsdf(t, **{'Base Color': col, 'Roughness': 0.75, 'Emission Color': srgb(color), 'Emission Strength': glow})
    m.cycles.emission_sampling = 'NONE'
    return _finish(m, t, b.outputs[0])


@cached
def mist(name='JN_Mist', density=0.8, speed=0.02, color='#c9d6d2', dev=0.0, blobs=2.6, soft=0.3, emit=0.12, ragged=0.0, far=None):
    """云雾片（每片一个物体）：Generated 坐标柔边 + 大团噪声 alpha，缓慢漂移。"""
    m, t = _new(name)
    tc = t.n('ShaderNodeTexCoord'); oi = t.n('ShaderNodeObjectInfo')
    time = t.group('JN_Time').outputs[0]
    g = tc.outputs['Generated']; uv = t.sep(g)
    seed = t.math('MULTIPLY', oi.outputs['Random'], 37.0)
    p = t.vmath('ADD', t.vmath('SCALE', g, scale=blobs), t.comb(t.math('ADD', seed, t.math('MULTIPLY', time, speed)), t.math('MULTIPLY', time, speed * 0.5), seed))
    n = t.noise(p, 1.0, 5.0, 0.55, dist=0.5)
    cx = t.math('SUBTRACT', t.math('MULTIPLY', uv[0], 2.0), 1.0); cy = t.math('SUBTRACT', t.math('MULTIPLY', uv[1], 2.0), 1.0)
    rad = t.math('SQRT', t.math('ADD', t.math('MULTIPLY', cx, cx), t.math('MULTIPLY', cy, cy)))
    if ragged:   # 用噪声扰动径向衰减，打破规则的椭圆轮廓
        rad = t.math('ADD', rad, t.math('MULTIPLY', t.math('SUBTRACT', t.noise(t.vmath('ADD', t.vmath('SCALE', g, scale=blobs * 0.45), t.comb(seed, 0.0, seed)), 1.0, 2.0, 0.6), 0.5), ragged))
    edge = t.maprange(rad, 0.3 if ragged else 0.35, 1.0, 1.0, 0.0, 'SMOOTHSTEP')
    a = t.maprange(t.math('MULTIPLY', n, t.math('ADD', 0.35, t.math('MULTIPLY', edge, 0.9))), 0.5 - soft, 0.5 + soft, 0.0, 1.0, 'SMOOTHSTEP')
    a = t.math('MULTIPLY', t.math('MULTIPLY', a, edge), density)
    cam = t.n('ShaderNodeCameraData')
    a = t.math('MULTIPLY', a, t.maprange(cam.outputs['View Distance'], 3.0, 22.0, 0.0, 1.0, 'SMOOTHSTEP'))
    if far: a = t.math('MULTIPLY', a, t.maprange(cam.outputs['View Distance'], far[0], far[1], 1.0, 0.0, 'SMOOTHSTEP'))   # 山腰雾：远观时隐去
    df = t.n('ShaderNodeBsdfDiffuse', {'Color': srgb(color)})
    tl = t.n('ShaderNodeBsdfTranslucent', {'Color': srgb(color)})
    em = t.n('ShaderNodeEmission', {'Color': srgb(color), 'Strength': emit})
    sh = t.n('ShaderNodeAddShader', {0: t.n('ShaderNodeMixShader', {0: 0.5, 1: df.outputs[0], 2: tl.outputs[0]}).outputs[0], 1: em.outputs[0]})
    tr = t.n('ShaderNodeBsdfTransparent')
    fogged = t.group('JN_Fog', {'Shader': sh.outputs[0], 'Dev': dev}).outputs[0]   # 雾只作用于不透明部分，透明处仍然通透
    mx = t.n('ShaderNodeMixShader', {0: a, 1: tr.outputs[0], 2: fogged})
    return _finish(m, t, mx.outputs[0], dev, fog=False)


@cached
def waterfall(name='JN_Fall', dev=0.0):
    m, t = _new(name)
    tc = t.n('ShaderNodeTexCoord'); time = t.group('JN_Time').outputs[0]
    uv = t.sep(tc.outputs['Generated'])
    p = t.comb(t.math('MULTIPLY', uv[0], 14.0), t.math('ADD', t.math('MULTIPLY', uv[2], 2.2), t.math('MULTIPLY', time, 1.6)), 0.0)
    n = t.noise(p, 3.0, 4.0, 0.6)
    edge = t.maprange(t.math('MULTIPLY', t.math('MULTIPLY', uv[0], t.math('SUBTRACT', 1.0, uv[0])), 4.0), 0.0, 0.7, 0.0, 1.0)
    fade = t.maprange(uv[2], 0.0, 0.55, 0.0, 1.0, 'SMOOTHSTEP')
    a = t.math('MULTIPLY', t.math('MULTIPLY', t.maprange(n, 0.3, 0.7, 0.15, 1.0), edge), fade)
    df = t.n('ShaderNodeBsdfDiffuse', {'Color': srgb('#e6efec')})
    em = t.n('ShaderNodeEmission', {'Color': srgb('#dfeae6'), 'Strength': 0.3})
    sh = t.n('ShaderNodeAddShader', {0: df.outputs[0], 1: em.outputs[0]})
    tr = t.n('ShaderNodeBsdfTransparent')
    fogged = t.group('JN_Fog', {'Shader': sh.outputs[0], 'Dev': dev}).outputs[0]   # 雾只作用于不透明部分，透明处仍然通透
    mx = t.n('ShaderNodeMixShader', {0: a, 1: tr.outputs[0], 2: fogged})
    return _finish(m, t, mx.outputs[0], dev, fog=False)


@cached
def wisp(name='JN_Steam'):
    """茶烟薄片：上升的丝缕状噪声，边缘与顶端渐隐，贴近镜头时不遮挡。"""
    m, t = _new(name)
    tc = t.n('ShaderNodeTexCoord'); time = t.group('JN_Time').outputs[0]; oi = t.n('ShaderNodeObjectInfo')
    g = t.sep(tc.outputs['Generated'])
    seed = t.math('MULTIPLY', oi.outputs['Random'], 19.0)
    p = t.comb(t.math('ADD', t.math('MULTIPLY', g[0], 2.2), seed), t.math('SUBTRACT', t.math('MULTIPLY', g[2], 2.6), t.math('MULTIPLY', time, 0.55)), seed)
    n = t.noise(p, 2.2, 3.0, 0.6, dist=1.6)
    sway = t.math('MULTIPLY', t.math('SINE', t.math('ADD', t.math('MULTIPLY', g[2], 5.0), t.math('MULTIPLY', time, 1.3))), t.math('MULTIPLY', g[2], 0.16))
    cx = t.math('ABSOLUTE', t.math('SUBTRACT', t.math('ADD', g[0], sway), 0.5))
    core = t.maprange(cx, 0.06, 0.42, 1.0, 0.0, 'SMOOTHSTEP')
    vert = t.math('MULTIPLY', t.maprange(g[2], 0.0, 0.1, 0.0, 1.0, 'SMOOTHSTEP'), t.maprange(g[2], 0.2, 0.95, 1.0, 0.0, 'SMOOTHSTEP'))
    a = t.math('MULTIPLY', t.math('MULTIPLY', t.maprange(n, 0.42, 0.75, 0.0, 1.0, 'SMOOTHSTEP'), core), t.math('MULTIPLY', vert, 0.36))
    cam = t.n('ShaderNodeCameraData')
    a = t.math('MULTIPLY', a, t.maprange(cam.outputs['View Distance'], 0.12, 0.45, 0.0, 1.0, 'SMOOTHSTEP'))
    df = t.n('ShaderNodeBsdfTranslucent', {'Color': (0.9, 0.93, 0.92, 1)})
    em = t.n('ShaderNodeEmission', {'Color': (0.85, 0.9, 0.9, 1), 'Strength': 0.25})
    sh = t.n('ShaderNodeAddShader', {0: df.outputs[0], 1: em.outputs[0]})
    tr = t.n('ShaderNodeBsdfTransparent')
    mx = t.n('ShaderNodeMixShader', {0: a, 1: tr.outputs[0], 2: sh.outputs[0]})
    return _finish(m, t, mx.outputs[0], fog=False)


@cached
def tea_liquid(name='JN_Tea'):
    m, t = _new(name)
    b = _pbsdf(t, **{'Base Color': srgb('#9a8a2e'), 'Roughness': 0.02, 'IOR': 1.33, 'Transmission Weight': 0.85})
    return _finish(m, t, b.outputs[0])


@cached
def lattice_shader(name, color='#2c1a10', cell=0.16, bar=0.2, dev=0.0, back='#0a0c0c'):
    """远景用窗棂（纹理代替几何）。"""
    m, t = _new(name)
    tc = t.n('ShaderNodeTexCoord'); x, y, z = t.sep(tc.outputs['Object'])
    u = t.math('ADD', x, y)
    fu = t.math('ABSOLUTE', t.math('SUBTRACT', t.math('FRACT', t.math('DIVIDE', u, cell)), 0.5))
    fz = t.math('ABSOLUTE', t.math('SUBTRACT', t.math('FRACT', t.math('DIVIDE', z, cell)), 0.5))
    barm = t.math('MAXIMUM', t.math('GREATER_THAN', fu, 0.5 - bar / 2), t.math('GREATER_THAN', fz, 0.5 - bar / 2))
    col = t.mix(barm, srgb(back), srgb(color))
    b = _pbsdf(t, **{'Base Color': col, 'Roughness': 0.55})
    return _finish(m, t, b.outputs[0], dev)

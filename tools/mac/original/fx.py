"""Effects: fire, smoke, sparks, rings and trails. Each one is a few emitters of particles, in the format of WeaponEffects::read, painted
by the small programs below, which the game compiles from their text (see ownProgram in paint.cpp).
"""
import struct

from .core import ONE, Out

HLSL = r"""
cbuffer Cam : register(b0) { float4 cam[256]; };
cbuffer Piece : register(b1) { float4 piece[64]; };
cbuffer Sheet : register(b2) { float4 sheet[16]; };
cbuffer Mine : register(b3) { float4 mine[4]; };  // x kind, y strength, z softness, w how much of the light of the place it takes
cbuffer Sun : register(b4) { float4 sun[16]; };
cbuffer Air : register(b5) { float4 air[32]; };
Texture2D<float> tDepth : register(t0);

struct V {
    float4 p : SV_Position;
    float2 uv : U;
    float4 color : C;
    float4 more : M;   // seed, age, 2 free
    float3 at : W;     // from the eye
    float3 in_ : L;    // in the model
    float3 n : N;
    float far_ : F;
};

float3 cameraAt() { return cam[89].xyz; }

float4 project(float3 d) { return d.x * cam[0] + d.y * cam[1] + d.z * cam[2] + cam[3]; }

float3 placed(float3 p) { return p.x * piece[2].xyz + p.y * piece[3].xyz + p.z * piece[4].xyz + piece[5].xyz; }

struct Flat {
    float4 pos : ATTRIBUTE0;
    float4 before : ATTRIBUTE1;
    float4 size : ATTRIBUTE2;
    float4 color : ATTRIBUTE3;
    float2 corner : ATTRIBUTE4;
    float4 din : ATTRIBUTE5;
};

V vsSheet(Flat i) {
    V o = (V)0;
    float3 w = placed(i.pos.xyz), d = w - cameraAt();
    float3 right = cam[84].xyz, up = cam[83].xyz;
    if (sheet[0].w > .5) {
        right = -sheet[0].xyz;
        up = -sheet[1].xyz;
    } else if (sheet[2].y > .5) {
        float3 went = w - placed(i.before.xyz);
        if (dot(went, went) > 1e-8) {
            up = normalize(went);
            right = normalize(cross(up, d) + 1e-6);
        }
    }
    float s = sin(i.size.z), k = cos(i.size.z);
    float2 c = (i.corner - .5) * i.size.xy;
    c = float2(c.x * k - c.y * s, c.x * s + c.y * k);
    d += right * c.x + up * c.y;
    o.at = d;
    o.p = project(d);
    o.far_ = o.p.w;
    o.uv = i.corner;
    o.color = i.color;
    o.more = float4(i.din.x, i.pos.w, i.din.yz);
    o.n = -normalize(d);
    return o;
}

struct Solid {
    float3 pos : ATTRIBUTE0;
    float4 normal : ATTRIBUTE2;
    float2 uv : ATTRIBUTE4;
    float4 a : ATTRIBUTE8;
    float4 b : ATTRIBUTE9;
    float4 c : ATTRIBUTE10;
    float4 color : ATTRIBUTE14;
    float2 blend : ATTRIBUTE12;
    float4 din : ATTRIBUTE13;
};

V vsMesh(Solid i) {
    V o = (V)0;
    float4 p = float4(i.pos, 1);
    float3 d = float3(dot(i.a, p), dot(i.b, p), dot(i.c, p)) - cameraAt();
    o.at = d;
    o.p = project(d);
    o.far_ = o.p.w;
    o.uv = i.uv;
    o.color = i.color;
    o.more = float4(i.din.x, i.blend.y, i.din.yz);
    o.in_ = i.pos;
    o.n = normalize(float3(dot(i.a.xyz, i.normal.xyz), dot(i.b.xyz, i.normal.xyz), dot(i.c.xyz, i.normal.xyz)) + 1e-6);
    return o;
}

struct Strip {
    float4 pos : ATTRIBUTE0;
    float4 uv : ATTRIBUTE3;
    float4 color : ATTRIBUTE4;
    float4 din : ATTRIBUTE5;
};

V vsRibbon(Strip i) {
    V o = (V)0;
    float3 d = i.pos.xyz - cameraAt();
    o.at = d;
    o.p = project(d);
    o.far_ = o.p.w;
    o.uv = i.uv.xy;
    o.color = i.color;
    o.more = float4(i.din.x, i.pos.w, i.din.yz);
    return o;
}

float hash(float3 p) {
    p = frac(p * .3183099 + .1);
    p *= 17;
    return frac(p.x * p.y * p.z * (p.x + p.y + p.z));
}

float noise(float3 x) {
    float3 i = floor(x), f = frac(x);
    f = f * f * (3 - 2 * f);
    return lerp(lerp(lerp(hash(i), hash(i + float3(1, 0, 0)), f.x), lerp(hash(i + float3(0, 1, 0)), hash(i + float3(1, 1, 0)), f.x), f.y),
        lerp(lerp(hash(i + float3(0, 0, 1)), hash(i + float3(1, 0, 1)), f.x), lerp(hash(i + float3(0, 1, 1)), hash(i + 1), f.x), f.y), f.z);
}

float cloud(float3 p) {
    float v = 0, k = .5;
    for (int n = 0; n < 4; n++) {
        v += k * noise(p);
        p = p * 2.03 + 7.1;
        k *= .5;
    }
    return v / .9375;
}

float3 placeLight() { return air[13].xxx * air[15].xyz * float3(1.5, 1.434, 1.32) * .3183; }

// how far what is behind is, which softens where a sheet goes into a wall
float soft(V i, float width) {
    float z = tDepth.Load(int3(i.p.xy, 0));
    return z <= 1e-6 ? 1 : saturate((5 / z - i.far_) / width);
}

float4 ps(V i) : SV_Target {
    float kind = mine[0].x, seed = i.more.x * 37.7;
    float2 q = i.uv * 2 - 1;
    float r = length(q), a = 0, t = cam[159].y;
    float3 c = i.color.rgb;
    if (kind < .5) {         // round light
        a = saturate(1 - r);
        a = (a * a * (.35 + .65 * a) + .6 * pow(a, 9)) * soft(i, mine[0].z);
    } else if (kind < 1.5) { // the star of a muzzle: a few tongues, each of another length
        float g = atan2(q.y, q.x) + seed;
        float tongue = .30 + .70 * pow(abs(sin(g * 2.5 + seed)) * noise(float3(g * 1.3, seed, 3)) * 1.5, 1.2);
        a = pow(saturate(1 - r / max(tongue, .05)), 1.3) * 1.5 + .9 * pow(saturate(1 - r * 1.9), 2);
        c *= lerp(float3(1, .55, .22), 1, saturate(a));
    } else if (kind < 2.5) { // smoke
        float v = cloud(float3(q * 1.35 + seed, seed * .7 + i.more.y * .6));
        float body = saturate(1.05 - r);
        a = saturate((v * 1.15 + body * 1.15 - 1.02) * 2.2) * smoothstep(1, .55, r);
        float v2 = cloud(float3((q + float2(.13, -.16)) * 1.35 + seed, seed * .7 + i.more.y * .6));
        float shade = saturate(.60 + (v - v2) * 1.6 - q.y * .22);
        c *= shade * lerp(1, placeLight(), mine[0].w);
        a *= soft(i, mine[0].z);
    } else if (kind < 3.5) { // streak of light, along the second coordinate
        float across = saturate(1 - abs(q.x)), along = saturate(1 - abs(q.y));
        a = pow(across, 2.2) * pow(along, .7) + pow(across, 9) * along;
    } else if (kind < 4.5) { // ring that opens
        float w = .10 + .05 * noise(float3(atan2(q.y, q.x) * 3, seed, i.more.y * 4));
        a = pow(saturate(1 - abs(r - .84) / w), 2);
        a += .18 * smoothstep(.1, .84, r) * step(r, .84);
    } else if (kind < 5.5) { // fire
        float v = cloud(float3(q * 1.7 + seed, i.more.y * 2.2 + seed));
        float heat = saturate(v * 1.6 + (1 - r) * 1.15 - .85 - i.more.y * .55);
        a = saturate(heat * 2.2) * smoothstep(1, .7, r);
        c *= lerp(float3(.75, .10, .015), lerp(float3(1, .45, .08), float3(1, .92, .66), saturate(heat * 2 - .9)), saturate(heat * 2.2));
        a *= soft(i, mine[0].z);
    } else if (kind < 6.5) { // leaf or splinter
        float w = .55 * sqrt(saturate(1 - q.y * q.y)) * (1 - .25 * q.y);
        a = step(abs(q.x), w);
        c *= (.75 + .35 * step(0, q.x)) * lerp(1, placeLight() * 1.6, mine[0].w);
    } else if (kind < 7.5) { // the wall of a cloud: solid
        float3 n = normalize(i.in_), w = n * 3.1 + float3(0, t * .10, -t * .06) + seed;
        float v = cloud(w), up = n.z * .5 + .5;
        float v2 = cloud(w + float3(.12, .06, .16));
        float band = smoothstep(.45, .75, cloud(float3(n.xy * 1.6 + float2(t * .05, 0), n.z * 5 - t * .12)));
        float lit = saturate(.40 + .38 * up + (v - v2) * 1.3);
        c *= (lit + .10 * band) * lerp(1, placeLight(), mine[0].w);
        a = 1;
    } else if (kind < 8.5) { // trail: bright in the middle, gone at the back
        float across = saturate(1 - abs(i.uv.y * 2 - 1));
        a = (pow(across, 1.6) * .6 + pow(across, 8)) * smoothstep(0, .8, i.uv.x);
    } else {                 // shell of force around something: seen at its edge
        float3 n = normalize(i.n);
        float e = pow(1 - abs(dot(n, normalize(-i.at))), 2.4);
        float line_ = smoothstep(.5, .9, noise(i.in_ * .9 + float3(0, 0, -t * 2)));
        a = e * (.7 + .7 * line_) + .05;
        a *= soft(i, mine[0].z);
    }
    a *= i.color.a;
    if (mine[1].y > 0) a *= smoothstep(mine[1].y * .3, mine[1].y, i.far_);  // what is before the eyes does not hide everything
    clip(a - .002);
    return float4(c * mine[0].y * (mine[1].x > .5 ? saturate(a) : 1), saturate(a));
}
"""

ROUND, STAR, SMOKE, STREAK, RING, FIRE, LEAF, WALL, TRAIL, SHELL = range(10)
SHEET, MESH, RIBBON = "vsSheet", "vsMesh", "vsRibbon"
OPAQUE, COVERS, ADDS = 0, 2, 3
TYPES = {SHEET: 8, MESH: 9, RIBBON: 20}


def write_paint(o, p):
    """PaintCpu, as readPaints takes it. p: (vertex program, kind, blend, strength, softness, light of the place, priority, distance from the eyes where it begins to go)"""
    vertex, kind, blend, strength, width, light, priority, near = p
    o.i(1, blend | priority << 16, 1)
    source = HLSL.encode()
    blocks = [(0, 1), (1, 2), (2, TYPES[vertex]), (3, 5), (4, 3), (5, 4)]
    for name, resources in ((vertex, []), ("ps", [(0, 0, 7, 24)])):
        code = f"hlsl:{name}\n".encode() + source
        o.i(len(code))
        o += code
        o.i(len(blocks))
        for b in blocks:
            o.i(*b)
        o.i(len(resources))
        for r in resources:
            o.i(*r)
    o.i(8).f(float(kind), strength, width, light, float(blend == ADDS), near, 0., 0.).i(0, 0)


# ---- numbers that change: as FxCurve reads them
def const(*v): return [0., 1., float(len(v)), 0., 1., 0., 0., *map(float, v)]
def between(a, b): return [2., 1., 2., 1., 1., 0., 0., float(a), float(b)]
def spread(a, b): return [2., 1., 6., 3., 1., 0., 0., *map(float, a), *map(float, b)]


def along(*points):
    """Over the life, at even times: numbers or threes."""
    rows = [p if isinstance(p, (tuple, list)) else (p,) for p in points]
    return [1., float(len(rows)), float(len(rows[0])), 0., float(len(rows) - 1), 0., 0., *(float(x) for r in rows for x in r)]


class Effects:
    """The effects of one file. materials: the Materials of the file, which get one more for each kind of particle."""

    def __init__(self, materials):
        self.m, self.known, self.models, self.systems, self.places, self.points, self.replaced = materials, {}, [], [], [], [], []

    def material(self, vertex, kind, blend, strength=1., width=12., light=0., priority=0, near=0.):
        p = (vertex, kind, blend, strength, width, light, priority, near)
        if p not in self.known:
            self.known[p] = n = self.m.add(f"Effect {len(self.m.paints)}", (1., 1., 1.), mode=0)
            self.m.paints[n] = p
        return self.known[p]

    def model(self, mesh, material):
        self.models.append((mesh, material))
        return len(self.models) - 1

    def point(self, name, bone, at=(0., 0., 0.), q=ONE):
        self.points.append((name, bone, (q, at, (1., 1., 1.))))

    def system(self, *emitters):
        self.systems.append(emitters)
        return len(self.systems) - 1

    def place(self, action, system, point="", at=(0., 0., 0.), q=ONE, scale=(1., 1., 1.), zoom=-1, lag=0., order=0, in_camera=False):
        self.places.append((action, system, point, at, q, scale, zoom, lag, order, in_camera))

    def write(self, o):
        o.i(len(self.points))
        for name, bone, b in self.points:
            o.text(name).text(bone).bone(b)
        o.i(len(self.models))
        for mesh, material in self.models:
            idx, sections = mesh.sections()
            o.i(len(mesh.p), len(idx), 1)
            for p, n, uv in zip(mesh.p, mesh.n, mesh.uv):
                o += struct.pack("<18f4B", *p, 1., 0., 0., *n, 1., *(uv * 4), 255, 255, 255, 255)
            o += struct.pack(f"<{len(idx)}I", *idx)
            o.i(0, 0, len(idx))
        o.i(len(self.systems))
        for n, emitters in enumerate(self.systems):
            o.text(f"Original {n}").i(len(emitters))
            for model, material, modules in emitters:
                o.i(model, 1, material, len(modules))
                for kind, props in modules:
                    o.text("ParticleModule" + kind).i(len(props))
                    for name, v in props.items():
                        o.text(name)
                        if isinstance(v, str):
                            o.i(2).text(v)
                        else:
                            v = v if isinstance(v, (list, tuple)) else [float(v)]
                            o.i(1, len(v)).f(*v)
        o.i(len(self.places))
        for action, system, point, at, q, scale, zoom, lag, order, in_camera in self.places:
            o.text(action).i(system).text(point).f(*at, *q, *scale).i(zoom).f(0., 360.).i(0, 0, int(in_camera), order, 0).f(lag)
        o.i(len(self.replaced))
        for a in self.replaced:
            o.text(a)
        o.i(0)  # lights of the materials


def emitter(material, life, size, colour, alpha, *, burst=0, rate=0., lasts=.1, loops=1, delay=0., grows=None, speed=None, radial=None, pull=None, drag=None,
            sphere=None, outward=None, start=None, spin=None, turns=None, along_path=False, lock="", local=False, model=-1, seed=(0., 1.), ribbon=False, beam=False,
            faces=False, ball=0., radius=None, flat=False, offset=None, newest=False):
    """One kind of particle. Times in seconds, sizes in cm; colour and alpha over its life."""
    modules = [("Required", {"ScreenAlignment": "PSA_Velocity" if along_path else "PSA_Rectangle", "EmitterDuration": lasts, "EmitterLoops": loops,
                             "EmitterDelay": delay, "bUseLocalSpace": int(local)})]
    spawn = {"Rate": const(rate)}
    if burst:
        spawn |= {"BurstList.n": 1, "BurstList[0].Count": burst, "BurstList[0].Time": 0}
    modules.append(("Spawn", spawn))
    if model >= 0:
        modules.append(("TypeDataMesh", {"BallEdge": ball} if ball else {"bCameraFacing": 1} if faces else {}))
    if ribbon:
        modules.append(("TypeDataRibbon", {}))
    if beam:
        modules.append(("TypeDataBeam2", {}))
    pair = lambda v: between(*v) if isinstance(v, tuple) and len(v) == 2 else const(v)
    if life is not None:
        modules.append(("Lifetime", {"Lifetime": pair(life)}))
    modules.append(("Size", {"StartSize": size if isinstance(size, list) else pair(size)}))
    if grows:
        modules.append(("SizeMultiplyLife", {"LifeMultiplier": along(*grows)}))
    modules.append(("ColorOverLife", {"ColorOverLife": colour if isinstance(colour, list) else const(*colour),
                                      "AlphaOverLife": alpha if isinstance(alpha, list) else const(alpha)}))
    if start:
        modules.append(("Location", {"StartLocation": spread(*start)}))
    if sphere or outward:
        modules.append(("LocationPrimitiveSphere", {"StartRadius": pair(sphere or 1.), "SurfaceOnly": int(flat), "Velocity": int(bool(outward)),
                                                   "VelocityScale": pair(outward or 0.)}))
    if speed or radial:
        modules.append(("Velocity", {"StartVelocity": spread(*(speed or ((0., 0., 0.), (0., 0., 0.)))), "StartVelocityRadial": pair(radial or 0.)}))
    if pull:
        modules.append(("AccelerationConstant", {"Acceleration": pull, "bAlwaysInWorldSpace": 1}))
    if drag:
        modules.append(("AccelerationDrag", {"DragCoefficientRaw": const(drag)}))
    if spin:
        modules.append(("Rotation", {"StartRotation": between(*spin)}))
    if turns:
        modules.append(("RotationRate", {"StartRotationRate": between(*turns)}))
    if lock:
        modules.append(("OrientationAxisLock", {"LockAxisFlags": lock}))
    if offset:
        modules.append(("CameraOffset", {"CameraOffset": const(offset)}))
    params = {"DynamicParams[0].ParamValue": radius if radius else between(*seed), "DynamicParams[0].bSpawnTimeOnly": int(not radius)}
    modules.append(("ParameterDynamic", params))
    return model, material, modules


WHITE = (1., 1., 1.)


def muzzle(fx, colour=(1., .74, .42), strength=1., quiet=False):
    """What comes out of a barrel at every shot, and the line of the bullet."""
    warm = lambda k: tuple(1 + (c - 1) * k for c in colour)
    star = fx.material(SHEET, STAR, ADDS, 2.6)
    glow = fx.material(SHEET, ROUND, ADDS, 1.3)
    streak = fx.material(SHEET, STREAK, ADDS, 3.)
    smoke = fx.material(SHEET, SMOKE, COVERS, 1., 6., .85)
    line = fx.material(RIBBON, TRAIL, ADDS, 1.6)
    s = strength * (.45 if quiet else 1.)
    parts = [emitter(smoke, (.35, .6), (5 * s, 8 * s), (.62, .62, .65), along(0., .15, .09, .03, 0.), burst=2, grows=(.5, 1.6, 2.4),
                     speed=((25., -6., 4.), (70., 6., 20.)), drag=3., spin=(0., 1.), turns=(-.1, .1))]
    if not quiet:
        parts += [emitter(star, (.035, .055), (17 * s, 26 * s), warm(.8), along(1., .9, 0.), burst=1, spin=(0., 1.), local=True, start=((2., 0., 0.), (5., 0., 0.))),
                  emitter(glow, .07, 34 * s, colour, along(.45, .2, 0.), burst=1, local=True),
                  emitter(streak, (.03, .05), spread((5 * s, 20 * s, 1.), (8 * s, 34 * s, 1.)), warm(.7), along(1., .8, 0.), burst=3, along_path=True, local=True,
                          speed=((200., -90., -90.), (400., 90., 90.))),
                  emitter(streak, (.06, .14), spread((.5, 5., 1.), (.8, 11., 1.)), warm(.9), along(1., .8, 0.), burst=5, along_path=True,
                          speed=((350., -130., -110.), (900., 130., 160.)), pull=(0., 0., -700.))]
    shot = fx.system(*parts)
    for action in ("atirar", "atirarmirar", "atirar+", "atiraralt"):
        fx.place(action, shot, "MuzzlePoint")
    tracer = fx.system(emitter(line, .11, const(.55 * (.7 if quiet else 1.)), warm(.75), along(.75, .5, .15, 0.), burst=1, beam=True))
    fx.place("tracer", tracer, at=(70., 0., 0.), scale=(52000., 5200., 0.))


def ball(radius=1., sides=48, rows=28):
    from .core import Mesh
    m = Mesh()
    m.blob((0., 0., 0.), (radius, radius, radius), sides=sides, rows=rows)
    return m


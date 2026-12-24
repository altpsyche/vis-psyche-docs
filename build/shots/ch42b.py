from .ch42 import POSE, select
from .common import NO_OUTLINE, Shot, State, View

SETS_OFF = State("42b", until="## Step 6", setup=POSE + NO_OUTLINE)
CH42 = State("42", setup=POSE + NO_OUTLINE)
CH42B = State("42b", setup=POSE + NO_OUTLINE)
SETS_42B = View((-4.6, 3.0, -9.6), (-2.3, 0.05, -2.2), 32.0)
SCENE_42B = View((4.6, 3.4, 11.5), (0.1, 0.75, 0.0))  # the same as in Chapter 41
BOTTLE = View((1.9, 2.4, -9.2), (1.5, 0.02, -5.0), 28.0)
DISPLAY = View((1.4, 0.0, -7.0), (1.42, -0.36, -5.4), 16.0)
SLEEVE = View((1.4, 0.6, -7.6), (1.46, -0.5, -5.2), 26.0)
NONE = {"BaseColor": "obj.TexturePtr", "Normal": "obj.NormalTexturePtr", "ORM": "obj.MetallicRoughnessTexturePtr",
        "AO": "obj.OcclusionTexturePtr", "Emissive": "obj.EmissiveTexturePtr"}


def without(*maps):
    return "".join(f"{NONE[m]} = nullptr; " for m in maps)


def only(map_name, extra=""):
    code = without(*(m for m in NONE if m != map_name))
    if map_name != "ORM":
        code += "obj.Metallic = 0.0f; obj.Roughness = 0.5f; "
    if map_name != "Emissive":
        code += "obj.EmissiveFactor = glm::vec3(0.0f); "
    return select("Water Bottle", code + extra)


SHOTS = [
    Shot("42b-srgb-before", CH42, SCENE_42B),
    Shot("42b-srgb-after", SETS_OFF, SCENE_42B),
    Shot("42b-sets-without-orm", SETS_OFF, SETS_42B),
    Shot("42b-sets-with-orm", CH42B, SETS_42B),
    Shot("42b-bottle", CH42B, BOTTLE),
    Shot("42b-only-color", CH42B, BOTTLE, only("BaseColor")),
    Shot("42b-only-metal", CH42B, BOTTLE, only("ORM")),
    Shot("42b-only-normal", CH42B, SLEEVE, only("Normal")),
    Shot("42b-no-maps", CH42B, SLEEVE, only("")),
    Shot("42b-only-occlusion", CH42B, SLEEVE, only("AO")),
    Shot("42b-only-emissive", CH42B, SLEEVE, only("Emissive", "obj.Color = glm::vec4(0.0f, 0.0f, 0.0f, 1.0f);")),
    Shot("42b-display", CH42B, DISPLAY),
    Shot("42b-display-bloom", CH42B, DISPLAY, select("Water Bottle", "obj.EmissiveFactor = glm::vec3(50.0f);")),
]

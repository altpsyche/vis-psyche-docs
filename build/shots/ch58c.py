from .ch52 import POSE, on_entity
from .common import NO_OUTLINE, Shot, State, View

SETUP = POSE + NO_OUTLINE
CH58C = State("58c", setup=SETUP)

SHADERS = "VizEngine/src/resources/shaders/"
# Step 3: without the light from table 2
ONCE = State("58c", setup=SETUP, changes=(
    (SHADERS + "atmosphere.glsl", "scattered += ManyTimes(r - GROUND, sunUp) * (air + haze);", ";"),))
# The tables are private, and too dark to look at
RENDERER = "VizEngine/src/VizEngine/Renderer/SceneRenderer.h"
ATMOSPHERE = "VizEngine/src/VizEngine/Renderer/SkyAtmosphere.h"
TABLES = State("58c", setup=SETUP, changes=(
    (RENDERER, "\t\tstd::unique_ptr<SkyAtmosphere> m_SkyAtmosphere;", "\tpublic:\n\t\tstd::unique_ptr<SkyAtmosphere> m_SkyAtmosphere;"),
    (ATMOSPHERE, "\tprivate:\n", "\tpublic:\n")))

START = View((0.0, 3.4, -14.5), (0.0, 1.36, 0.0), 45.0)  # where the program starts
SKY = View((0.0, 3.4, -14.5), (0.0, 7.5, 0.0), 60.0)


def sun(x, y, z):
    return on_entity("Sun", f"registry.get<VizEngine::DirectionalLight>(entity).Direction = glm::vec3({x}f, {y}f, {z}f);")


def air(code):
    return on_entity("Environment", f"auto& air = registry.get<VizEngine::Atmosphere>(entity); {code}")


EVENING = sun(0.35, -0.2, -0.9)
LOW = sun(0.1, -0.05, -1.0)
PINK = "air.SkyColor = glm::vec3(1.0f, 0.27f, 0.6f);"

SHOTS = [
    Shot("58c-day", CH58C, START, sun(-0.5, -0.6, -0.5)),
    Shot("58c-evening", CH58C, START, EVENING),
    Shot("58c-sunset", CH58C, START, sun(0.25, -0.02, -0.95)),
    Shot("58c-night", CH58C, START, sun(0.25, 0.3, -0.95)),
    Shot("58c-once", ONCE, SKY, sun(0.1, -0.017, -1.0)),
    Shot("58c-many", CH58C, SKY, sun(0.1, -0.017, -1.0)),
    Shot("58c-style-physical", CH58C, SKY, "{" + LOW + "}\n{" + air(PINK) + "}"),
    Shot("58c-style-sunset", CH58C, SKY, "{" + LOW + "}\n{" + air(PINK + " air.Sunset = 1.0f;") + "}"),
    Shot("58c-table-transmittance", TABLES, START, texture="m_SceneRenderer->m_SkyAtmosphere->m_Transmittance->GetID()"),
    Shot("58c-table-sky", TABLES, START, air("air.Brightness = 4.0f;"),
         texture="m_SceneRenderer->m_SkyAtmosphere->m_SkyTable->GetID()"),
]

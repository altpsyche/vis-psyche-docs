from .ch52 import POSE, on_entity
from .common import NO_OUTLINE, Shot, State, View

CH58D = State("58d", setup=POSE + NO_OUTLINE)

START = View((0.0, 3.4, -14.5), (0.0, 1.36, 0.0), 45.0)   # where the program starts
SKY = View((0.0, 3.4, -14.5), (0.0, 12.0, 0.0), 60.0)
MOON = View((0.0, 3.4, -14.5), (-5.0, 5.8, 0.0), 45.0)   # towards the moon at 5:00
SHADOWS = View((-8.0, 4.2, -11.0), (-1.6, -0.5, -2.6), 45.0)


def at(hour, code=""):
    return on_entity("Environment", "auto& air = registry.get<VizEngine::Atmosphere>(entity); "
                     f"air.Hour = {hour}f; air.Twinkling = 0.0f; {code}")


STYLE = ("air.Stars = 1.0f; air.StarBrightness = 4.0f; air.MoonSize = 5.0f; "
         "air.MoonColor = glm::vec3(1.0f, 0.5f, 0.6f); air.NightColor = glm::vec3(0.03f, 0.008f, 0.04f);")

SHOTS = [
    Shot("58d-morning", CH58D, START, at(7.0)),
    Shot("58d-noon", CH58D, START, at(12.0)),
    Shot("58d-sunset", CH58D, START, at(17.5)),
    Shot("58d-night", CH58D, START, at(5.0)),
    Shot("58d-stars-off", CH58D, SKY, at(23.0, "air.Stars = 0.0f;")),
    Shot("58d-stars-on", CH58D, SKY, at(23.0)),
    Shot("58d-moon", CH58D, MOON, at(5.0, "air.MoonSize = 6.0f; air.MoonPhase = 0.3f;")),
    Shot("58d-moonlight-off", CH58D, SHADOWS, at(0.0, "air.MoonBrightness = 0.0f;")),
    Shot("58d-moonlight-on", CH58D, SHADOWS, at(0.0, "air.MoonBrightness = 3.0f;")),
    Shot("58d-style", CH58D, SKY, at(3.5, STYLE)),
]

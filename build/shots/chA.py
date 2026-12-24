from .ch00 import CH48
from .common import Shot, View

# Looks past the scene, which leaves room for the panels at the left and at the top
PANELS_A = View((14.5, 5.0, -7.5), (1.3, 0.75, 1.1), 42.0)

SHOTS = [
    Shot("A-panels", CH48, PANELS_A, panels={
        "SSAO": (8, 8, 325, 452),
        "Render Path": (8, 466, 325, 56),
        "Lighting": (8, 528, 325, 184),
        "HDR & Tone Mapping": (339, 8, 303, 168),
        "IBL": (648, 8, 304, 188),
    }),
]

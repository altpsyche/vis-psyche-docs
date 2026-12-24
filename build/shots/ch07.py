from .common import MAIN, Shot, State

# The triangle of Chapter 2, with three temporary changes
WIRE = "glPolygonMode(GL_FRONT_AND_BACK, GL_LINE); glLineWidth(3.0f);"
CORNERS = "glPointSize(24.0f);"
RGB = tuple((MAIN, old, new) for old, new in (
    ("1.0f, 0.4f, 0.7f,", "1.0f, 0.0f, 0.0f,"),
    ("1.0f, 0.6f, 0.8f,", "0.0f, 1.0f, 0.0f,"),
    ("1.0f, 0.2f, 0.5f,", "0.0f, 0.0f, 1.0f,")))
POINTS = ((MAIN, "glDrawArrays(GL_TRIANGLES, 0, 3);", "glDrawArrays(GL_POINTS, 0, 3);"),)

SHOTS = [
    Shot("07-vertices", State("2", changes=RGB + POINTS), None, CORNERS),
    Shot("07-wireframe", State("2", changes=RGB), None, WIRE),
    Shot("07-interpolated", State("2", changes=RGB), None),
]

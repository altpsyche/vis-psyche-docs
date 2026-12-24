from .common import LIT_SHADER, M_TURN, Shot, State, View

CH27 = State("27", setup=M_TURN)
CH28 = State("28", setup=M_TURN)
FLOOR = View((0.0, -0.3, -9.7), (0.0, -0.75, -3.0), 40.0)
# The ornament on the front of the pyramid
CLOSE = View((-2.9, -0.35, -2.2), (-2.72, -0.4, -0.9), 19.0)
FILTER = "m_Damask.BaseColorTexture->SetFilter({0}, {0});".format

# Temporary: a wall whose texture coordinates run from -1 to 2, so the texture is in the middle
CH28_WALL = State("28", changes=((LIT_SHADER, "texture(u_MainTex, v_TexCoord)",
                                  "texture(u_MainTex, v_TexCoord - 1.0)"),), setup="""
static std::shared_ptr<VizEngine::Mesh> wall = VizEngine::Mesh::CreatePlane(9.0f, 3.0f);
for (size_t i = 1; i < m_Scene.Size(); i++) m_Scene[i].Active = false;
auto& ground = m_Scene[0];
ground.MeshPtr = wall;
ground.TexturePtr = m_Damask.BaseColorTexture;
ground.ObjectTransform.Position = glm::vec3(0.0f);
ground.ObjectTransform.Rotation.x = -1.5707963f;
ground.Roughness = 1.0f;
m_Light.Ambient = glm::vec3(1.0f); m_Light.Diffuse = glm::vec3(0.0f); m_Light.Specular = glm::vec3(0.0f);
const float copper[4] = { 0.55f, 0.33f, 0.25f, 1.0f };
m_Damask.BaseColorTexture->SetBorderColor(copper);
""")
WALL = View((0.0, 0.0, -10.0), (0.0, 0.0, 0.0), 36.0)
WRAP = "m_Damask.BaseColorTexture->SetWrap({0}, {0});".format

SHOTS = [
    Shot("28-trilinear", CH27, FLOOR),
    Shot("28-anisotropic", CH28, FLOOR),
    Shot("28-nearest", CH28, CLOSE, FILTER("GL_NEAREST")),
    Shot("28-linear", CH28, CLOSE),
    Shot("28-repeat", CH28_WALL, WALL, WRAP("GL_REPEAT")),
    Shot("28-mirrored-repeat", CH28_WALL, WALL, WRAP("GL_MIRRORED_REPEAT")),
    Shot("28-clamp-to-edge", CH28_WALL, WALL, WRAP("GL_CLAMP_TO_EDGE")),
    Shot("28-clamp-to-border", CH28_WALL, WALL, WRAP("GL_CLAMP_TO_BORDER")),
]

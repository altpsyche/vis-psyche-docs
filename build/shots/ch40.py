from .common import M_TURN, NO_OUTLINE, Shot, State, View

CH40 = State("40", setup=M_TURN + NO_OUTLINE)
SUNSET_40 = View((-8.3, 1.5, -10.6), (-3.55, 0.9, 0.5), 24.0)
STRONG = "m_BloomThreshold = 0.5f; m_BloomIntensity = 0.2f; m_BloomBlurPasses = 10;"
# Process() runs on the HDR image of the frame before, which is the same picture.
# Without a blur pass it returns the bright areas, before they are blurred.
BLOOM = "m_Bloom->Process(m_HDRColorTexture)->GetID()"

SHOTS = [
    Shot("40-bloom-off", CH40, SUNSET_40, "m_EnableBloom = false;"),
    Shot("40-bloom-on", CH40, SUNSET_40, STRONG),
    Shot("40-bright-areas", CH40, SUNSET_40, STRONG + " m_BloomBlurPasses = 0;", texture=BLOOM),
    Shot("40-blurred", CH40, SUNSET_40, STRONG, texture=BLOOM),
]

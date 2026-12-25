"""Runs inside RenderDoc, started by frames.py. Captures one frame of a program and opens the
view for one picture. `pyrenderdoc` is the running RenderDoc window."""
import os
import time
import traceback

import qrenderdoc as qrd
import renderdoc as rd

ui = pyrenderdoc  # noqa: F821
folder = os.environ["FRAME_FOLDER"]  # for the capture and the file `done`
LIGHT = """struct GPUPointLight
{
    vec4 Position;
    vec4 Color;
    float Constant;
    float Linear;
    float Quadratic;
    float _pad;
};
GPUPointLight Lights[];"""


def capture(program):
    """Start the program, capture its frame 5, and stop it."""
    started = rd.ExecuteAndInject(program, os.path.dirname(program), "", [],
                                  f"{folder}/frame", rd.CaptureOptions(), False)
    target = rd.CreateTargetControl("", started.ident, "book", True)
    if not target:
        raise RuntimeError(f"the program did not start: {started.result}")
    target.QueueCapture(5, 1)
    path, end = "", time.time() + 40
    while not path and time.time() < end:
        message = target.ReceiveMessage(None)
        if message.type == rd.TargetControlMessageType.Disconnected:
            raise RuntimeError("the program ended before the capture")
        if message.type == rd.TargetControlMessageType.NewCapture:
            path = message.newCapture.path
    os.kill(target.GetPID(), 9)
    target.Shutdown()
    return path


def draws(actions, name):
    """The event numbers of all actions with this name, in order."""
    return [number for a in actions for number in
            ([a.eventId] if a.GetName(ui.GetStructuredFile()).startswith(name) else [])
            + draws(a.children, name)]


def select(name, index=0):
    event = draws(ui.CurRootActions(), name)[index]
    ui.SetEventID([], event, event, True)


def group(name):
    """The first draw call in the group with this name (Chapter 54)."""
    marker = next(a for a in ui.CurRootActions() if a.GetName(ui.GetStructuredFile()) == name)
    ui.SetEventID([], *[draws(marker.children, "glDraw")[0]] * 2, True)


def hide(window):
    ui.AddDockWindow(window.Widget(), qrd.DockReference.NoArea, None)


def show(picture):
    if picture == "07-mesh-viewer":
        select("glDrawArrays")
        ui.ShowMeshPreview()
    elif picture == "12-draw-call":
        select("glDrawElements")
        ui.ShowTextureViewer()
    elif picture == "35-instanced-call":
        select("glDrawElementsInstanced", -1)  # the first two draw the shadow map and the small preview
        ui.ShowTextureViewer()
    elif picture == "43-passes":
        hide(ui.GetAPIInspector())
        select("glDrawArrays")  # the skybox
        ui.ShowTextureViewer()
    elif picture == "44-light-buffer":
        select("glDrawElements", 10)  # the first object after the shadow pass
        buffer = ui.CurPipelineState().GetReadWriteResources(rd.ShaderStage.Fragment)[0].descriptor
        view = ui.ViewBuffer(buffer.byteOffset, buffer.byteSize, buffer.resource, LIGHT)
        ui.AddDockWindow(view.Widget(), qrd.DockReference.AddTo, ui.GetTextureViewer().Widget())
        ui.RaiseDockWindow(view.Widget())
    elif picture.startswith("54-"):
        hide(ui.GetAPIInspector())
        ui.ShowTextureViewer()
        if picture == "54-events-before":  # SSAO is the first draw call after the light culling
            culling = draws(ui.CurRootActions(), "glDispatchCompute")[0]
            event = min(e for e in draws(ui.CurRootActions(), "glDraw") if e > culling)
            ui.SetEventID([], event, event, True)
        else:
            group("SSAO" if picture == "54-events-after" else "Lighting")
        if picture == "54-resources":  # opens the list of the inputs
            ui.GetTextureViewer().ViewFollowedResource(
                qrd.FollowType.ReadOnly, rd.ShaderStage.Fragment, 2, 0)


try:
    path = capture(os.environ["FRAME_PROGRAM"])
    ui.LoadCapture(path, rd.ReplayOptions(), path, False, True)
    for window in (ui.GetPythonShell(), ui.GetTimelineBar(), ui.GetCaptureDialog()):
        hide(window)
    show(os.environ["FRAME_PICTURE"])
    result = "ok"
except Exception:
    result = traceback.format_exc()
with open(f"{folder}/done", "w") as file:
    file.write(result)

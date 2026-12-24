"""Mag-D View CAD section: view-only 3D models, 2D drawings, PCB boards and schematics.

Nothing here is imported until the CAD section is first opened, so the Data section starts as fast
as before and works even where the CAD libraries are not installed."""


def create_section(parent=None):
    try:
        import vtk
        vtk.vtkObject.GlobalWarningDisplayOff()   # VTK's console chatter, not errors
    except Exception:
        pass
    try:
        from PySide6.QtCore import QLoggingCategory
        QLoggingCategory.setFilterRules("qt.svg*.warning=false\nqt.svg.draw=false")
    except Exception:
        pass
    from .ui.section import CadSection
    return CadSection(parent)

import pythoncom
from win32com.client import Dispatch, gencache

pythoncom.CoInitialize()

api7 = gencache.EnsureModule(
    "{69AC2981-37C0-4379-84FD-5DD2F3C0A520}", 0, 1, 0
)
app7 = api7.IApplication(
    Dispatch("Kompas.Application.7")._oleobj_.QueryInterface(
        api7.IApplication.CLSID, pythoncom.IID_IDispatch
    )
)

kompas_doc = app7.ActiveDocument
print("ActiveDocument type:", type(kompas_doc))

drawing_doc = api7.IDrawingDocument(
    kompas_doc._oleobj_.QueryInterface(
        api7.IDrawingDocument.CLSID, pythoncom.IID_IDispatch
    )
)
print("IDrawingDocument type:", type(drawing_doc))
print("dir(drawing_doc):")
print(dir(drawing_doc))

# попробуем взять что-то похожее на листы
for name in dir(drawing_doc):
    if "sheet" in name.lower() or "layout" in name.lower() or "table" in name.lower():
        print("candidate:", name)

pythoncom.CoUninitialize()

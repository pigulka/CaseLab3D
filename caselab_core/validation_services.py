from __future__ import annotations
from typing import Any, Callable, Iterable
from .validation_models import ValidationIssue, ValidationReport, stable_hash

def _severity(value: Any) -> str:
    val=str(value or "INFO").upper()
    return {"OK":"ok","INFO":"info","AKCEPTOWANO":"accepted","UWAGA":"warning","BŁĄD":"error","ERROR":"error","WARNING":"warning"}.get(val,"info")

class ProjectValidationService:
    def validate(self, *, params: dict, holes: list, texts: list, constraints: list, external_constraint_issues: Iterable[str]=()) -> ValidationReport:
        issues=[]
        if not isinstance(params,dict):
            return ValidationReport("project",[ValidationIssue("error","PROJECT_NOT_OBJECT","Dane projektu nie są obiektem JSON.","Projekt")])
        for name,value in (("holes",holes),("texts",texts),("constraints",constraints)):
            if not isinstance(value,list): issues.append(ValidationIssue("error",f"{name.upper()}_NOT_LIST",f"Pole {name} nie jest listą.","Projekt"))
        for idx,hole in enumerate(holes if isinstance(holes,list) else []):
            if not isinstance(hole,dict): issues.append(ValidationIssue("error","HOLE_NOT_OBJECT",f"Otwór #{idx+1} nie jest obiektem.","Otwory")); continue
            for key in ("w","h","d","diameter"):
                if key in hole:
                    try:
                        if float(hole[key])<0: issues.append(ValidationIssue("error","NEGATIVE_HOLE_DIMENSION",f"Otwór #{idx+1} ma ujemny wymiar {key}.","Otwory",metadata={"index":idx,"field":key}))
                    except (TypeError,ValueError): issues.append(ValidationIssue("warning","INVALID_HOLE_DIMENSION",f"Otwór #{idx+1} ma nieliczbowy wymiar {key}.","Otwory"))
            if not hole.get("_core_id"):
                issues.append(ValidationIssue("warning","MISSING_HOLE_CORE_ID",f"Otwór #{idx+1} nie ma stabilnego identyfikatora rdzenia.","Otwory"))
        for idx,item in enumerate(texts if isinstance(texts,list) else []):
            if not isinstance(item,dict): issues.append(ValidationIssue("error","TEXT_NOT_OBJECT",f"Napis #{idx+1} nie jest obiektem.","Napisy"))
        for msg in external_constraint_issues or ():
            issues.append(ValidationIssue("error" if "cykl" in str(msg).lower() else "warning","CONSTRAINT_INTEGRITY",str(msg),"Więzy"))
        if not issues: issues.append(ValidationIssue("ok","PROJECT_STRUCTURE_OK","Struktura projektu i kolekcje danych są poprawne.","Projekt"))
        payload={"params":params,"holes":holes,"texts":texts,"constraints":constraints}
        return ValidationReport("project",issues,stable_hash(payload),metadata={"holes":len(holes),"texts":len(texts),"constraints":len(constraints)})

class AssemblyValidationService:
    def __init__(self,row_provider: Callable[[dict],list[dict]]): self.row_provider=row_provider
    def validate(self,params: dict) -> ValidationReport:
        rows=self.row_provider(params) or []
        issues=[]
        for idx,row in enumerate(rows):
            if not isinstance(row,dict):
                issues.append(ValidationIssue("error","INVALID_ASSEMBLY_ROW",f"Wynik #{idx+1} nie jest obiektem.","Złożenie")); continue
            title=str(row.get("title") or f"Kontrola {idx+1}")
            code=str(row.get("code") or title.upper().replace(" ","_")[:80])
            issues.append(ValidationIssue(_severity(row.get("status")),code,title,str(row.get("area") or "Złożenie"),str(row.get("detail") or title),row.get("value",""),metadata={k:v for k,v in row.items() if k not in ("action","fix")},legacy_row=dict(row)))
        return ValidationReport("assembly",issues,stable_hash(params),metadata={"rows":len(rows)})

class GeometryValidationService:
    def from_legacy_results(self,results: list[dict],project_payload: Any=None) -> ValidationReport:
        issues=[]
        for idx,row in enumerate(results or []):
            if not isinstance(row,dict): continue
            status=row.get("status") or row.get("result") or "INFO"
            component=str(row.get("part") or row.get("mode") or row.get("name") or f"Część {idx+1}")
            message=str(row.get("message") or row.get("detail") or row.get("status") or "Wynik kontroli geometrii")
            issues.append(ValidationIssue(_severity(status),str(row.get("code") or "GEOMETRY_RESULT"),message,component,str(row.get("detail") or message),metadata=dict(row),legacy_row=dict(row)))
        if not issues: issues.append(ValidationIssue("info","GEOMETRY_NOT_RUN","Pełna walidacja geometrii OpenSCAD nie została jeszcze uruchomiona.","Model 3D"))
        return ValidationReport("geometry",issues,stable_hash(project_payload) if project_payload is not None else "")

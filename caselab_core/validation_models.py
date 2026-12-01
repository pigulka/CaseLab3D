from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable
import hashlib, json

_SEVERITY_ORDER={"ok":0,"info":1,"accepted":1,"warning":2,"error":3}
_LABELS={"ok":"OK","info":"INFO","accepted":"AKCEPTOWANO","warning":"UWAGA","error":"BŁĄD"}

@dataclass(frozen=True)
class ValidationIssue:
    severity: str
    code: str
    message: str
    component: str = ""
    detail: str = ""
    value: Any = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    legacy_row: dict[str, Any] | None = None

    def __post_init__(self):
        sev=str(self.severity or "info").lower()
        if sev not in _SEVERITY_ORDER:
            object.__setattr__(self,"severity","info")
        else:
            object.__setattr__(self,"severity",sev)

    @property
    def severity_label(self): return _LABELS[self.severity]

@dataclass
class ValidationReport:
    scope: str
    issues: list[ValidationIssue] = field(default_factory=list)
    project_hash: str = ""
    checked_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def counts(self):
        out={k:0 for k in _SEVERITY_ORDER}
        for issue in self.issues: out[issue.severity]=out.get(issue.severity,0)+1
        return out
    @property
    def max_severity(self):
        return max((i.severity for i in self.issues),key=lambda s:_SEVERITY_ORDER[s],default="ok")
    @property
    def has_errors(self): return self.counts.get("error",0)>0
    @property
    def display_status(self):
        if self.scope=="assembly":
            if self.has_errors:return "ZŁOŻENIE NIEGOTOWE"
            if self.counts.get("warning",0):return "ZŁOŻENIE WYMAGA KONTROLI"
            return "ZŁOŻENIE GOTOWE"
        return {"error":"NIEPOPRAWNY","warning":"WYMAGA KONTROLI","accepted":"GOTOWY","info":"GOTOWY","ok":"GOTOWY"}[self.max_severity]
    def legacy_counts(self):
        c=self.counts
        return {"OK":c.get("ok",0)+c.get("info",0),"UWAGA":c.get("warning",0),"AKCEPTOWANO":c.get("accepted",0),"BŁĄD":c.get("error",0)}
    def to_legacy_rows(self):
        rows=[]
        for issue in self.issues:
            if issue.legacy_row is not None: rows.append(dict(issue.legacy_row)); continue
            rows.append({"status":issue.severity_label,"area":issue.component or self.scope,"title":issue.code,"detail":issue.detail or issue.message,"value":issue.value})
        return rows
    def to_text(self,title="RAPORT WALIDACJI"):
        lines=[title,"="*72,f"Zakres: {self.scope}",f"Data UTC: {self.checked_at}",f"Hash projektu: {self.project_hash or '—'}",""]
        for issue in self.issues:
            lines.append(f"[{issue.severity_label}] {issue.component or self.scope} — {issue.code}")
            lines.append(f"  {issue.message}")
            if issue.detail and issue.detail!=issue.message: lines.append(f"  {issue.detail}")
            lines.append("")
        c=self.legacy_counts(); lines.extend(["="*72,f"OK: {c['OK']} | Akceptowane: {c['AKCEPTOWANO']} | Ostrzeżenia: {c['UWAGA']} | Błędy: {c['BŁĄD']}",f"STATUS: {self.display_status}"])
        return "\n".join(lines)

def stable_hash(payload: Any) -> str:
    raw=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(",",":"),default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()

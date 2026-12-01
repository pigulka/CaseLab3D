from __future__ import annotations
import ast, copy, unittest
from pathlib import Path
from caselab_core.event_bus import EventBus
from caselab_core.facade import ProjectCoreFacade
from caselab_core.project_controller import ProjectController
from caselab_core.scad_service import ScadService
ROOT=Path(__file__).resolve().parents[1]; HW=ROOT/'caselab_ui/tabs/hardware_tabs.py'
TARGETS={'edit_selected_fan_module','edit_selected_perpendicular_pcb_mount','edit_selected_parallel_usb_pcb_mount','edit_selected_universal_inside_posts','edit_selected_screwless_small_pcb_mount'}
class App:
 def __init__(self,holes): self.holes=holes; self.text_items=[]; self.project_constraints=[]; self.current_project_path=None
def ctl():
 x=object(); return ProjectController(core=ProjectCoreFacade(),scad_service=ScadService(generator=lambda p,m:'// noop'),project_validation=x,assembly_validation=x,geometry_validation=x,event_bus=EventBus())
def hole(n,x,role=''): return {'name':n,'wall':'front_inside','type':'rounded','x':float(x),'y':0.0,'z':12.0,'w':5.0,'h':5.0,'group_id':'g','group_role':role}
class T(unittest.TestCase):
 def test_01_public_boundary(self): self.assertTrue(callable(getattr(ProjectController,'apply_hole_batch',None)))
 def test_02_payload_identity(self):
  hs=[hole('A',1),hole('B',2),hole('C',3)]; c=ctl(); a=App(hs); c.bind(a); c0=copy.deepcopy(hs[2]); u=copy.deepcopy(hs[0]); u['x']=11.25; d=hole('D',9); r=c.apply_hole_batch(a,updates={0:u},removals=[1],additions=[d],source='R4.2'); self.assertEqual(a.holes,[u,c0,d]); self.assertEqual(r.revision_after-r.revision_before,1)
 def test_03_single_event(self):
  c=ctl(); a=App([hole('A',1),hole('B',2)]); c.bind(a); seen=[]; tok=c.events.subscribe('project.model.changed',seen.append,weak=False); u0=copy.deepcopy(a.holes[0]); u1=copy.deepcopy(a.holes[1]); u0['x']=5; u1['x']=6; c.apply_hole_batch(a,updates={0:u0,1:u1},source='R4.2'); c.events.unsubscribe(tok); self.assertEqual(len(seen),1); self.assertEqual(seen[0].payload['operation'],'batch')
 def test_04_deterministic(self):
  def run():
   c=ctl(); a=App([hole('A',1),hole('B',2)]); c.bind(a); u=copy.deepcopy(a.holes[0]); u['x']=7.5; c.apply_hole_batch(a,updates={0:u},removals=[1],additions=[hole('C',4)],source='R4.2'); return c.core.snapshot().to_json(),[(e.topic,dict(e.payload)) for e in c.events.history() if e.topic=='project.model.changed']
  self.assertEqual(run(),run())
 def test_05_target_editors_no_direct_mutation(self):
  t=ast.Module(body=[n for f in [HW,*sorted((ROOT/'caselab_ui/tabs/hardware').glob('*.py'))] for n in ast.parse(f.read_text(encoding='utf-8')).body],type_ignores=[]); fs={n.name:n for n in ast.walk(t) if isinstance(n,ast.FunctionDef) and n.name in TARGETS}; off=[]; calls=set()
  for name,n in fs.items():
   for x in ast.walk(n):
    if isinstance(x,ast.Call) and isinstance(x.func,ast.Name) and x.func.id=='_commit_hardware_hole_batch': calls.add(name)
    tg=[]
    if isinstance(x,ast.Assign): tg=x.targets
    elif isinstance(x,(ast.AnnAssign,ast.AugAssign)): tg=[x.target]
    elif isinstance(x,ast.Delete): tg=x.targets
    for q in tg:
     if isinstance(q,ast.Subscript) and isinstance(q.value,ast.Attribute) and isinstance(q.value.value,ast.Name) and q.value.value.id=='self' and q.value.attr=='holes': off.append((name,x.lineno))
    if isinstance(x,ast.Call) and isinstance(x.func,ast.Attribute) and x.func.attr in {'append','extend','insert','pop','remove','clear'}:
     o=x.func.value
     if isinstance(o,ast.Attribute) and isinstance(o.value,ast.Name) and o.value.id=='self' and o.attr=='holes': off.append((name,x.lineno))
  self.assertEqual(off,[]); self.assertEqual(calls,TARGETS)
if __name__=='__main__': unittest.main()

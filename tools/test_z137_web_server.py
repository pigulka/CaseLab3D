"""Z137: eksport i format projektu web zgodne z desktopem."""
import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request,urlopen
from urllib.error import HTTPError
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import caselab_web_server as web
from _pytest_server_helpers import start_server_thread, stop_server_thread
from caselab_core.async_exporter import AsyncExporter
class WebParityTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
  self.patcher=patch.multiple(web,OUTPUT=self.root,PROJECTS=self.root);self.patcher.start();web.RENDER_JOBS.clear()
 def tearDown(self):self.patcher.stop();self.tmp.cleanup()
 def test_full_project(self):
  source=dict(wall=2,wall_back=4,tilting_display_enabled=True,tilting_display_angle_deg=45,z47_parametric_tft_pocket_enabled=False,holes=[dict(_core_id='A',feature_mode='recess',feature_depth=1.7,enabled=False)])
  result=web.prepare_full_project({'_type':'CaseLab3D_project_wrapper','params':source})
  for k,v in source.items():self.assertEqual(result[k],v)
  result['holes'][0]['feature_depth']=9;self.assertEqual(source['holes'][0]['feature_depth'],1.7)
 def test_render_and_large_stdout(self):
  target=self.root/'test_body.stl';target.write_text('ORIGINAL');source=dict(name='test');original=AsyncExporter._run_command
  for success in (False,True):
   def run(runner,job,cmd):
    output=cmd[cmd.index('-o')+1]
    code="import pathlib,sys;print('x'*300000);pathlib.Path(sys.argv[1]).write_bytes(b'NEW'*100);sys.exit("+str(0 if success else 1)+")"
    return original(runner,job,[sys.executable,'-S','-c',code,output])
   job=web.reserve_render(source,'body',False)
   with patch.object(web,'find_openscad',return_value='openscad'),patch.object(web,'generate_full_scad',return_value='cube(1);'),patch.object(web.WebExportRunner,'_run_command',run):web._render_worker(job,source,'body',False)
   self.assertEqual(web.RENDER_JOBS[job]['status'],'done' if success else 'error')
   self.assertEqual(target.read_bytes(),b'NEW'*100 if success else b'ORIGINAL');self.assertEqual(list(self.root.iterdir()),[target])
 def test_cancel_and_busy(self):
  job=web.reserve_render({},'body',False)
  with self.assertRaises(RuntimeError):web.reserve_render({},'lid',False)
  web.RENDER_JOBS[job]['cancel_event'].set()
  with patch.object(web,'find_openscad') as find:web._render_worker(job,{},'body',False);find.assert_not_called()
  self.assertEqual(web.RENDER_JOBS[job]['status'],'cancelled')
 def test_http_save_and_status(self):
  server=web.create_local_server(0);thread=start_server_thread(server);base=f'http://127.0.0.1:{server.server_address[1]}'
  def request(path,body=None):
   data=json.dumps(body).encode() if body is not None else None
   with urlopen(Request(base+path,data=data,headers={'Content-Type':'application/json'}),timeout=3) as response:return json.load(response)
  try:
   request('/api/save',{'project':{'name':'keep','holes':[{'w':6}],'tilting_display_angle_deg':45}})
   saved=(self.root/'keep.caselab.json').read_bytes()
   for invalid in ({'name':'keep','holes':[42]},{'name':'keep','case_w':float('nan')}):
    with self.assertRaises(HTTPError) as caught:request('/api/save',{'project':invalid})
    self.assertEqual(caught.exception.code,400);self.assertEqual((self.root/'keep.caselab.json').read_bytes(),saved)
   self.assertEqual(json.loads(saved)['tilting_display_angle_deg'],45)
   job=web.reserve_render({},'body',False);self.assertEqual(request('/api/render/status/'+job)['status'],'queued');request('/api/render/cancel',{'job_id':job});self.assertTrue(web.RENDER_JOBS[job]['cancel_event'].is_set())
  finally:stop_server_thread(server,thread)
 def test_tft_parts(self):
  engine=type('Engine',(),{'generate_scad':lambda self,params,part:part})()
  with patch.object(web,'load_desktop_engine',return_value=engine):
   for part in ('tilting_display_panel','tilting_display_retainer','tilting_display_pin','tilting_display_set','half_upper'):self.assertEqual(web.generate_full_scad({},part),part)
if __name__=='__main__':unittest.main(verbosity=2)

from __future__ import annotations
import http.client, importlib, json, sys, tempfile, unittest, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
from _pytest_server_helpers import start_server_thread, stop_server_thread
HTML=(ROOT/'web'/'index.html').read_text(encoding='utf-8')
JS=(ROOT/'web'/'app.js').read_text(encoding='utf-8')

class FakeRenderer:
    def __init__(self): self.calls=[]
    def __call__(self, command, target, kind):
        self.calls.append((list(command), Path(target), kind))
        Path(target).parent.mkdir(parents=True, exist_ok=True)
        if kind=='png': Path(target).write_bytes(b'\x89PNG\r\n\x1a\nFAKE-R76')
        else: Path(target).write_bytes(b'solid caselab\nendsolid caselab\n')
        return 0, '', ''

class R76ExportParityTests(unittest.TestCase):
    def setUp(self):
        from caselab_core.artifact_pipeline import ExportArtifactPipeline
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        self.renderer=FakeRenderer()
        self.project={
            'name':'R7_6','case_w':80.0,'case_l':100.0,'case_h':40.0,'wall':2.0,
            'wall_front':2.0,'wall_back':2.0,'wall_left':2.0,'wall_right':2.0,'bottom':2.0,'lid_th':2.0,'corner_r':4.0,
            'front_panel_enabled':True,'back_panel_enabled':True,
            'lid_display_enabled':True,'lid_display_window_w':38.0,'lid_display_window_h':18.0,
            'lid_display_bezel_enabled':True,'lid_display_bezel_outer_w':46.0,'lid_display_bezel_outer_h':26.0,
            'lid_display_bezel_window_w':38.0,'lid_display_bezel_window_h':18.0,
            'battery_enabled':True,'battery_cover_enabled':True,
            'holes':[],'texts':[],'text_items':[],'displays':[],'constraints':[],'_project_constraints':[],
        }
        def scad(project, mode): return f'// mode={mode}\ncube([1,1,1]);\n'
        self.pipeline=ExportArtifactPipeline(output_root=self.root/'out', cache_root=self.root/'cache', openscad='openscad', scad_generator=scad, renderer=self.renderer)
    def tearDown(self): self.tmp.cleanup()

    def test_complete_stl_set_zip_and_cache_reuse(self):
        first=self.pipeline.export_complete_stl_set(self.project)
        self.assertFalse(first['cache_hit']); self.assertTrue(Path(first['zip_path']).is_file())
        with zipfile.ZipFile(first['zip_path']) as z:
            names=set(z.namelist())
        for expected in ('STL/body.stl','STL/lid.stl','STL/panel_front.stl','STL/panel_back.stl','STL/display_bezel.stl','STL/battery_cover.stl'):
            self.assertIn(expected,names)
        calls=len(self.renderer.calls); self.assertGreaterEqual(calls,6)
        second=self.pipeline.export_complete_stl_set(self.project)
        self.assertTrue(second['cache_hit']); self.assertEqual(calls,len(self.renderer.calls)); self.assertEqual(first['fingerprint'],second['fingerprint'])

    def test_png_viewset_contains_iso_front_side_exploded_and_cache(self):
        first=self.pipeline.export_png_viewset(self.project)
        self.assertFalse(first['cache_hit'])
        self.assertEqual({'isometric','front','side','exploded'},set(first['views']))
        with zipfile.ZipFile(first['zip_path']) as z:
            for view in first['views']: self.assertIn(f'PNG/{view}.png',z.namelist())
        calls=len(self.renderer.calls)
        second=self.pipeline.export_png_viewset(self.project)
        self.assertTrue(second['cache_hit']); self.assertEqual(calls,len(self.renderer.calls))

    def test_full_package_has_scad_stl_png_project_and_report(self):
        result=self.pipeline.export_profile(self.project,'FULL_PACKAGE')
        self.assertEqual('FULL_PACKAGE',result['profile']); self.assertTrue(Path(result['zip_path']).is_file())
        with zipfile.ZipFile(result['zip_path']) as z: names=set(z.namelist())
        self.assertTrue(any(x.startswith('SCAD/') and x.endswith('.scad') for x in names))
        self.assertTrue(any(x.startswith('STL/') and x.endswith('.stl') for x in names))
        self.assertTrue(any(x.startswith('PNG/') and x.endswith('.png') for x in names))
        self.assertIn('PROJECT/project.json',names); self.assertIn('REPORTS/summary.md',names)

    def test_profiles_are_stable_and_semantically_distinct(self):
        from caselab_core.artifact_pipeline import EXPORT_PROFILES
        self.assertEqual(('TEST','PRINT','PRESENTATION','FULL_PACKAGE'),tuple(EXPORT_PROFILES))
        self.assertFalse(EXPORT_PROFILES['TEST']['png'])
        self.assertTrue(EXPORT_PROFILES['PRINT']['stl'])
        self.assertTrue(EXPORT_PROFILES['PRESENTATION']['png'])
        self.assertTrue(EXPORT_PROFILES['FULL_PACKAGE']['scad'])

    def test_web_ui_exposes_export_parity_controls_without_export_business_logic(self):
        combined=HTML+JS
        for token in ('exportProfile','completeStlSetBtn','pngViewsetBtn','printPackageBtn','exportGallery','/api/export/complete-stl','/api/export/png-viewset','/api/export/package'):
            self.assertIn(token,combined)
        for forbidden in ('new JSZip(', 'OpenSCADRenderer(', 'project_fingerprint =', 'zip.file('): self.assertNotIn(forbidden,JS)

    def test_core_pipeline_is_headless(self):
        src=(ROOT/'caselab_core'/'artifact_pipeline.py').read_text(encoding='utf-8')
        for token in ('tkinter','caselab_ui','caselab_app','messagebox','filedialog'): self.assertNotIn(token,src)


class R76WebExportApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.web=importlib.import_module('caselab_web_server')
    def setUp(self):
        from caselab_core.artifact_pipeline import ExportArtifactPipeline
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name); self.renderer=FakeRenderer()
        self.old_output,self.old_runtime=self.web.OUTPUT,self.web.RUNTIME
        self.web.OUTPUT=self.root/'out'; self.web.RUNTIME=self.root/'runtime'
        self.web.OUTPUT.mkdir(parents=True,exist_ok=True); self.web.RUNTIME.mkdir(parents=True,exist_ok=True)
        def scad(project,mode): return f'// {mode}\ncube([1,1,1]);\n'
        self.pipeline=ExportArtifactPipeline(output_root=self.web.OUTPUT,cache_root=self.web.RUNTIME/'artifact_cache',openscad='openscad',scad_generator=scad,renderer=self.renderer)
        self.old_factory=self.web.create_artifact_pipeline; self.web.create_artifact_pipeline=lambda: self.pipeline
        self.server=self.web.create_local_server(0); self.thread=start_server_thread(self.server); self.host,self.port=self.server.server_address
    def tearDown(self):
        stop_server_thread(self.server, self.thread); self.web.create_artifact_pipeline=self.old_factory; self.web.OUTPUT,self.web.RUNTIME=self.old_output,self.old_runtime; self.tmp.cleanup()
    def request(self,method,path,body=None):
        c=http.client.HTTPConnection(self.host,self.port,timeout=10); raw=None if body is None else json.dumps(body).encode(); headers={'Content-Type':'application/json'} if raw else {}; c.request(method,path,raw,headers); r=c.getresponse(); data=json.loads(r.read().decode()); status=r.status; c.close(); return status,data
    def project(self):
        return {'name':'R76 API','case_w':70.0,'case_l':90.0,'case_h':30.0,'wall':2.0,'wall_front':2.0,'wall_back':2.0,'wall_left':2.0,'wall_right':2.0,'bottom':2.0,'lid_th':2.0,'corner_r':4.0,'holes':[],'texts':[],'text_items':[],'displays':[],'constraints':[],'_project_constraints':[]}
    def test_web_export_endpoints_return_downloadable_archives_and_profiles(self):
        status,profiles=self.request('GET','/api/export/profiles'); self.assertEqual(200,status); self.assertIn('FULL_PACKAGE',profiles['profiles'])
        for endpoint,extra in [('/api/export/complete-stl',{}),('/api/export/png-viewset',{}),('/api/export/package',{'profile':'FULL_PACKAGE'})]:
            status,data=self.request('POST',endpoint,{'project':self.project(),**extra}); self.assertEqual(200,status); self.assertTrue(data['ok']); self.assertTrue(data['zip_url'].startswith('/downloads/')); self.assertRegex(data['fingerprint'],r'^[0-9a-f]{64}$')
            c=http.client.HTTPConnection(self.host,self.port,timeout=10); c.request('GET',data['zip_url']); r=c.getresponse(); payload=r.read(); c.close(); self.assertEqual(200,r.status); self.assertTrue(payload.startswith(b'PK'))

if __name__=='__main__': unittest.main(verbosity=2)

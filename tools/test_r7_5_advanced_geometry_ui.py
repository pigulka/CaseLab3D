from __future__ import annotations
import http.client, importlib, json, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
from _pytest_server_helpers import start_server_thread, stop_server_thread
HTML = (ROOT/'web'/'index.html').read_text(encoding='utf-8')
JS = (ROOT/'web'/'app.js').read_text(encoding='utf-8')

class R75AdvancedGeometryUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.web = importlib.import_module('caselab_web_server')
    def setUp(self):
        self.web.reset_command_gateway_for_tests()
        self.server = self.web.create_local_server(0)
        self.thread = start_server_thread(self.server)
        self.host,self.port=self.server.server_address
    def tearDown(self):
        stop_server_thread(self.server, self.thread); self.web.shutdown_renders()
    def post(self,path,body):
        c=http.client.HTTPConnection(self.host,self.port,timeout=20); raw=json.dumps(body).encode(); c.request('POST',path,raw,{'Content-Type':'application/json'}); r=c.getresponse(); data=json.loads(r.read().decode()); s=r.status; c.close(); return s,data
    def base(self):
        project=json.loads((ROOT/'PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json').read_text(encoding='utf-8-sig'))
        project.update({'name':'R7.5','case_w':80.0,'case_l':100.0,'case_h':40.0,'wall':2.0,'wall_front':2.0,'wall_back':2.0,'wall_left':2.0,'wall_right':2.0,'bottom':2.0,'lid_th':2.0,'corner_r':4.0,'shell_split_z':22.0,'holes':[],'texts':[],'text_items':[],'displays':[],'constraints':[],'_project_constraints':[]})
        return project
    def command(self,project,command,payload):
        return self.post('/api/command',{'project':project,'command':command,'payload':payload,'source':'r7.5-test'})
    def scad(self,project,mode='assembly'):
        s,d=self.post('/api/core',{'operation':'generate_scad','project':project,'mode':mode}); self.assertEqual(200,s); return d['result']['code']

    def test_real_preset_catalog_exposes_compound_fan_and_instantiates_it(self):
        s,c=self.post('/api/core',{'operation':'preset_catalog'}); self.assertEqual(200,s)
        cat=c['catalog']; self.assertGreater(cat['count'],300)
        fan=[x for x in cat.get('items',[]) if 'FAN 40' in x.get('name','').upper() and x.get('compound')]
        self.assertTrue(fan,'Web catalog must expose compound FAN presets')
        name=fan[0]['name']; s,r=self.command(self.base(),'preset.instantiate',{'name':name,'overrides':{'wall':'front','translate':{'x':3.0,'y':0.0,'z':20.0}}})
        self.assertEqual(200,s); self.assertGreater(len(r['snapshot']['holes']),1)
        holes=r['snapshot']['holes']; self.assertIn('preset_instance_id',holes[0]); self.assertGreater(len({(h.get('x'),h.get('y'),h.get('z')) for h in holes}),3)
        code=self.scad(r['snapshot']); self.assertIn('fan_grill_cross',code); self.assertIn('fan_support_ring',code)

    def test_wallpaper_and_riveted_theme_are_headless_system_presets_and_generate_scad(self):
        p=self.base(); s,r=self.command(p,'preset.instantiate',{'name':'@advanced:wallpaper','overrides':{'wall':'lid','pattern':'HEX MESH','mode':'recess','depth':0.45,'margin':4.0}}); self.assertEqual(200,s)
        self.assertTrue(any(h.get('wallpaper_generated') for h in r['snapshot']['holes']))
        code=self.scad(r['snapshot'],'lid'); self.assertIn('wallpaper',code.lower())
        s,t=self.command(r['snapshot'],'preset.instantiate',{'name':'@advanced:riveted_crate','overrides':{'profile':'STANDARD','walls':['front','back','lid'],'components':['skin','edge','seam']}}); self.assertEqual(200,s)
        holes=t['snapshot']['holes']; self.assertTrue(any(h.get('wallpaper_riveted_metal') for h in holes)); self.assertTrue(any(h.get('edge_armor_config') for h in holes)); self.assertTrue(any(h.get('panel_seam_config') for h in holes))
        code=self.scad(t['snapshot']); self.assertIn('A42 EDGE ARMOR',code); self.assertIn('A43 CONTINUOUS PANEL SEAM',code)

    def test_b3_cantilever_panel_and_bezel_parameters_generate_shared_scad(self):
        p=self.base(); s,r=self.command(p,'preset.instantiate',{'name':'@advanced:cantilever_b3','overrides':{}}); self.assertEqual(200,s)
        q=r['snapshot']; self.assertTrue(q['shell_cantilever_enabled']); self.assertTrue(q['shell_cantilever_outward'])
        changes={'front_panel_enabled':True,'front_panel_mount':'wsuwany','panel_rail_w':2.4,'panel_rail_d':1.8,'panel_guide_top_clearance':0.9,'lid_display_enabled':True,'lid_display_window_w':38.0,'lid_display_window_h':18.0,'lid_display_bezel_enabled':True,'lid_display_bezel_outer_w':46.0,'lid_display_bezel_outer_h':26.0,'lid_display_bezel_window_w':38.0,'lid_display_bezel_window_h':18.0,'lid_display_bezel_fit_clearance':0.2,'lid_display_bezel_insert_depth':2.4,'lid_display_bezel_insert_wall':0.8,'lid_display_bezel_lock_enabled':True,'lid_display_bezel_lock_size':0.25,'lid_display_bezel_lock_h':0.6,'lid_display_bezel_rim_enabled':True,'lid_display_bezel_rim_w':1.2,'lid_display_bezel_rim_h':0.8}
        s,r=self.command(q,'project.patch_params',{'changes':changes}); self.assertEqual(200,s)
        code=self.scad(r['snapshot'],'assembly'); self.assertIn('shell_cantilever_enabled = 1',code); self.assertIn('module lid_display_bezel()',code); self.assertIn('lid_display_bezel_enabled = true',code)

    def test_web_ui_contains_all_r75_advanced_sections(self):
        for token in ('advancedGeometry','advancedPresetCatalog','wallpaperPattern','wallpaperRivetPitch','edgeArmorStyle','panelSeamStyle','rivetedThemeProfile','applyCantileverB3','cantileverApply','front_slide_left_rail_w','front_slide_stop_x','back_slide_right_rail_d','lid_display_bezel_lock_inside_shift','lid_display_bezel_fit_test_length','panelAdvancedApply','tftBezelApply','tftBezelFitStatus'):
            self.assertIn(token,HTML+JS)
        self.assertIn("@advanced:wallpaper",JS); self.assertIn("@advanced:riveted_crate",JS); self.assertIn("@advanced:cantilever_b3",JS)
        self.assertIn("sendProjectCommand('preset.instantiate'",JS); self.assertIn("sendProjectCommand('project.patch_params'",JS)

    def test_r75_frontend_keeps_geometry_business_logic_out_of_js(self):
        forbidden=('generate_wallpaper_elements','make_edge_armor_config','make_panel_seam_config','shell_cantilever_collision_notes=','lid_display_bezel_fit_clearance =')
        for token in forbidden: self.assertNotIn(token,JS)

    def test_advanced_core_module_is_headless(self):
        path=ROOT/'caselab_core'/'advanced_geometry_presets.py'; self.assertTrue(path.exists())
        src=path.read_text(encoding='utf-8')
        for token in ('tkinter','caselab_ui','caselab_app','messagebox','filedialog'): self.assertNotIn(token,src)

if __name__=='__main__': unittest.main(verbosity=2)

import sys, json, time, traceback
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from caselab_app.application import CaseLabApp
app=None
try:
    t=time.perf_counter(); app=CaseLabApp(); dt=time.perf_counter()-t
    app.update_idletasks(); app.update()
    out={
      'startup_s': round(dt,3),
      'tabs':[app.notebook.tab(t,'text') for t in app.notebook.tabs()],
      'current':app.get_current_tab_title(),
      'has_tft':hasattr(app,'tab_tft'),
      'tft_children':len(app.tab_tft.winfo_children()) if hasattr(app,'tab_tft') else None,
      'lid_children':len(app.tab_lid.winfo_children()) if hasattr(app,'tab_lid') else None,
      'tft_master_parent': str(app.tft_present_check.winfo_toplevel()) if hasattr(app,'tft_present_check') else None,
      'select_tft': app.select_app_tab('tab_tft') if hasattr(app,'tab_tft') else False,
    }
    app.update_idletasks(); app.update()
    out['after_select']=app.get_current_tab_title()
    # jump through a display target
    out['jump_display']=app.jump_to_selected_element_settings('display', {'target':'lid_display_frame'})
    app.update_idletasks(); app.update()
    out['after_jump_display']=app.get_current_tab_title()
    out['jump_lid_post']=app.jump_to_selected_element_settings('display', {'target':'lid_post_fl'})
    app.update_idletasks(); app.update()
    out['after_jump_lid_post']=app.get_current_tab_title()
    print(json.dumps(out, ensure_ascii=False, indent=2))
except Exception:
    traceback.print_exc()
    raise
finally:
    if app is not None:
        try: app.destroy()
        except Exception: pass

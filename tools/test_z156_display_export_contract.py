from copy import deepcopy
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from caselab_web_server import validate_managed_display_export_contract


def project():
    return {
        '_web_displays': [{
            'id':'screen','name':'Ekran','wall':'front','x':0,'y':0,'z':9,
            'window_w':24.0,'window_h':12.0,'module_w':28.0,'module_h':16.0,
            'recess_depth':0.0,'enabled':True,'locked':False,
        }],
        'holes': [{
            'id':'screen:window','_core_id':'screen:window','_display_module_id':'screen',
            '_display_role':'window','wall':'front','x':0,'y':0,'z':9,
            'w':24.0,'h':12.0,'type':'rect','feature_mode':'cut','feature_depth':1,
            'enabled':True,
        }]
    }

p=project();validate_managed_display_export_contract(p)

# Gabaryt modułu nie może stać się wycięciem na wylot.
bad=deepcopy(p);bad['holes'][0]['w']=28.0;bad['holes'][0]['h']=16.0
try:
    validate_managed_display_export_contract(bad)
    raise AssertionError('guard did not reject module-sized window')
except ValueError as exc:
    assert 'Eksport zatrzymany' in str(exc)

bad=deepcopy(p);bad['holes'].append({
    'id':'screen:module','_core_id':'screen:module','_display_module_id':'screen',
    'wall':'front','w':28.0,'h':16.0,'feature_mode':'cut','enabled':True,
})
try:
    validate_managed_display_export_contract(bad)
    raise AssertionError('guard did not reject second CUT')
except ValueError as exc:
    assert 'dodatkowy CUT' in str(exc)

# Moduł może mieć kieszeń od środka, ale tylko jako recess.
pocket=deepcopy(p)
pocket['_web_displays'][0]['recess_depth']=1.0
pocket['holes'].append({
    'id':'screen:pocket','_core_id':'screen:pocket','_display_module_id':'screen',
    '_display_role':'module_recess','wall':'front_inside','w':28.0,'h':16.0,
    'feature_mode':'recess','feature_depth':1.0,'enabled':True,
})
validate_managed_display_export_contract(pocket)
print('Z157 display export contract PASS')

# W konstrukcji 2 połówki pionowy TFT może przecinać seam BODY/LID.
half = project()
half.update({
    'shell_construction_mode':'2 połówki poziome',
    'case_h':42.0,
    'shell_split_z':21.0,
    'shell_upper_top_th':2.0,
})
half['_web_displays'][0]['window_h']=20.0
half['_web_displays'][0]['module_h']=24.0
half['_web_displays'][0]['z']=20.0
half['holes'][0]['z']=20.0
half['holes'][0]['h']=20.0
validate_managed_display_export_contract(half)
assert half['_web_displays'][0]['_display_half'] == 'split'

# Nadal pilnujemy całkowitej wysokości roboczej ściany.
too_high = deepcopy(half)
too_high['_web_displays'][0]['z'] = 40.0
too_high['holes'][0]['z'] = 40.0
try:
    validate_managed_display_export_contract(too_high)
    raise AssertionError('guard did not reject out-of-range display')
except ValueError as exc:
    assert 'poza wysokość roboczą ściany' in str(exc)

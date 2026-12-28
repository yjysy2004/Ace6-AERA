"""Build the repository's original UI test target, without unrelated Android-only dependencies."""
from pathlib import Path
import re,subprocess as sp,sys,os
source=Path('aera-core/aeraui/tests');dest=source.parent/'ci-ui';dest.mkdir()
for f in source.iterdir():
    if f.name!='CMakeLists.txt':(dest/f.name).symlink_to(f.resolve())
s=(source/'CMakeLists.txt').read_text();cm=s[:s.index('add_test(NAME terminal_responsive_layout')]
cm+='''
find_package(OpenSSL REQUIRED)
find_package(jsoncpp CONFIG REQUIRED)
find_package(tinyxml2 CONFIG REQUIRED)
add_library(rescue STATIC ../features/developer/android_adb_rescue.cpp ../features/backup/android_packages_xml.cpp)
target_include_directories(rescue PUBLIC ../include)
target_link_libraries(rescue PUBLIC JsonCpp::JsonCpp OpenSSL::Crypto tinyxml2::tinyxml2)
target_link_libraries(ui_check PRIVATE rescue)
target_compile_definitions(ui_check PRIVATE AERA_SUPPORT_FINGERPRINT=1)
add_executable(unlock_touch_gate_test unlock_touch_gate_test.cpp)
target_include_directories(unlock_touch_gate_test PRIVATE ../core)
target_compile_options(unlock_touch_gate_test PRIVATE -UNDEBUG)
target_link_libraries(unlock_touch_gate_test PRIVATE lvgl)
add_test(NAME unlock_requires_fresh_touch COMMAND unlock_touch_gate_test)
'''
cases=re.findall(r'add_test\(NAME\s+\S+\s+COMMAND ui_check\s+[^)]+\)',s);assert len(cases)>=54
# These multi-resolution sweeps render 24-32 layouts each. Keep the rest bounded at 45 s.
cases_cmake='\n'.join(cases)+'''
set_tests_properties(wide_screen_pages_and_reboot manual_slot_switch_warning boot_slot_context_ui PROPERTIES TIMEOUT 360)
set_tests_properties(ui_confirmation_navigation_preferences PROPERTIES TIMEOUT 240)
'''
(dest/'CMakeLists.txt').write_text(cm+cases_cmake)
sp.run(['cmake','-G','Ninja','-S',dest,'-B','ui-build','-DLVGL_DIR='+str(Path('lvgl').resolve()),'-DCMAKE_C_FLAGS=-O2','-DCMAKE_CXX_FLAGS=-O1','-DCMAKE_C_COMPILER_LAUNCHER=ccache','-DCMAKE_CXX_COMPILER_LAUNCHER=ccache'],check=True)
sp.run(['cmake','--build','ui-build','--parallel','3','--target','ui_check','unlock_touch_gate_test'],check=True)
r=sp.run(['ctest','--test-dir','ui-build','--output-on-failure','--timeout','45','--output-junit','ui.xml'])
import xml.etree.ElementTree as ET
rows=ET.parse('ui-build/ui.xml').findall('.//testcase');assert len(rows)==len(cases)+1
with open('ui.md','w') as f:
    print('## LVGL 模拟界面 · 仓库源码，不代表真机\n',file=f)
    for t in rows:print('-', 'PASS' if t.attrib.get('status')=='run' and not len(t.findall('failure')) else 'CHECK',t.attrib['name'],t.attrib.get('time','?')+'s',file=f)
r.check_returncode()

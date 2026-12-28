"""Fail for a host build, unexpected dynamic dependencies or a non-PIE Android executable."""
import subprocess as sp,re
from pathlib import Path
p=Path('build/native/aera-cellular-provider')
def readelf(option):return sp.check_output(['readelf','-W',option,p],text=True)
assert 'AArch64' in readelf('-h') and '/system/bin/linker64' in readelf('-l')
dyn=readelf('-d');assert 'PIE' in dyn
libs=set(re.findall(r'\(NEEDED\).*?\[(.*?)\]',dyn));assert libs=={'libc++_shared.so','libc.so','libdl.so','libm.so'},libs
assert b'RAT mode preference disabled' in p.read_bytes()
print('Android arm64 PIE, dependency list OK')

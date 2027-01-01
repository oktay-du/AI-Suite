import os,sys,stat
from pathlib import Path
from unittest.mock import patch
root=Path(sys.argv[1]).absolute()
appsdir=Path(sys.argv[2]).absolute()
assert root.is_dir() and appsdir.is_dir()
sys.path.insert(0,str(root/'qwen4-stack'))
import suite_operations as ops
import suite_apps as apps
def guard(event,args):
    if event in ('os.system','subprocess.Popen','socket.connect','socket.bind'):
        raise AssertionError('No external program or socket allowed')
sys.addaudithook(guard)
paths=apps.paths(appsdir,False)
for key,path in paths.items():
    assert path.is_file() and os.access(path,os.X_OK)
    print(key,'present')
for key,name in ops.PROGRAMS.items():
    keyvar='SUITE_PROGRAM_'+name.upper().replace('-','_')
    with patch.dict(os.environ,{keyvar:str(paths[name]),'SUITE_COMFY_MAIN':str(appsdir/'ComfyUI/main.py')}):
        args=ops.command(key)
        assert args[0]==str(paths[name])
        if name=='comfy':
            assert args[1]==str(appsdir/'ComfyUI/main.py')
        print(key,'resolved',keyvar)
    with patch.dict(os.environ,{keyvar:'unapproved.exe'}):
        try:ops.command(key)
        except PermissionError:pass
        else:raise AssertionError(key)
    assert 'qa-probe' not in ops.PROGRAMS
print('PASS explicit overrides and relative path rejection, no launch')

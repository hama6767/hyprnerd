#!/usr/bin/env python3
"""Exercise installed tools and editor configuration without touching real accounts."""
import json,os,pathlib,shutil,subprocess,sys,tempfile
H=pathlib.Path.home()
def call(*args):return subprocess.check_output(args,text=True,stderr=subprocess.STDOUT).strip()
for executable,flag in [('nvim','--version'),('lazygit','--version'),('atuin','--version'),('lazydon','--help'),('tree-sitter','--version'),('rg','--version'),('fd','--version'),('spf','--version')]:
    out=call(str(H/'.local/bin'/executable),flag);assert out;print('PASS',executable,out.splitlines()[0])
pins=json.loads((pathlib.Path(__file__).resolve().parents[1]/'foundation/nvim/lazy-lock.json').read_text())
installed=json.loads((H/'.config/nvim/lazy-lock.json').read_text())
mismatches=[name for name,pin in pins.items() if installed.get(name,{}).get('commit')!=pin['commit']]
assert not mismatches,'LazyVim plugin pins differ; run bootstrap.py --apply: '+', '.join(mismatches)
print('PASS LazyVim managed plugin pins')
with tempfile.TemporaryDirectory(prefix='hyprnerd-check-') as temporary:
    marker=pathlib.Path(temporary)/'editor.json'
    lua='local plugins={}; for name,p in pairs(require("lazy.core.config").plugins) do plugins[name]=p.dir end; vim.fn.writefile({vim.json.encode({number=vim.o.number,relative=vim.o.relativenumber,lazyvim=package.loaded["lazyvim"]~=nil,plugins=plugins})},'+json.dumps(str(marker))+')'
    subprocess.run([str(H/'.local/bin/nvim'),'--headless','+lua '+lua,'+qa'],check=True,timeout=120)
    values=json.loads(marker.read_text());plugins=values.pop('plugins');assert all(values.values()),values;print('PASS LazyVim and relative line numbers')
    mismatches=[name for name,pin in pins.items() if name not in plugins or call('git','-C',plugins[name],'rev-parse','HEAD')!=pin['commit']]
    assert not mismatches,'Installed LazyVim plugin commits differ: '+', '.join(mismatches)
    print('PASS actual LazyVim plugin commits')
    env=dict(os.environ,HOME=temporary,PATH=str(H/'.local/bin')+':'+os.environ['PATH'])
    script='eval "$(atuin init bash)"; [[ ${__atuin_initialized-} == true ]]'
    subprocess.run(['bash','--noprofile','--norc','-ic',script],env=env,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30)
    print('PASS Atuin Bash integration in an isolated home')
    if shutil.which('zsh'):
        subprocess.run(['zsh','-dfi','-c','eval "$(atuin init zsh)"; (( $+functions[_atuin_preexec] ))'],env=env,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30)
        print('PASS Atuin Zsh integration in an isolated home')
profile=(H/'.config/fcitx5/profile').read_text();config=(H/'.config/fcitx5/config').read_text()
assert 'mozc' in profile and 'Control+space' in config
assert pathlib.Path('/usr/share/fcitx5/inputmethod/mozc.conf').exists()
print('PASS Mozc package and Ctrl+Space configuration')
import tomllib
spf=tomllib.loads((H/'.config/superfile/config.toml').read_text())
assert spf['cd_on_quit'] is True and spf['editor']=='nvim' and spf['dir_editor']=='nvim'
for shell in ['bash','zsh']:
    if not shutil.which(shell):continue
    out=call(shell,'-c','. "$HOME/.config/shell/hyprnerd-tools.sh"; test "$EDITOR:$VISUAL" = nvim:nvim; type spf')
    assert 'function' in out
print('PASS superfile cd-on-quit and Neovim defaults in Bash/Zsh')
subprocess.run([sys.executable,str(pathlib.Path(__file__).with_name('check-spf.py'))],check=True,timeout=45)

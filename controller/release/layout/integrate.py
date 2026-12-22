from pathlib import Path
import shutil
import sys

src = Path(__file__).resolve().parent
out = Path(sys.argv[1]).resolve()
assert out.parent == src.parents[2] / '.work' and out.name.startswith('stage61.')
main = out / 'main'

def before(name, anchor, addition):
    path = main / name
    text = path.read_text()
    assert text.count(anchor) == 1 and addition not in text
    path.write_text(text.replace(anchor, addition + anchor))

for name in ['layout.h', 'inspect.inc']:
    shutil.copyfile(src / name, main / name)
before('web.c', 'static esp_err_t h_guarded(', '#include "inspect.inc"\n\n')
before('web.c', '        {.uri="/linux-check",.method=HTTP_GET,',
       '        {.uri="/api/linux-layout",.method=HTTP_GET,.handler=h_linux_layout},\n')
before('web/index.html', '    <h3>Network name</h3>', (src / 'panel.html').read_text())

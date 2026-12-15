"""Сборка автономного HTML из файлов сайта. Используется только стандартная библиотека."""
import argparse
import base64
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def encode(path):
    return base64.b64encode((ROOT / path).read_bytes()).decode('ascii')


def build():
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    # Встроенные WebP открываются и в браузерах без WebCodecs.
    html = re.sub(r'<link rel="preload"[^>]+>\n', '', html)
    html = re.sub(r'assets/images/[\w-]+\.webp',
                  lambda match: 'data:image/webp;base64,' + encode(match.group()), html)
    # Передаём воркеру объекты Blob напрямую, без запросов из file://.
    loader = """function mediaBlob(base64, type){
 const buffers=[];
 for(let i=0;i<base64.length;i+=524288){
  const chunk=atob(base64.slice(i,i+524288)), bytes=new Uint8Array(chunk.length);
  for(let n=0;n<chunk.length;n++)bytes[n]=chunk.charCodeAt(n);
  buffers.push(bytes);
 }
 return new Blob(buffers,{type});
}"""
    html = re.sub(r'const assetURL=path=>[^;]+;', lambda _: loader, html)
    def replace_asset(match):
        path = match.group(1)
        mime = 'video/mp4' if path.endswith('.mp4') else 'text/javascript'
        return "mediaBlob('" + encode(path) + "','" + mime + "')"
    html = re.sub(r"assetURL\('(assets/[^']+)'\)", replace_asset, html)
    html = html.replace("const res=await fetch(url,{mode:'cors'});\n   if(!res.ok)throw Error();\n   const bytes=await res.arrayBuffer();",
                        "const bytes=await url.arrayBuffer();")
    html = html.replace('importScripts(data.parserURL);', '')
    html = html.replace('urls,ports,parserURL', 'urls,ports')
    html = html.replace("new Blob(['('+fn.toString()", "new Blob([fn===demux?parserURL:'', '\\n', '('+fn.toString()")
    if 'fetch(url' in html or 'importScripts(' in html:
        raise ValueError('Остались сетевые запросы воркера')
    if 'assetURL(' in html or 'assets/' in html:
        raise ValueError('Остались ссылки на файлы сайта')
    notices = sorted((ROOT / 'licenses').glob('*.txt')) + [ROOT / 'assets/vendor/mp4box/LICENSE']
    text = '\n\n'.join(p.read_text(encoding='utf-8') for p in notices)
    return html.replace('</body>', '<!--\n' + text.replace('--', '- -') + '\n-->\n</body>')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, nargs='?', default=ROOT / 'Halden-Peaks-offline.html')
    dest = parser.parse_args().output.resolve()
    if dest == ROOT / 'index.html':
        parser.error('Выберите другое имя, чтобы сохранить исходный index.html')
    dest.write_text(build(), encoding='utf-8')
    print(dest)

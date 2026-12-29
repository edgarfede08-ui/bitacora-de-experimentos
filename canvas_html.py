"""Visor autónomo del SVG calculado por Archify: cámara, selección y observaciones."""
import json
from html.parser import HTMLParser
from pathlib import Path


class DiagramSVG(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.in_diagram = False
        self.depth = 0
        self.parts = []
        self.complete = False

    def handle_starttag(self, tag, attrs):
        if tag == 'div' and 'diagram-container' in dict(attrs).get('class', '').split():
            self.in_diagram = True
        if tag == 'svg' and self.in_diagram and not self.complete:
            self.depth += 1
        if self.depth and not self.complete:
            self.parts.append(self.get_starttag_text())

    def handle_startendtag(self, tag, attrs):
        if self.depth and not self.complete:
            self.parts.append(self.get_starttag_text())

    def handle_endtag(self, tag):
        if self.depth and not self.complete:
            self.parts.append('</'+tag+'>')
            if tag == 'svg':
                self.depth -= 1
                if self.depth == 0:
                    self.complete = True

    def handle_data(self, data):
        if self.depth and not self.complete:
            self.parts.append(data)

    def handle_entityref(self, name):
        self.handle_data('&'+name+';')

    def handle_charref(self, name):
        self.handle_data('&#'+name+';')


def wrap(html, model):
    parser = DiagramSVG()
    parser.feed(html)
    if not parser.complete:
        raise ValueError('Archify no devolvió un diagrama SVG válido.')
    svg = ''.join(parser.parts)
    metadata = json.dumps(model, ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    root = Path(__file__).resolve().parent/'web'
    css = (root/'canvas_frame.css').read_text()
    script = (root/'map_bridge.js').read_text()
    return ('<!doctype html><html lang="es"><head><meta charset="utf-8">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; img-src data: blob:; font-src data:; connect-src \'none\';">'
        '<title>Mapa de síntesis · Archify</title><style>'+css+'</style></head><body>'
        '<!-- Diagrama generado por Archify 3.2.0; licencias conservadas en Organizador/vendor/archify. -->'
        '<div id="canvasViewport" aria-label="Lienzo de síntesis" tabindex="0"><div id="canvasWorld">'+svg+'</div></div>'
        '<script type="application/json" id="mapData">'+metadata+'</script><script>'+script+'</script></body></html>')

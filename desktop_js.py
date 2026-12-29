"""Evita el truncado de UTF-8 en evaluate_javascript de GTK/pywebview 6.2.1.

El adaptador instalado pasa len(str) donde WebKit espera una longitud en bytes.
Se entrega una envoltura ASCII; eval recibe el código Unicode original completo.
"""
import json

def evaluate_js(window,script):
    return window.evaluate_js('eval('+json.dumps(script,ensure_ascii=True)+')')

"""Puts data_versions.txt inside its header, as configure_file does in CMakeLists.txt: configure.py <template> <text> <output>"""
import sys

template, text, output = sys.argv[1:]
with open(template, encoding='utf-8') as f:
    body = f.read()
with open(text, encoding='utf-8') as f:
    body = body.replace('@DATA_VERSIONS@', f.read())
with open(output, 'w', encoding='utf-8') as f:
    f.write(body)

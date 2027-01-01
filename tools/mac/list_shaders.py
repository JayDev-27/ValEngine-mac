"""Takes the HLSL out of the sources, for tests/mac/shader_chain_tests.mm: list_shaders.py <folder of the sources> <output folder>"""
import pathlib
import re
import sys

sources, out = map(pathlib.Path, sys.argv[1:])
out.mkdir(parents=True, exist_ok=True)
lines = []
for path in sorted([*sources.rglob('*.h'), *sources.rglob('*.cpp')]):
    for k, text in enumerate(re.findall(r'R"\((.*?)\)"', path.read_text(encoding='utf-8'), re.S)):
        if 'SV_' not in text:
            continue
        name = f'{path.stem}{k}.hlsl'
        (out / name).write_text(text, encoding='utf-8')
        # a function at the start of a line, with what comes before its body
        for m in re.finditer(r'^(\[numthreads[^\n]*\]\s*)?(\w+)\s+(\w+)\(([^{;]*?)\)\s*(:\s*\w+\s*)?\{', text, re.M):
            groups, _, entry, _, _ = m.groups()
            if groups:
                profile = 'cs_5_0'
            elif entry.startswith('vs'):
                profile = 'vs_5_0'
            elif entry.startswith('ps') or entry in ('main', 'sight'):
                profile = 'ps_5_0'
            else:
                continue
            lines.append(f'{name} {entry} {profile}')
(out / 'list.txt').write_text('\n'.join(lines) + '\n')
print(len(lines), 'programs')

"""The .cpp files of a library or program of CMakeLists.txt, so that both builds share one list: sources.py <name>"""
import re
import sys

with open('CMakeLists.txt', encoding='utf-8') as f:
    found = re.search(r'add_(?:library|executable)\(' + re.escape(sys.argv[1]) + r'\s([^)]*)\)', f.read())
if not found:
    sys.exit('not in CMakeLists.txt: ' + sys.argv[1])
print(' '.join(w for w in found[1].split() if w.endswith('.cpp')))

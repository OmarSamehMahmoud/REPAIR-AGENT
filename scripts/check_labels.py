import glob
import re

text = open("paper/main.tex", encoding="utf-8").read()
tables = "".join(open(p, encoding="utf-8").read() for p in glob.glob("results/tables/*.tex"))
labels = set(re.findall(r"\\label\{([^}]+)\}", text + tables))
refs = set(re.findall(r"\\ref\{([^}]+)\}", text))
print("missing labels:", sorted(refs - labels))
print("unused labels:", sorted(labels - refs))

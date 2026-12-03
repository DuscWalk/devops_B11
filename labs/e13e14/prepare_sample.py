"""Use the existing pinned, mirrored DRAFT dependency layer for E14's fixture."""
from pathlib import Path
import argparse
p=argparse.ArgumentParser();p.add_argument("--official-mirror",action="store_true");args=p.parse_args()
ROOT=Path(__file__).resolve().parents[2]
source=ROOT/'data/integration-sample'
# Preserve the course-generated source commits; only candidate input changes.
lines=(ROOT/'e11e12/projects/fzy/candidate.Dockerfile').read_text().splitlines()
if args.official_mirror:
    lines=[line.replace('https://mirrors.tuna.tsinghua.edu.cn','https://deb.debian.org') for line in lines]
broken=(source/'repo/Dockerfile.broken').read_text().splitlines()
(source/'candidate.Dockerfile').write_text('\n'.join(lines[:2]+broken[1:])+'\n')
print('E14 sample candidate uses the reviewed fzy pinned dependency layer')

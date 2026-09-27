"""Stage the requested research delivery without new oversized payloads."""
import hashlib
import json
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[3]
dest = Path(__file__).parent
cutoff = 50 * 1024 * 1024

def git(*args):
    return subprocess.check_output(['git', *args], cwd=root).decode().strip()

def sha(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()

assert git('branch', '--show-current') == 's2-research-final'
staged = git('diff', '--cached', '--name-only').splitlines()
assert all(p.startswith(('results/candidate_density', 'scripts/representation_study/candidate_density/'))
           or p in {'.gitattributes', '.gitignore', 'docs/RESEARCH_LOG.md', 'results/README.md'} for p in staged)
paths = []
for directory in ['results/candidate_density', 'results/candidate_density_review_20260926']:
    paths.extend(p for p in (root / directory).rglob('*') if p.is_file() and p.name != 'prepare_commit.py')
excluded, pointers = [], []
large_paths = set()
for path in paths:
    if path.stat().st_size < cutoff:
        continue
    relative = path.relative_to(root).as_posix()
    historical = relative.replace('results/candidate_density/', 'results/', 1)
    try:
        previous = git('show', 'HEAD:' + historical)
    except subprocess.CalledProcessError:
        previous = ''
    if previous.startswith('version https://git-lfs.github.com/spec/v1\n'):
        fields = dict(line.split(' ', 1) for line in previous.splitlines())
        actual = sha(path)
        assert fields['oid'] == 'sha256:' + actual and int(fields['size']) == path.stat().st_size
        pointers.append({'old_path': historical, 'new_path': relative, 'payload_sha256': actual,
                         'bytes': path.stat().st_size, 'existing_pointer_blob': git('rev-parse', 'HEAD:' + historical)})
    else:
        excluded.append({'path': relative, 'bytes': path.stat().st_size, 'sha256': sha(path),
                         'reason': 'User requested exclusion of large files; new payload at least 50 MiB remains local.'})
    large_paths.add(relative)
inventory = dest / 'excluded_large_files.json'
inventory.write_text(json.dumps({'ordinary_git_max_bytes': cutoff, 'excluded_new_payloads': excluded,
                                'relocated_existing_LFS_pointers': pointers,
                                'restore_note': 'Excluded payloads remain at their recorded local paths. Fetch/archive separately to reproduce raw-record audits.'}, indent=2) + '\n', encoding='utf-8')
selected = ['.gitattributes', '.gitignore', 'docs/RESEARCH_LOG.md', 'results/README.md']
selected += [p.relative_to(root).as_posix() for p in paths if p.relative_to(root).as_posix() not in large_paths]
selected.append(inventory.relative_to(root).as_posix())
selected += [p.relative_to(root).as_posix() for p in (root / 'scripts/representation_study/candidate_density').iterdir()
             if p.is_file() and p.suffix in {'.py', '.ps1'}]
for start in range(0, len(selected), 50):
    subprocess.run(['git', 'add', '--', *selected[start:start + 50]], cwd=root, check=True)
deleted = git('diff', '--name-only', '--diff-filter=D').splitlines()
deleted = [p for p in deleted if p.startswith(('results/candidate_density_20260921/', 'results/candidate_density_followup_20260923/'))]
subprocess.run(['git', 'add', '-u', '--', *deleted], cwd=root, check=True)
for item in pointers:
    subprocess.run(['git', 'update-index', '--add', '--cacheinfo', '100644,' + item['existing_pointer_blob'] + ',' + item['new_path']], cwd=root, check=True)
print(json.dumps({'staged_candidates': len(set(selected)), 'excluded_new_payloads': len(excluded), 'existing_LFS_pointers': len(pointers)}))

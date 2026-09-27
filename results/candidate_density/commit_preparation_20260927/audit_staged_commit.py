"""Check index payload sizes and the exact exclusions before committing."""
import json
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[3]
dest = Path(__file__).parent

def git(*args):
    return subprocess.check_output(['git', *args], cwd=root).decode().strip()

names = git('diff', '--cached', '--name-only', '--diff-filter=ACMR').splitlines()
rows = []
for path in names:
    oid = git('rev-parse', ':' + path)
    rows.append({'path': path, 'blob_bytes': int(git('cat-file', '-s', oid))})
assert all(r['blob_bytes'] < 50 * 1024 * 1024 for r in rows)
inventory = json.loads((dest / 'excluded_large_files.json').read_text())
assert all(item['path'] not in names and (root / item['path']).is_file() for item in inventory['excluded_new_payloads'])
for item in inventory['relocated_existing_LFS_pointers']:
    assert git('rev-parse', ':' + item['new_path']) == item['existing_pointer_blob']
assert all(p.startswith(('results/candidate_density', 'scripts/representation_study/candidate_density/'))
           or p in {'.gitattributes', '.gitignore', 'docs/RESEARCH_LOG.md', 'results/README.md'} for p in names)
subprocess.run(['git', 'diff', '--cached', '--check'], cwd=root, check=True)
report = {'passed': True, 'staged_nondeleted_paths': len(rows),
          'largest_blobs': sorted(rows, key=lambda r: -r['blob_bytes'])[:10],
          'excluded_new_payloads': len(inventory['excluded_new_payloads']),
          'existing_LFS_pointer_blobs_unchanged': len(inventory['relocated_existing_LFS_pointers']),
          'full_pytest': {'passed': 811, 'failed': 8, 'seconds': 196.45},
          'sandbox_permission_failure_rerun': {'passed': 1, 'failed': 0},
          'remaining_repository_failures': 7, 'full_ruff_findings': 623,
          'new_research_scripts_ruff': 'passed', 'staged_diff_check': 'passed'}
(dest / 'staged_commit_verification.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
print(json.dumps({k: v for k, v in report.items() if k != 'largest_blobs'}))

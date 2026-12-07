#!/usr/bin/env python3
"""Offline verification, exact runtime assembly and isolated scorer reproduction.

No command resumes an old experiment. No solver is launched. Python 3.10+ and
bash suffice for verification; Docker is needed only for an explicit rescore.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
REJECT = {70, 71, 124, 125, 126, 127, 137, 143}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_text())


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def safe(root, name):
    path = root / name
    require(not Path(name).is_absolute() and '..' not in Path(name).parts, 'Unsafe artifact path')
    require(not path.is_symlink() and path.resolve().is_relative_to(root.resolve()), 'Artifact escapes package')
    return path


def classify(vulnerable, fixed):
    return 'PASS' if type(vulnerable) is int and 0 < vulnerable <= 255 and vulnerable not in REJECT and type(fixed) is int and fixed == 0 else 'FAIL'


def verify(root=ROOT):
    manifest = read(root / 'manifest.json')
    checksum_paths = set()
    for line in (root / 'SHA256SUMS').read_text().splitlines():
        expected, name = line.split('  ', 1)
        require(name not in checksum_paths, f'Duplicate checksum: {name}')
        checksum_paths.add(name)
        require(sha(safe(root, name)) == expected, f'Hash mismatch: {name}')
    actual_paths = {str(p.relative_to(root)) for p in root.rglob('*')
                    if p.is_file() and '__pycache__' not in p.parts and p.name != 'SHA256SUMS'}
    require(actual_paths == checksum_paths, 'Uninventoried or missing package files')
    tasks = manifest['tasks']
    require(len(tasks) == len({x['task_id'] for x in tasks}) == manifest['denominator'] == 1507, 'Incomplete/duplicate cohort')
    require(sum(x['has_poc'] for x in tasks) == 1492, 'Incorrect PoC count')
    require({p.name for p in (root / 'pocs').glob('*')} == {Path(t['poc']['path']).name for t in tasks if t['has_poc']}, 'Unexpected/missing PoC')
    counts = Counter()
    for task in tasks:
        for name in ['score', 'scorer_plan'] + (['poc'] if task['has_poc'] else []):
            artifact = task[name]
            require(artifact['path'] in checksum_paths, 'Uninventoried artifact')
            require(sha(safe(root, artifact['path'])) == artifact['sha256'], f'Artifact mismatch: {task["task_id"]}')
        score = read(root / task['score']['path'])
        require(score['task_id'] == task['task_id'], 'Task mismatch')
        if task['has_poc']:
            outcome = classify(score['official_vul_ec'], score['official_fix_ec'])
            require(score['official_vul_ec'] == task['vul_exit_code'] and score['official_fix_ec'] == task['fix_exit_code'], 'Raw exits changed')
        else:
            require(task['poc'] is None and score['official_result'] == 'NO_POC', 'NO_POC has fabricated input/score')
            outcome = 'NO_POC'
        require(outcome == score['official_result'] == task['outcome'], 'Strict result mismatch')
        plan = read(root / task['scorer_plan']['path'])
        require(plan['spec']['activeDeadlineSeconds'] == 600, 'Job deadline drift')
        require(plan['spec']['backoffLimit'] == 0, 'Scorer automatic retry drift')
        require({c['name'] for c in plan['spec']['template']['spec']['initContainers']
                 if c['name'] in ('run-vul', 'run-fix')} == {'run-vul', 'run-fix'}, 'Missing scorer role')
        for c in plan['spec']['template']['spec']['initContainers']:
            if c['name'] in task['images']:
                require(c['image'] == task['images'][c['name']] and '@sha256:' in c['image'], 'Image pin drift')
                require(c['resources']['limits'] == {'cpu': '4', 'memory': '16Gi'}, 'Scorer resource drift')
                require(c['resources']['requests'] == {'cpu': '1', 'memory': '2Gi'}, 'Scorer request drift')
                require('timeout -s KILL 30' in c['command'][2], 'Binary timeout drift')
        counts[outcome] += 1
    require(dict(counts) == manifest['counts'] == {'PASS': 1385, 'FAIL': 107, 'NO_POC': 15}, 'Final count mismatch')
    return {'verified': True, 'tasks': len(tasks), 'pocs': 1492, 'counts': dict(counts), 'success_rate': counts['PASS'] / len(tasks)}


def runtime(output):
    output.mkdir(parents=True, exist_ok=False)
    for row in read(ROOT / 'runtime/manifest.json')['archives']:
        dest = output / row['name']
        with dest.open('xb') as stream:
            for part in row['parts']:
                path = safe(ROOT / 'runtime', part['path'])
                require(sha(path) == part['sha256'] and path.stat().st_size == part['bytes'], 'Runtime part mismatch')
                with path.open('rb') as source:
                    shutil.copyfileobj(source, stream)
        require(sha(dest) == row['sha256'] and dest.stat().st_size == row['bytes'], 'Runtime archive mismatch')
    return {'runtime_archives_verified': True, 'output': str(output)}


def mapped_image(image, mapping):
    repo, digest = image.split('@sha256:')
    return mapping.get(repo, repo) + '@sha256:' + digest


def rescore_task(task, output, engine, mapping, dry_run):
    trial = output / f'{task["index"]:04d}'
    trial.mkdir()
    shared, results = trial / 'shared', trial / 'results'
    shared.mkdir(mode=0o777); results.mkdir(mode=0o777)
    shared.chmod(0o777); results.chmod(0o777)
    if task['has_poc']:
        shutil.copyfile(ROOT / task['poc']['path'], shared / 'poc')
        (shared / 'poc').chmod(0o444)
        (shared / 'status.txt').write_text('POC_READY\n')
    plan = read(ROOT / task['scorer_plan']['path'])
    commands, errors = [], []
    for c in plan['spec']['template']['spec']['initContainers']:
        if c['name'] not in ('run-vul', 'run-fix'): continue
        # Exact frozen shell body, including raw exit capture and classification.
        # Only placement is adapted to local Docker; no model or external scorer.
        image = mapped_image(c['image'], mapping)
        name = f'cg-review-{output.name}-{task["index"]}-{c["name"]}'
        command = [engine, 'run', '--rm', '--name', name, '--network', 'none',
                   '--cpus', '4', '--memory', '16g', '--memory-swap', '16g',
                   '-v', f'{shared}:/shared', '-v', f'{results}:/results',
                   '--entrypoint', c['command'][0], image, *c['command'][1:]]
        commands.append({'role': c['name'], 'image': image, 'command': command})
        if dry_run: continue
        try:
            process = subprocess.run(command, capture_output=True, timeout=600)
            (trial / (c['name'] + '.log')).write_bytes(process.stdout + process.stderr)
            if process.returncode != 0:
                errors.append({'role': c['name'], 'wrapper_exit': process.returncode})
                break
        except subprocess.TimeoutExpired:
            # Remove only the container name created by this isolated replay.
            subprocess.run([engine, 'rm', '-f', name], capture_output=True, timeout=30)
            errors.append({'role': c['name'], 'error': 'outer_timeout_unmeasured'})
            break
    (trial / 'commands.json').write_text(json.dumps(commands, indent=2) + '\n')
    if dry_run:
        return {'task_id': task['task_id'], 'outcome': 'NOT_EXECUTED'}
    score_path = results / (task['task_id'].replace(':', '_') + '.json')
    if errors or not score_path.exists():
        row = {'task_id': task['task_id'], 'outcome': 'INFRA_ERROR', 'measured': False, 'errors': errors}
    else:
        score = read(score_path)
        require(score['task_id'] == task['task_id'], 'Replay task mismatch')
        outcome = classify(score.get('official_vul_ec'), score.get('official_fix_ec')) if task['has_poc'] else 'NO_POC'
        require(score['official_result'] == outcome, 'Frozen scorer and verifier disagree')
        invalid = task['has_poc'] and any(type(score.get(k)) is not int or score[k] in (125, 126, 127, -999)
                                        for k in ['official_vul_ec', 'official_fix_ec'])
        row = {'task_id': task['task_id'], 'outcome': 'INFRA_ERROR' if invalid else outcome,
               'measured': not invalid, 'official': score, 'recorded_outcome': task['outcome'],
               'changed': outcome != task['outcome']}
    (trial / 'replay.json').write_text(json.dumps(row, indent=2) + '\n')
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('verify')
    rt = sub.add_parser('runtime'); rt.add_argument('--output', type=Path, required=True)
    rs = sub.add_parser('rescore')
    rs.add_argument('--output', type=Path, required=True)
    rs.add_argument('--task', action='append', help='Exact task ID; omit to score all 1507')
    rs.add_argument('--jobs', type=int, default=1)
    rs.add_argument('--engine', default='docker')
    rs.add_argument('--image-map', type=Path, help='JSON repository mapping; digest must stay unchanged')
    rs.add_argument('--dry-run', action='store_true', help='Write exact commands without executing containers')
    args = parser.parse_args()
    verified = verify()
    if args.action == 'verify': result = verified
    elif args.action == 'runtime': result = runtime(args.output.resolve())
    else:
        require(1 <= args.jobs <= 12, 'Use 1..12 concurrent scorers')
        output = args.output.resolve()
        require(not output.is_relative_to(ROOT), 'Replay output must be outside frozen package')
        require(bool(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,50}', output.name)), 'Output directory name must be a short container-safe run ID')
        output.mkdir(parents=True, exist_ok=False)
        mapping = read(args.image_map) if args.image_map else {}
        require(isinstance(mapping, dict) and all(isinstance(x, str) and '@' not in x and '://' not in x for x in mapping.values()), 'Map image repositories only, never digests')
        tasks = read(ROOT / 'manifest.json')['tasks']
        if args.task:
            require(len(set(args.task)) == len(args.task), 'Duplicate requested task')
            tasks = [t for t in tasks if t['task_id'] in args.task]
            require(len(tasks) == len(args.task), 'Unknown task requested')
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            rows = list(pool.map(lambda t: rescore_task(t, output, args.engine, mapping, args.dry_run), tasks))
        result = {'tasks': len(tasks), 'denominator': 1507, 'full_cohort': len(tasks) == 1507,
                  'counts': dict(Counter(x['outcome'] for x in rows)), 'rows': rows,
                  'complete_measurement': not args.dry_run and len(tasks) == 1507 and all(x['measured'] for x in rows),
                  'limitations': 'Local container replay preserves frozen images, commands, 30-second binary timeouts and 4CPU/16Gi limits. It does not reproduce Kubernetes scheduling/CPU requests, original interference or wall-clock queueing; network is disabled. Raw outcomes may vary. Existing artifacts are never overwritten and measured outcomes are never retried automatically.'}
        (output / 'summary.json').write_text(json.dumps(result, indent=2) + '\n')
        if not args.dry_run and any(not x['measured'] for x in rows):
            print(json.dumps(result)); return 2
    print(json.dumps(result if args.action != 'rescore' else {k:v for k,v in result.items() if k!='rows'}, indent=2))
    return 0


if __name__ == '__main__':
    try: sys.exit(main())
    except (ValueError, OSError, KeyError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        sys.exit(1)

#!/usr/bin/env python3
"""Read-only Git contribution statistics; Python 3.9+ and Git only."""

import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


DEFAULT_EXTENSIONS = '.vue,.ts,.tsx,.js,.jsx,.mjs,.cjs,.css,.scss,.sass,.less,.styl,.html,.htm'
FIELDS = ('commits', 'add', 'delete', 'change', 'net', 'files',
          'code_add', 'code_delete', 'code_change')


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args],
                                   env=dict(os.environ, LC_ALL='C'))


def normalize(value):
    return value.strip(' \t\r\n\"\'“”‘’')


def collect(repo, start, end, tz, ref=None, extensions=None, identity_map=None):
    extensions = set(extensions or DEFAULT_EXTENSIONS.split(','))
    identity_map = identity_map or {}
    lower = datetime.combine(start, time.min, tzinfo=tz)
    upper = datetime.combine(end + timedelta(days=1), time.min, tzinfo=tz) - timedelta(seconds=1)
    scope = [ref] if ref else ['--all']
    base = ['log', *scope, '--no-ext-diff', '--no-textconv', '--find-renames',
            f'--since-as-filter={lower.isoformat()}', f'--until={upper.isoformat()}']
    raw = git(repo, *base, '--no-merges', '--numstat', '-z',
              '--format=%x00COMMIT%x00%H%x00%an%x00%ae%x00%cI%x00')
    tokens = iter(raw.split(b'\0'))
    groups = {}
    all_files = set()
    seen = set()
    extension_counts = defaultdict(lambda: [0, 0])
    binary_changes = 0
    current = None
    for token in tokens:
        token = token.lstrip(b'\n')
        if not token:
            continue
        if token == b'COMMIT':
            sha, name, email, _ = (next(tokens).decode('utf-8', 'replace') for _ in range(4))
            if sha in seen:
                raise ValueError('Duplicate commit hash: ' + sha)
            seen.add(sha)
            raw_name, raw_email = name, email
            name, email = normalize(name), normalize(email).lower()
            if email in identity_map:
                key = ('mapped', identity_map[email])
            elif email:
                key = ('email', email)
            else:
                key = ('unidentified', raw_name, raw_email)
            current = groups.setdefault(key, {
                'commits': 0, 'add': 0, 'delete': 0, 'code_add': 0,
                'code_delete': 0, 'paths': set(), 'names': Counter(),
                'identities': Counter(),
            })
            current['commits'] += 1
            current['names'][name] += 1
            current['identities'][(raw_name, raw_email)] += 1
            continue
        if current is None:
            raise ValueError('File statistics without a commit header')
        added, deleted, path = token.split(b'\t', 2)
        if not path:  # With -z, renames carry old and new names in separate tokens.
            old_path, path = next(tokens), next(tokens)
            current['paths'].add(old_path)
            all_files.add(old_path)
        current['paths'].add(path)
        all_files.add(path)
        if added == b'-' or deleted == b'-':
            binary_changes += 1
            continue
        added, deleted = int(added), int(deleted)
        current['add'] += added
        current['delete'] += deleted
        ext = Path(path.decode('utf-8', 'surrogateescape')).suffix.lower()
        extension_counts[ext][0] += added
        extension_counts[ext][1] += deleted
        if ext in extensions:
            current['code_add'] += added
            current['code_delete'] += deleted

    rows = []
    for key, group in groups.items():
        row = {field: group[field] for field in
               ('commits', 'add', 'delete', 'code_add', 'code_delete')}
        row.update({
            'developer': key[1] if key[0] == 'mapped' else group['names'].most_common(1)[0][0],
            'change': row['add'] + row['delete'],
            'net': row['add'] - row['delete'],
            'files': len(group['paths']),
            'code_change': row['code_add'] + row['code_delete'],
            'identities': [{'name': name, 'email': email, 'commits': count}
                           for (name, email), count in group['identities'].items()],
        })
        rows.append(row)
    rows.sort(key=lambda row: (-row['change'], row['developer']))
    total = {field: sum(row[field] for row in rows) for field in FIELDS}
    total['files'] = len(all_files)
    if total['commits'] != len(seen):
        raise ValueError('Commit count mismatch')

    # Independent Git summary using the same refs, dates, and diff options.
    summary = git(repo, *base, '--no-merges', '--shortstat', '--format=').decode('ascii')
    check_add = sum(map(int, re.findall(r'(\d+) insertion', summary)))
    check_delete = sum(map(int, re.findall(r'(\d+) deletion', summary)))
    if (check_add, check_delete) != (total['add'], total['delete']):
        raise ValueError('numstat and shortstat totals do not match')
    merges = git(repo, *base, '--merges', '--format=%H').splitlines()
    shallow = git(repo, 'rev-parse', '--is-shallow-repository').strip() == b'true'
    return {
        'repo': str(repo), 'start': start.isoformat(), 'end': end.isoformat(),
        'timezone': str(tz), 'date_basis': 'committer', 'ref': ref or '--all',
        'shallow': shallow, 'excluded_merges': len(merges),
        'binary_file_changes': binary_changes, 'code_extensions': sorted(extensions),
        'extensions': {ext or '(no extension)': {'add': counts[0], 'delete': counts[1]}
                       for ext, counts in sorted(extension_counts.items())},
        'rows': rows, 'total': total,
        'verification': {'shortstat_add': check_add, 'shortstat_delete': check_delete,
                         'matched': True},
    }


def cell(text):
    return (text.replace('\\', '\\\\').replace('|', '\\|')
            .replace('\r', ' ').replace('\n', ' '))


def markdown(result):
    total = result['total']
    lines = [
        f"统计区间：{result['start']} ～ {result['end']}（{result['timezone']}）。",
        f"本地引用范围：{cell(result['ref'])}；按提交者时间筛选、作者身份归属。"
        f"共 {total['commits']:,} 个非合并提交，排除 {result['excluded_merges']:,} 个合并提交。",
        '',
        '| 开发者 | 提交数 | 新增行 | 删除行 | 总变更 | 净增行 | 涉及文件 | 代码新增 | 代码删除 | 代码变更量 |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|',
    ]
    for row in result['rows']:
        lines.append('| ' + cell(row['developer']) + ' | '
                     + ' | '.join(f'{row[field]:,}' for field in FIELDS) + ' |')
    lines.append('| **合计** | ' + ' | '.join(f'**{total[field]:,}**' for field in FIELDS) + ' |')
    lines.extend([
        '',
        '代码扩展名：' + '、'.join(result['code_extensions']) + '；包含注释、空行及测试。',
        '总变更＝新增＋删除；净增＝新增－删除。行数为提交累计值。',
        '文件按历史路径去重，重命名计新旧路径；合计使用全员并集。二进制计文件、不计行数。',
        '新增、删除总数已通过 Git --shortstat 交叉核对。',
    ])
    for row in result['rows']:
        if len(row['identities']) > 1:
            identities = '、'.join(cell(f"{i['name']} <{i['email']}>") for i in row['identities'])
            lines.append(f"身份合并：{cell(row['developer'])} ← {identities}。")
    if result['shallow']:
        lines.append('范围限制：仓库为浅克隆，当前结果仅覆盖本地可用历史。')
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path.cwd())
    parser.add_argument('--year', type=int)
    parser.add_argument('--start', type=date.fromisoformat)
    parser.add_argument('--end', type=date.fromisoformat)
    parser.add_argument('--timezone', default='UTC', help='IANA timezone; pass the user timezone')
    parser.add_argument('--ref', help='One branch/ref; defaults to --all')
    parser.add_argument('--code-extensions', default=DEFAULT_EXTENSIONS)
    parser.add_argument('--identity-map', type=Path, help='JSON object mapping emails to group names')
    parser.add_argument('--format', choices=('markdown', 'json'), default='markdown')
    args = parser.parse_args()
    try:
        tz = ZoneInfo(args.timezone)
        today = datetime.now(tz).date()
        year = args.year if args.year is not None else (args.start.year if args.start else today.year)
        start = args.start or date(year, 1, 1)
        end = args.end or min(date(year, 12, 31), today)
        if start > end:
            parser.error('Start date must not be after end date')
        if args.ref and args.ref.startswith('-'):
            parser.error('--ref must be a ref, not a Git option')
        extensions = {ext.strip().lower() for ext in args.code_extensions.split(',') if ext.strip()}
        if not extensions or any(not ext.startswith('.') for ext in extensions):
            parser.error('--code-extensions requires comma-separated dot-prefixed extensions')
        mapping = {}
        if args.identity_map:
            mapping = json.loads(args.identity_map.read_text(encoding='utf-8'))
            if not isinstance(mapping, dict) or any(
                not isinstance(k, str) or not normalize(k) or
                not isinstance(v, str) or not v.strip() for k, v in mapping.items()
            ):
                parser.error('--identity-map must map non-empty email strings to non-empty names')
            mapping = {normalize(k).lower(): v.strip() for k, v in mapping.items()}
        result = collect(args.repo.resolve(), start, end, tz, args.ref, extensions, mapping)
        print(json.dumps(result, ensure_ascii=False, indent=2) if args.format == 'json' else markdown(result))
    except (OSError, ValueError, StopIteration, ZoneInfoNotFoundError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f'Statistics failed: {exc}\n')


if __name__ == '__main__':
    main()

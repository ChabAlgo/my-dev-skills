"""User-owned preferences. Catalog refresh never changes model selections."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

PROVIDERS = ('codex', 'claude', 'antigravity')
LEVELS = ('auto', 'light', 'standard', 'strict')


def home():
    override = os.environ.get('MY_DEV_SKILLS_HOME')
    path = Path(override).expanduser() if override else Path.home() / '.my-dev-skills'
    if not path.is_absolute():
        raise ValueError('MY_DEV_SKILLS_HOME requires an absolute path')
    return path


def write_json(path, data, replace):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                     delete=False) as stream:
        temp = Path(stream.name)
        try:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        if replace:
            os.replace(temp, path)
        else:
            # Atomic create-only publication, including concurrent first runs.
            os.link(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def validate(config):
    if not isinstance(config, dict) or set(config) != {'mode', 'members', 'level', 'parallel'}:
        raise ValueError('Expected mode, members, level, parallel')
    if config['mode'] not in ('single', 'multi') or config['level'] not in LEVELS:
        raise ValueError('Invalid mode or review level')
    if not isinstance(config['parallel'], bool):
        raise ValueError('parallel must be a boolean')
    count = 1 if config['mode'] == 'single' else 3
    members = config['members']
    if not isinstance(members, list) or len(members) != count:
        raise ValueError(f'Expected {count} member(s)')
    seen = set()
    for member in members:
        if not isinstance(member, dict) or set(member) != {'provider', 'model', 'effort'}:
            raise ValueError('Expected provider, model, effort')
        if member['provider'] not in PROVIDERS:
            raise ValueError('Unknown provider')
        for field in ('model', 'effort'):
            value = member[field]
            pattern = r'[a-z0-9]+' if field == 'effort' else r'[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}'
            if not isinstance(value, str) or not re.fullmatch(pattern, value):
                raise ValueError(f'Invalid {field}')
        key = (member['provider'], member['model'])
        if key in seen:
            raise ValueError('Duplicate provider/model')
        seen.add(key)


def load():
    try:
        raw = (home() / 'preferences.json').read_text(encoding='utf-8-sig')
    except FileNotFoundError:
        return None
    config = json.loads(raw)
    validate(config)
    return config


def lookup(provider):
    import providers

    path = home() / f'catalog-{provider}.json'
    try:
        models = providers.catalog(provider)
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        models = {}
    if models:
        record = {'observed_at': datetime.now(timezone.utc).isoformat(), 'models': models}
        write_json(path, record, True)
        return dict(record, source='adapter')
    try:
        record = json.loads(path.read_text(encoding='utf-8'))
        if isinstance(record['models'], dict) and record['models']:
            return dict(record, source='cached')
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return {'source': 'unknown', 'models': {}, 'observed_at': None}


def save(config, replace=False):
    validate(config)
    path = home() / 'preferences.json'
    if not replace and path.exists():
        raise FileExistsError('기존 설정 변경은 setup --replace를 사용하세요.')
    for member in config['members']:
        record = lookup(member['provider'])
        efforts = record['models'].get(member['model'])
        if record['source'] == 'adapter' and efforts and member['effort'] not in (*efforts, 'default'):
            raise ValueError(f'지원 강도를 확인하세요: {efforts}')
        if efforts is None or record['source'] != 'adapter':
            print('목록에서 모델 확인 불가. 실제 호출에서 확인해야 합니다.', file=sys.stderr)
    write_json(path, config, replace)


def choose(label, options):
    print(label, file=sys.stderr)
    for index, option in enumerate(options, 1):
        print(f'  {index}. {option}', file=sys.stderr)
    while True:
        answer = input().strip()
        if answer in options:
            return answer
        if answer.isdecimal() and 1 <= int(answer) <= len(options):
            return options[int(answer)-1]
        print('목록의 번호나 값을 입력하세요.', file=sys.stderr)


def interactive():
    mode = choose('운영 방식 (1 단일 모델, 2 다중 모델)', ('single', 'multi'))
    members = []
    for role in (['메인'] if mode == 'single' else ['메인', '서브 1', '서브 2']):
        provider = choose(f'{role} 공급자', PROVIDERS)
        record = lookup(provider)
        if record['source'] == 'cached':
            print('마지막 목록 조회 시각', record['observed_at'], file=sys.stderr)
        models = record['models']
        model = choose('모델 선택', [*models, '직접 입력']) if models else '직접 입력'
        if model == '직접 입력':
            print('사용할 정확한 모델 ID를 입력하세요.', file=sys.stderr)
            model = input().strip()
        efforts = models.get(model)
        if efforts:
            effort = choose('추론 강도', list(dict.fromkeys([*efforts, 'default'])))
        else:
            print('강도 정보 없음. 확인한 강도를 입력하거나 Enter로 공급자 기본값을 선택하세요.', file=sys.stderr)
            effort = input().strip() or 'default'
        members.append(dict(provider=provider, model=model, effort=effort))
    level = choose('검토 수준', LEVELS)
    parallel = choose('병렬 실행', ('허용', '순차 실행')) == '허용'
    config = dict(mode=mode, members=members, level=level, parallel=parallel)
    validate(config)
    print(json.dumps(config, ensure_ascii=False, indent=2), file=sys.stderr)
    if choose('이 설정을 저장할까요?', ('저장', '취소')) != '저장':
        raise ValueError('저장 취소')
    return config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    commands.add_parser('show')
    setup = commands.add_parser('setup')
    setup.add_argument('--stdin', action='store_true', help='Read preferences JSON from stdin')
    setup.add_argument('--replace', action='store_true', help='Explicitly replace existing preferences')
    commands.add_parser('catalog').add_argument('provider', nargs='?', choices=PROVIDERS)
    args = parser.parse_args()
    if args.action == 'catalog':
        import providers
        names = [args.provider] if args.provider else PROVIDERS
        result = {name: dict(lookup(name), installed=bool(providers.discover(name))) for name in names}
    elif args.action == 'show':
        result = load()
        if result is None:
            parser.error('초기 설정이 필요합니다. settings.py setup')
    elif not args.replace and (home() / 'preferences.json').exists():
        if args.stdin:
            parser.error('기존 설정 변경은 setup --replace --stdin을 사용하세요.')
        result = load()
    else:
        if args.stdin:
            result = json.loads(sys.stdin.read().lstrip('\ufeff'))
        elif sys.stdin.isatty():
            result = interactive()
        else:
            parser.error('초기 설정이 필요합니다. 터미널에서 setup 또는 setup --stdin을 사용하세요.')
        save(result, args.replace)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, EOFError) as error:
        sys.exit(f'Settings error: {error}')

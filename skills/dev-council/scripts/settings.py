"""User-owned preferences. Catalog refresh never changes model selections."""
import argparse
from hashlib import sha256
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

CLI_PROVIDERS = ('codex', 'claude', 'antigravity')
PROVIDERS = CLI_PROVIDERS
EFFORT = r'[a-z0-9][a-z0-9_-]{0,31}'
STRENGTH = {'reasoningEffort', 'effort', 'thought_level', 'reasoning_effort'}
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


def canonical_provider(name):
    name = name.lower()
    return 'claude' if name == 'claudeagent' else name


def normalize_base_model(model):
    name = model.lower().rsplit('/', 1)[-1]
    name = re.sub(
        r'(?:\[[^][]+\]|-v\d+:\d+|-(?:latest|low|medium|high|xhigh|max|\d{8}|\d{4}-\d{2}-\d{2}))+$',
        '',
        name,
    )
    if ':' in name:
        name = name.rsplit(':', 1)[-1]
    return name


def validate(config, strict_base_model=False):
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
    bases = set()
    for member in members:
        if not isinstance(member, dict) or set(member) != {'provider', 'model', 'effort'}:
            raise ValueError('Expected provider, model, effort')
        if not isinstance(member['provider'], str) or not re.fullmatch(
                r'[a-zA-Z][a-zA-Z0-9._-]{0,63}', member['provider']):
            raise ValueError('Unknown provider')
        for field in ('model', 'effort'):
            value = member[field]
            pattern = EFFORT if field == 'effort' else r'[A-Za-z0-9][A-Za-z0-9._:/\[\]-]{0,199}'
            if not isinstance(value, str) or not re.fullmatch(pattern, value):
                raise ValueError(f'Invalid {field}')
        key = (canonical_provider(member['provider']), member['model'].lower())
        if key in seen:
            raise ValueError('Duplicate provider/model')
        seen.add(key)
        base = normalize_base_model(member['model'])
        if base in bases:
            if strict_base_model:
                raise ValueError(f'기반 모델 중복: {base}')
            print(f'경고: 기존 설정의 기반 모델 중복: {base}', file=sys.stderr)
        bases.add(base)


def load():
    try:
        raw = (home() / 'preferences.json').read_text(encoding='utf-8-sig')
    except FileNotFoundError:
        return None
    config = json.loads(raw)
    validate(config)
    return config


def checked_preview(expected):
    """Read once and return only the settings bound to the private preview."""
    import stat

    path = home() / 'preferences.json'
    if (not path.is_relative_to(Path.home()) or path.anchor.startswith(('//', chr(92)*2))
            or '..' in path.parts):
        raise ValueError('Invalid preview path')

    def inspect():
        for part in (*reversed(path.parents), path):
            info = part.lstat()
            if (getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                    or not (stat.S_ISREG if part == path else stat.S_ISDIR)(info.st_mode)):
                raise ValueError('Unexpected preview path')
        if info.st_nlink != 1:
            raise ValueError('Linked settings')
        return info

    def unique(items):
        if len(dict(items)) != len(items):
            raise ValueError('Duplicate field')
        return dict(items)

    before = inspect()
    with path.open('rb') as stream:
        opened = os.fstat(stream.fileno())
        data = stream.read(16385)
        after = inspect()
        if (len(data) > 16384 or not opened.st_ino or not os.path.samestat(before, opened)
                or not os.path.samestat(opened, after) or before.st_mtime_ns != after.st_mtime_ns
                or len(data) != after.st_size):
            raise ValueError('Unstable settings')
    config = json.loads(data.decode('utf-8-sig'), object_pairs_hook=unique)
    path_id = sha256(str(path).encode()).hexdigest()
    values = json.dumps(config, sort_keys=True, separators=(',', ':'))
    if sha256((path_id + values).encode()).hexdigest() != expected:
        raise ValueError('Preview mismatch')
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


def save(config, replace=False, catalog_mode='cli'):
    validate(config, strict_base_model=True)
    if catalog_mode not in ('cli', 't3', 'orca'):
        raise ValueError('Invalid catalog mode')
    path = home() / 'preferences.json'
    if not replace and path.exists():
        raise FileExistsError('기존 설정 변경은 setup --replace를 사용하세요.')
    for member in config['members']:
        if catalog_mode in ('t3', 'orca'):
            continue
        provider = canonical_provider(member['provider'])
        if provider not in CLI_PROVIDERS:
            print(f'{provider}: 로컬 CLI 미지원, T3 위임 필요', file=sys.stderr)
            continue
        record = lookup(provider)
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


def validate_targets(config, targets):
    if not isinstance(targets, list) or len(targets) != len(config['members']):
        raise ValueError('T3 대상 개수 불일치')
    for member, target in zip(config['members'], targets):
        if not isinstance(target, dict) or set(target) != {'providerInstanceId', 'model', 'options'}:
            raise ValueError('Invalid T3 target')
        instance = target['providerInstanceId']
        if not isinstance(instance, str) or not instance.strip() or target['model'] != member['model']:
            raise ValueError('Invalid T3 instance or model')
        options = target['options']
        if not isinstance(options, dict):
            raise ValueError('Invalid T3 options')
        strength_keys = [k for k in options if k in STRENGTH]
        if len(strength_keys) > 1:
            raise ValueError('중복 추론 강도 옵션')
        if member['effort'] != 'default' and not strength_keys:
            raise ValueError(f'추론 강도 옵션 누락: {member["effort"]}')
        for key, value in options.items():
            if key in STRENGTH and isinstance(value, str) and re.fullmatch(EFFORT, value):
                if member['effort'] in (value, 'default'):
                    continue
            if key in ('fastMode', 'ultracode') and value is False:
                continue
            if key == 'serviceTier' and value in ('default', 'priority'):
                continue
            raise ValueError(f'허용되지 않은 T3 옵션: {key}')


def target_document(data, *, saving=False):
    raw = (home() / 'preferences.json').read_bytes()
    config = json.loads(raw.decode('utf-8-sig'))
    validate(config)
    fingerprint = sha256(raw).hexdigest()
    if saving and isinstance(data, dict) and set(data) == {'members'}:
        data = dict(data, version=1, preferences_sha256=fingerprint)
    if (not isinstance(data, dict) or set(data) != {'members', 'version', 'preferences_sha256'}
            or type(data['version']) is not int or data['version'] != 1
            or data['preferences_sha256'] != fingerprint):
        raise ValueError('T3 version 또는 preferences SHA256 불일치')
    validate_targets(config, data['members'])
    return data


def save_t3_targets(data, replace=False):
    document = target_document(data, saving=True)
    write_json(home() / 't3-targets.json', document, replace)
    return document


def load_t3_targets():
    return target_document(json.loads((home() / 't3-targets.json').read_text(encoding='utf-8-sig')))


def _interactive():
    import providers
    mode = choose('1. 운영 방식 (1 단일 모델, 2 다중 모델)', ('single', 'multi'))
    members = []
    selections = []
    for name in PROVIDERS:
        print(name, '설치됨' if providers.discover(name) else 'CLI 미설치', file=sys.stderr)
    for role in (['메인'] if mode == 'single' else ['메인', '서브 1', '서브 2']):
        while True:
            provider = choose(f'2. {role} 공급자', PROVIDERS)
            record = lookup(provider)
            if record['source'] == 'cached':
                print('마지막 목록 조회 시각', record['observed_at'], file=sys.stderr)
            models = record['models']
            model = choose('모델 선택', [*models, '직접 입력']) if models else '직접 입력'
            if model == '직접 입력':
                print('사용할 정확한 모델 ID를 입력하세요.', file=sys.stderr)
                model = input().strip()
            if all(normalize_base_model(model) != normalize_base_model(m) for _, m, _ in selections):
                selections.append((provider, model, models.get(model)))
                break
            print('기반 모델 중복. 다른 모델을 선택하세요.', file=sys.stderr)
    for provider, model, efforts in selections:
        print('3.', provider, model, file=sys.stderr)
        if efforts:
            effort = choose('추론 강도', list(dict.fromkeys([*efforts, 'default'])))
        else:
            print('강도 정보 없음. 확인한 강도를 입력하거나 Enter로 공급자 기본값을 선택하세요.', file=sys.stderr)
            effort = input().strip() or 'default'
        members.append(dict(provider=provider, model=model, effort=effort))
    level = choose('4. 검토 수준', LEVELS)
    parallel = choose('병렬 실행', ('허용', '순차 실행')) == '허용'
    config = dict(mode=mode, members=members, level=level, parallel=parallel)
    validate(config, strict_base_model=True)
    print(json.dumps(config, ensure_ascii=False, indent=2), file=sys.stderr)
    choice = choose('이 설정을 저장할까요?', ('저장', '이번만 사용 (저장 안 함)', '취소'))
    if choice == '취소':
        raise ValueError('저장 취소')
    return config, choice == '저장'


def interactive():
    config, _ = _interactive()
    return config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    commands.add_parser('show').add_argument('--expect-preview')
    commands.add_parser('show-t3-targets')
    targets = commands.add_parser('save-t3-targets')
    targets.add_argument('--stdin', action='store_true', required=True)
    targets.add_argument('--replace', action='store_true')
    setup = commands.add_parser('setup')
    setup.add_argument('--catalog-mode', choices=('cli', 't3', 'orca'), default='cli')
    setup.add_argument('--stdin', action='store_true', help='Read preferences JSON from stdin')
    setup.add_argument('--replace', action='store_true', help='Explicitly replace existing preferences')
    commands.add_parser('catalog').add_argument('provider', nargs='?', choices=PROVIDERS)
    args = parser.parse_args()
    if args.action == 'save-t3-targets':
        result = save_t3_targets(json.loads(sys.stdin.read().lstrip('\ufeff')), args.replace)
    elif args.action == 'show-t3-targets':
        result = load_t3_targets()
    elif args.action == 'catalog':
        import providers
        names = [args.provider] if args.provider else PROVIDERS
        result = {name: dict(lookup(name), installed=bool(providers.discover(name))) for name in names}
    elif args.action == 'show':
        if args.expect_preview is not None:
            result = checked_preview(args.expect_preview)
        else:
            result = load()
        if result is None:
            parser.error('초기 설정이 필요합니다. settings.py setup')
    elif not args.replace and (home() / 'preferences.json').exists():
        if args.stdin:
            parser.error('기존 설정 변경은 setup --replace --stdin을 사용하세요.')
        result = load()
    else:
        persist = True
        if args.stdin:
            result = json.loads(sys.stdin.read().lstrip('\ufeff'))
        elif args.catalog_mode in ('t3', 'orca'):
            parser.error(f'{args.catalog_mode} setup requires --stdin')
        elif sys.stdin.isatty():
            result, persist = _interactive()
        else:
            parser.error('초기 설정이 필요합니다. 터미널에서 setup 또는 setup --stdin을 사용하세요.')
        if persist:
            save(result, args.replace, args.catalog_mode)
        else:
            print('임시 설정 출력(영구 저장 안 함). CLI 일회성 실행은 별도 MY_DEV_SKILLS_HOME을 사용하세요.', file=sys.stderr)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, EOFError) as error:
        sys.exit(f'Settings error: {error}')

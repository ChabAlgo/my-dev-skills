# 명령 예시
설치 폴더에서 절대 경로로 실행한다. 설정이 비면 첫 설정 네 단계를 마친 뒤 검토한다.

```powershell
py -3 -X utf8 -B (Resolve-Path scripts/settings.py) show
py -3 -X utf8 -B (Resolve-Path scripts/council.py) t3-prepare --stage build-verify --packet review.txt --level strict
```

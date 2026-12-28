# 질문 순서 계산

조건부 결정이 많거나 상위 선택이 바뀌면 총괄이 설치된 dev-council 폴더 기준으로 `python3 -X utf8 -B scripts/decisions.py`를 호출한다(Windows는 python3 대신 py -3). 아래 형식의 JSON을 표준 입력으로 전달한다. 민감한 원문 없이 짧은 ID만 쓰고 프로젝트에 저장하지 않는다. 작은 인터뷰나 실행 금지 시 같은 규칙을 대화 안에서 적용한다.

```json
{"nodes":[
  {"id":"storage","choices":["local","server"]},
  {"id":"offline","choices":["queue","stop"],"when":{"storage":"server"}},
  {"id":"full","choices":["alert","stop"],"when":{"storage":"local"}},
  {"id":"retention","choices":["7d","30d"]}
],"answers":{"storage":"server","offline":"queue","retention":"7d"},"changes":{"storage":"local"}}
```

- nodes는 중요한 순서로 적는다. when의 모든 선행 답이 일치해야 열린다. 최초 answers와 changes는 비운다. 자유 답변은 의미를 확인하고 선택지에 반영한다.
- 매 차례 직전 출력 answers만 이어받고 이번에 확정한 답만 changes에 넣는다. 서로 의존하는 답은 상위부터 계산하고 새로 열린 질문의 답이 명확할 때만 별도로 반영한다. 그래프 자체가 바뀌면 무효화된 답부터 제외하고 다시 계산한다.
- 예시에서는 discarded에 offline, ask에 full이 나오며 retention은 유지된다. ask는 현재 질문 후보(기본 3개), remaining은 같은 차례에 열렸지만 넘긴 개수다. ID를 사용자에게 직접 묻지 말고 선택지와 추천 이유를 풀어 쓴다.
- 잘못된 연결이나 순환은 오류다. 그래프를 바로잡기 전에는 진행하지 않는다. no_open_questions는 입력한 결정 중 열린 질문이 없다는 뜻이다. 빠진 사실·모순과 사용자 승인 여부는 별도로 확인한다.

## 여러 차례 질문할 때

- 선택 입력 asked는 앞서 실제로 물었지만 답이 없는 ID 목록, conflicts는 아직 충돌하는 활성 결정 ID 목록이다. 기본은 빈 목록이다. 조건부 결정은 부모부터 처리한다.
- 다음 호출에 waiting과 이번에 실제 질문한 미응답 ID를 합쳐 asked로 보낸다. 확정·제외된 ID는 빼고 활성 충돌만 conflicts로 넘긴다. 충돌을 해소하면 해당 ID를 conflicts에서 **빼고** changes로 답을 준다. 같은 ID를 양쪽에 넣으면 오류다. 답이 충돌하면 기존 답과 종속 답을 폐기한다.
- ask는 충돌 → 아직 묻지 않은 활성 결정 → 미응답 순이다. 새 질문이 있으면 미응답을 끼워 반복하지 않는다. 미응답만 남으면 질문을 그대로 재전송하지 말고 결정에 필요한 사례를 보강하거나 진행을 멈춘다. inactive에는 제외된 가지와 아직 선행 결정이 없는 가지가 함께 들어간다. 대화 기록에서 이유를 구분한다.

ask는 질문 후보이며 전부 묻지 않는다. 실제로 질문한 ID만 미응답에 추가한다. 확인된 조건은 answers에 유지하며 새 근거와 충돌할 때만 conflicts로 다시 연다.

선택 입력 `batch_size`는 양의 정수다. 한 번에 하나면 1, 한 번에 모두 답하겠다면 독립 질문을 담을 수 있는 크기로 조정한다. 종속 질문은 부모 답을 기다린다.

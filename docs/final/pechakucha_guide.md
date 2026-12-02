# 발표 영상 만들기 — 페차쿠차 20초 × 20장

대상 파일: `docs/final/F1x-It_Presentation_EN.pptx` (표지 1장 + 본문 20장)

영어 대본 전체: `docs/final/presentation_script_EN.md`

## 0. 평가 기준에서 꼭 지킬 것

| 항목 | 기준 | 현재 |
|---|---|---|
| 본문 장수 | 정확히 20장 (초과하면 감점) | **20장** (표지 제외) |
| 장당 시간 | 20초 자동 전환 | 모든 장에 `advTm=20000` 넣어 둠 |
| 전체 길이 | 최대 6:40 | 본문 6:40 + 표지 (표지는 녹화에서 건너뛴다) |
| 언어 | 영어 | 슬라이드·대본 모두 영어 |
| 작동 영상 | 필수 | 17장(자율주행), 18장(비상 정지) 자리 — 사람이 넣는다 |

> **표지를 20장에 넣지 않는다.** 녹화는 본문 1장부터 시작한다. 표지를 같이 보여 줘야 하면 녹화 전에 5초쯤 띄워 두고, 녹화는 본문부터 건다.

## 1. 자동 전환이 이미 들어 있는지 확인

PowerPoint에서 **전환(Transitions)** 탭 → 오른쪽 **화면 전환(Advance Slide)** 에서

- `다음 시간 후(After)` 가 체크되고 **00:20.00** 인지

- `마우스를 클릭할 때(On Mouse Click)` 는 켜 두어도 된다 (연습 중 수동으로 넘길 수 있다)

아니라면 `모두 적용(Apply To All)` 을 누른다. 생성 스크립트가 넣는 값이라 보통은 그대로 들어 있다.

## 2. 윈도우 PowerPoint에서 녹화 → mp4

1. `슬라이드 쇼` 탭 → **슬라이드 쇼 녹화** → `현재 슬라이드에서 녹화`

2. 본문 1장에서 시작한다. 카메라는 꺼도 된다(오디오만 필요하면 웹캠 아이콘을 끈다)

3. 장마다 대본을 읽는다. **직접 넘기지 말고 20초 자동 전환에 맡긴다** — 그래야 길이가 정확히 맞는다

4. 끝나면 `Esc`. 다시 하고 싶은 장만 그 장에서 다시 녹화하면 된다

5. `파일` → `내보내기` → **비디오 만들기** → `Full HD (1080p)`, `기록된 시간 및 설명 사용` → `비디오 만들기`

6. 저장 이름: `F1x-It_Presentation_EN.mp4`

> 애니메이션 GIF(6장, 16장)는 슬라이드 쇼와 내보낸 mp4에서 그대로 재생된다. 미리 보기 화면에서는 멈춰 보일 수 있다.

## 3. 맥 PowerPoint

1. `슬라이드 쇼` → **슬라이드 쇼 녹화** (같은 방식)

2. `파일` → `내보내기` → 파일 형식 **MP4**, 품질 `프레젠테이션 품질`, `기록된 시간 및 설명 사용` 체크

3. 맥에서 글꼴이 바뀌어 줄이 넘치면, 양식에 글꼴이 임베드되어 있으니 윈도우에서 내보내는 쪽이 안전하다

## 4. 리눅스 (LibreOffice Impress + OBS)

PowerPoint 녹화 기능이 없으므로 화면 녹화로 대신한다.

```bash

sudo apt-get install -y obs-studio ffmpeg

soffice --show docs/final/F1x-It_Presentation_EN.pptx

```

1. Impress에서 `슬라이드 쇼` → `슬라이드 쇼 설정` → **자동 전환 시간 사용**이 켜져 있는지 본다

2. OBS에서 `화면 캡처` 소스 + `오디오 입력 캡처`(마이크)를 만든다. 출력은 1920×1080, 30 fps, mp4

3. 녹화를 걸고 본문 1장부터 쇼를 시작한다. 20초 전환은 Impress가 처리한다

4. 앞뒤를 자르려면:

```bash

ffmpeg -i raw.mkv -ss 00:00:03 -t 00:06:40 -c copy F1x-It_Presentation_EN.mp4

```

> Impress는 PowerPoint의 임베드 글꼴을 다 살리지 못한다. 제출본은 윈도우나 맥에서 뽑는 쪽을 권한다.

## 5. 작동 영상 클립 넣기 (17장, 18장)

두 장은 점선 자리 상자만 있다. **20초 이내로 자른 클립**을 넣고 상자는 지운다.

```bash

# 20초로 자르기 (ffmpeg이 없으면: sudo apt-get install -y ffmpeg)

ffmpeg -i 원본.mp4 -ss 00:00:05 -t 00:00:19 -an docs/final/clips/drive_19s.mp4

```

PowerPoint에서 `삽입` → `비디오` → `이 디바이스` 로 넣고, `재생` 탭에서 **자동 실행(Start: Automatically)** 으로 둔다. 20초 전환이 걸려 있으므로 클립이 19초를 넘으면 끝까지 못 본다.

소리가 들어간 클립은 내레이션과 겹친다. 그 장은 자막을 넣고 `-an`으로 소리를 빼는 쪽이 낫다.

6장과 16장은 이미 애니메이션 GIF(각 19초)가 들어 있어 따로 녹화하지 않아도 된다. 실제 bag 재생 화면으로 바꾸고 싶으면 `bash tools/record_bag_clip.sh mask` 를 쓴다.

## 6. 길이 확인 체크리스트

녹화 전:

- [ ] 본문이 **20장**인지 (표지 제외). `python3 docs/final/make_pechakucha_pptx.py` 가 장수를 찍어 준다

- [ ] 모든 장의 `다음 시간 후`가 **00:20.00** 인지

- [ ] 17·18장의 영상 클립이 **19초 이하**인지 (`ffprobe -show_entries format=duration 파일.mp4`)

- [ ] 각 장 대본을 소리 내어 읽어 **18초 안**에 끝나는지 (단어 수는 아래 표)

- [ ] 사진 자리(3·9장)와 영상 자리(17·18장)의 점선 상자를 **다 지웠는지**

- [ ] 표지의 지도교수·멘토 TODO를 채웠는지


녹화 후:

- [ ] mp4 길이가 **6:40 이하**인지:

```bash

ffprobe -v error -show_entries format=duration -of csv=p=0 F1x-It_Presentation_EN.mp4

# 400 이하(초)여야 한다. 6:40 = 400 s

```

- [ ] 마지막 장 내레이션이 잘리지 않았는지

- [ ] 소리 크기가 장마다 들쭉날쭉하지 않은지

## 7. 장별 대본 단어 수

| # | 슬라이드 | 단어 | 분당 단어 | 구간 |
|---|---|---|---|---|
| 1 | Every spot in a corridor looks the same | 50 | 150 | 0:00 – 0:20 |
| 2 | Our idea: if you are not sure, slow down | 46 | 138 | 0:20 – 0:40 |
| 3 | Our car | 46 | 138 | 0:40 – 1:00 |
| 4 | The whole system in six boxes | 47 | 141 | 1:00 – 1:20 |
| 5 | The test track | 46 | 138 | 1:20 – 1:40 |
| 6 | Blinding the scanner on purpose | 53 | 159 | 1:40 – 2:00 |
| 7 | Measuring "how sure am I?" | 50 | 150 | 2:00 – 2:20 |
| 8 | We wrote the pass marks down first | 50 | 150 | 2:20 – 2:40 |
| 9 | Collecting the real data | 47 | 141 | 2:40 – 3:00 |
| 10 | A bug of our own, found and fixed | 53 | 159 | 3:00 – 3:20 |
| 11 | The result: confidence did not react | 47 | 141 | 3:20 – 3:40 |
| 12 | Is it just a bug? Six checks say no | 51 | 153 | 3:40 – 4:00 |
| 13 | Why? The corridor itself | 49 | 147 | 4:00 – 4:20 |
| 14 | Would another signal help? No | 50 | 150 | 4:20 – 4:40 |
| 15 | Our decision: stop, and say why | 48 | 144 | 4:40 – 5:00 |
| 16 | Our controller plans one second ahead | 47 | 141 | 5:00 – 5:20 |
| 17 | It drives itself | 46 | 138 | 5:20 – 5:40 |
| 18 | Safety first, and separately | 46 | 138 | 5:40 – 6:00 |
| 19 | What we learned | 45 | 135 | 6:00 – 6:20 |
| 20 | Next steps, and thank you | 47 | 141 | 6:20 – 6:40 |
| | **합계** | **964** | 평균 **145** | **6:40** |

45~55단어 안에 전부 들어온다(최소 45, 최대 53). 20초에 약 145단어는 발표 속도로 편안한 쪽이다.

## 8. 정직하게 말할 것

- 결론은 **사전에 동결한 기준에서 Confidence가 통과하지 못해 속도 비교 실험으로 가지 않았다**는 것이다. 원인 분석이 그 판단을 뒷받침한다

- 선형 MPC는 **별도로** 실차 주행 검증을 통과했다. 연구 결론과 섞지 않는다

- 6장의 애니메이션은 코스 기하로 그린 **설명용**이고 녹화된 스캔이 아니다. 16장의 예측 궤적도 로그의 상태에서 **다시 적분**한 것이다

- 판정에 쓴 데이터의 한계 3종(gain 추정, 출발 전 정지 규칙 위반, 녹화 시작 위치 추정)은 포스터 4절에 작은 글씨로 적어 두었다. 질문이 나오면 그대로 답한다

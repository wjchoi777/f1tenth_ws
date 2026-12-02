# 영어 제출물에 사람이 넣어야 할 사진·영상

`docs/final/F1x-It_Presentation_EN.pptx`(표지 1 + 본문 20장)와
`docs/final/F1x-It_Poster_EN.pptx`에는 **점선 상자와 표시만** 들어 있다.
`docs/final/media/` 가 비어 있어서 자리만 잡아 두었다.

- 상자는 점선 테두리에 연한 바탕이다. 사진·영상을 넣은 뒤 **상자와 안내 글은 지운다.**
- 사진은 가로로 찍는다. 발표는 가로 4:3 ~ 3:2, 포스터는 가로가 긴 사진이 맞는다.
- 개인 정보(얼굴, 이름표, 화면 속 사용자명)가 보이면 가린다. 저장소·zip에 넣지 않는다.
- 파일은 `docs/final/media/` 에 둔다(gitignore 대상이다).

---

## 1. 사진 (4장)

| # | 어디에 | 어떤 사진 | 캡션(영어) |
|---|---|---|---|
| 사진 A | **발표 3장** `[PHOTO: car side view]` | 차를 **옆에서**. 위쪽 라이다, 아래 컴퓨터·모터 드라이버·배터리가 한 장에 다 보이게. 배경은 단순하게 | Our car: laser scanner on top, computer and motor driver underneath |
| 사진 B | **발표 9장** `[PHOTO: corridor seen from the start line]` | 출발점에서 **주행 방향(서쪽)** 을 본 복도 전경. 열화 구간의 평평한 벽이 같이 나오게. 차를 출발 마커에 놓으면 더 좋다 | The test corridor: 2.875 m wide, flat walls where we blind the scanner |
| 사진 C | **포스터 5절** `[PHOTO: car driving]` | 복도에서 MPC로 달리는 차. 옆이나 뒤에서, 복도 길이가 같이 보이게 | Driving itself at 0.45 m/s |
| 사진 D | **포스터 5절** `[PHOTO: emergency stop]` | 차 앞에 상자가 놓여 있고 차가 서 있는 장면. 차와 상자 사이 거리가 보이게 옆에서 | The car stopped by its own watchdog |

> 사진 A·B는 한국어 제출물의 사진 1·3과 같은 사진을 쓰면 된다
> (`docs/final/media_slots.md`). 사진 C·D는 사진 4·5와 같다.

## 2. 영상 (2개, 각 20초 이내)

| # | 어디에 | 내용 | 자르는 법 |
|---|---|---|---|
| 영상 ① | **발표 17장** `[VIDEO, clip of 20 s or less: autonomous run]` | 목표 0.45 m/s로 18 m 주행 후 정지 구간에서 정지 | `ffmpeg -i 원본.mp4 -ss 00:00:05 -t 00:00:19 -an clips/drive_19s.mp4` |
| 영상 ② | **발표 18장** `[VIDEO, clip of 20 s or less: emergency stop]` | 전방 장애물에 래치 → 명령 속도 0 → 스스로 풀리지 않는다 (204 회차) | 같은 방법, 19초 이하 |

**20초 자동 전환이 걸려 있으므로 19초를 넘으면 끝까지 보이지 않는다.**
`재생` 탭에서 자동 실행으로 두고, 소리는 내레이션과 겹치므로 `-an`으로 뺀다.

### 영상에 반드시 넣을 자막 (영어)

- `Replay of a recorded run on the real car.` — bag 재생 화면이면 그렇게 적는다
- `Same recorded drive, different blinding — the car was not driven twice.` — L0/L2 비교 클립
- `Corrected data: the speed gain was estimated from the same runs; the stop-before-start
  rule was broken; recording start positions are estimates.`

## 3. QR 코드 (1개)

| # | 어디에 | 내용 |
|---|---|---|
| QR 1 | **발표 20장**, **포스터 6절** — 이미 들어 있다 | GitHub 저장소 `github.com/wjchoi777/f1tenth_ws` |
| QR 2 | **발표 20장**, **포스터 6절** `[QR: video URL - TODO]` | 유튜브에 영상을 올린 뒤 그 URL로 QR을 만든다 |

QR 2를 만들려면 URL을 넣고 다시 생성한다:

```bash
python3 - <<'EOF'
import qrcode
qrcode.make('https://youtu.be/<VIDEO_ID>').save('docs/final/figures_en/en20_qr_video.png')
EOF
```

그리고 `docs/final/make_pechakucha_pptx.py`의 20장 `extra_slot`과
`docs/final/make_poster_en.py`의 6절 `slot(...)` 을 `picture(...)` 로 바꿔 다시 만든다.

## 4. 넣은 뒤 확인

- [ ] 발표 3·9·17·18장의 점선 상자가 **모두 사라졌는지**
- [ ] 포스터 5절의 점선 상자 두 개가 사라졌는지
- [ ] 영상 클립이 **19초 이하**인지 (`ffprobe -show_entries format=duration`)
- [ ] 발표 표지의 지도교수·멘토 TODO를 채웠는지
- [ ] 본문이 여전히 **정확히 20장**인지 (사진을 넣느라 장을 추가하지 않았는지)
- [ ] 사진에 개인 정보가 없는지

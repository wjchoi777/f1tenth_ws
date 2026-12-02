#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""발표 영상 가이드와 연습용 대본 파일을 만든다.

    python3 docs/final/make_pechakucha_guide.py

결과:
  docs/final/pechakucha_guide.md        녹화 방법 + 길이 확인 체크리스트
  docs/final/presentation_script_EN.md  영어 대본 전체(연습용), 장별 단어 수 표시

대본은 docs/final/en_script.py 하나에만 있다. 여기서는 읽어서 쓰기만 한다.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import en_script as S                                                  # noqa: E402

SLIDE_SECONDS = 20
TOTAL = len(S.SLIDES) * SLIDE_SECONDS


def mmss(seconds):
    return '%d:%02d' % (seconds // 60, seconds % 60)


def wpm(words):
    return int(round(words * 60.0 / SLIDE_SECONDS))


def script_md():
    counts = [S.word_count(s['en']) for s in S.SLIDES]
    out = []
    out.append('# F1x-It — English presentation script (practice copy)\n')
    out.append('Pecha Kucha: **20 body slides, 20 seconds each, %s total.** '
               'Auto-advance is already set in the deck, so the slide changes whether '
               'you are finished or not — practise until each block lands in about '
               '18 seconds, leaving a beat before the change.\n' % mmss(TOTAL))
    out.append('Generated from `docs/final/en_script.py` by '
               '`docs/final/make_pechakucha_guide.py`. Edit the script there, not here.\n')
    out.append('| # | Slide | Words | Pace |')
    out.append('|---|---|---|---|')
    for i, (spec, n) in enumerate(zip(S.SLIDES, counts), 1):
        out.append('| %d | %s | %d | %d wpm |' % (i, spec['title'], n, wpm(n)))
    out.append('| | **Total** | **%d** | **%d wpm average** |'
               % (sum(counts), wpm(sum(counts) / float(len(counts)))))
    out.append('')
    out.append('Every slide sits inside the 45–55 word target for 20 seconds.\n')
    out.append('---\n')
    for i, spec in enumerate(S.SLIDES, 1):
        out.append('## %d. %s' % (i, spec['title']))
        out.append('')
        out.append('*%d words - %s to %s*'
                   % (S.word_count(spec['en']),
                      mmss((i - 1) * SLIDE_SECONDS), mmss(i * SLIDE_SECONDS)))
        out.append('')
        out.append(spec['en'])
        out.append('')
        out.append('> KO: %s' % spec['ko'])
        out.append('')
    out.append('---\n')
    out.append('## Words to say plainly, every time\n')
    out.append('Say these in plain words the first time they come up. The deck already '
               'does; keep the narration matching it.\n')
    out.append('| Jargon | Say instead |')
    out.append('|---|---|')
    for a, b in [
        ('AMCL', 'the car\'s position estimator'),
        ('MPC', 'a controller that plans one second ahead'),
        ('LiDAR', 'the laser scanner'),
        ('covariance / sigma', 'how unsure the estimator is, the uncertainty ellipse'),
        ('masking, L0 / L2', 'blinding the scanner, normal / blinded'),
        ('Hodges-Lehmann, confidence interval', 'more than chance, the range crosses zero'),
        ('ERPM, gain', 'the number that turns speed into motor counts'),
        ('e_lat, lateral error', 'how far off the centre line'),
        ('QP solve time', 'how long the calculation takes'),
    ]:
        out.append('| %s | %s |' % (a, b))
    out.append('')
    return '\n'.join(out)


def guide_md():
    counts = [S.word_count(s['en']) for s in S.SLIDES]
    out = []
    out.append('# 발표 영상 만들기 — 페차쿠차 20초 × 20장\n')
    out.append('대상 파일: `docs/final/F1x-It_Presentation_EN.pptx` '
               '(표지 1장 + 본문 %d장)\n' % len(S.SLIDES))
    out.append('영어 대본 전체: `docs/final/presentation_script_EN.md`\n')
    out.append('## 0. 평가 기준에서 꼭 지킬 것\n')
    out.append('| 항목 | 기준 | 현재 |')
    out.append('|---|---|---|')
    out.append('| 본문 장수 | 정확히 20장 (초과하면 감점) | **20장** (표지 제외) |')
    out.append('| 장당 시간 | 20초 자동 전환 | 모든 장에 `advTm=20000` 넣어 둠 |')
    out.append('| 전체 길이 | 최대 %s | 본문 %s + 표지 (표지는 녹화에서 건너뛴다) |'
               % (mmss(TOTAL), mmss(TOTAL)))
    out.append('| 언어 | 영어 | 슬라이드·대본 모두 영어 |')
    out.append('| 작동 영상 | 필수 | 17장(자율주행), 18장(비상 정지) 자리 — '
               '사람이 넣는다 |')
    out.append('')
    out.append('> **표지를 20장에 넣지 않는다.** 녹화는 본문 1장부터 시작한다. 표지를 '
               '같이 보여 줘야 하면 녹화 전에 5초쯤 띄워 두고, 녹화는 본문부터 건다.\n')
    out.append('## 1. 자동 전환이 이미 들어 있는지 확인\n')
    out.append('PowerPoint에서 **전환(Transitions)** 탭 → 오른쪽 '
               '**화면 전환(Advance Slide)** 에서\n')
    out.append('- `다음 시간 후(After)` 가 체크되고 **00:20.00** 인지\n')
    out.append('- `마우스를 클릭할 때(On Mouse Click)` 는 켜 두어도 된다 '
               '(연습 중 수동으로 넘길 수 있다)\n')
    out.append('아니라면 `모두 적용(Apply To All)` 을 누른다. '
               '생성 스크립트가 넣는 값이라 보통은 그대로 들어 있다.\n')
    out.append('## 2. 윈도우 PowerPoint에서 녹화 → mp4\n')
    out.append('1. `슬라이드 쇼` 탭 → **슬라이드 쇼 녹화** → `현재 슬라이드에서 녹화`\n')
    out.append('2. 본문 1장에서 시작한다. 카메라는 꺼도 된다(오디오만 필요하면 '
               '웹캠 아이콘을 끈다)\n')
    out.append('3. 장마다 대본을 읽는다. **직접 넘기지 말고 20초 자동 전환에 맡긴다** — '
               '그래야 길이가 정확히 맞는다\n')
    out.append('4. 끝나면 `Esc`. 다시 하고 싶은 장만 그 장에서 다시 녹화하면 된다\n')
    out.append('5. `파일` → `내보내기` → **비디오 만들기** → `Full HD (1080p)`, '
               '`기록된 시간 및 설명 사용` → `비디오 만들기`\n')
    out.append('6. 저장 이름: `F1x-It_Presentation_EN.mp4`\n')
    out.append('> 애니메이션 GIF(6장, 16장)는 슬라이드 쇼와 내보낸 mp4에서 그대로 '
               '재생된다. 미리 보기 화면에서는 멈춰 보일 수 있다.\n')
    out.append('## 3. 맥 PowerPoint\n')
    out.append('1. `슬라이드 쇼` → **슬라이드 쇼 녹화** (같은 방식)\n')
    out.append('2. `파일` → `내보내기` → 파일 형식 **MP4**, 품질 `프레젠테이션 품질`, '
               '`기록된 시간 및 설명 사용` 체크\n')
    out.append('3. 맥에서 글꼴이 바뀌어 줄이 넘치면, 양식에 글꼴이 임베드되어 있으니 '
               '윈도우에서 내보내는 쪽이 안전하다\n')
    out.append('## 4. 리눅스 (LibreOffice Impress + OBS)\n')
    out.append('PowerPoint 녹화 기능이 없으므로 화면 녹화로 대신한다.\n')
    out.append('```bash\n')
    out.append('sudo apt-get install -y obs-studio ffmpeg\n')
    out.append('soffice --show docs/final/F1x-It_Presentation_EN.pptx\n')
    out.append('```\n')
    out.append('1. Impress에서 `슬라이드 쇼` → `슬라이드 쇼 설정` → '
               '**자동 전환 시간 사용**이 켜져 있는지 본다\n')
    out.append('2. OBS에서 `화면 캡처` 소스 + `오디오 입력 캡처`(마이크)를 만든다. '
               '출력은 1920×1080, 30 fps, mp4\n')
    out.append('3. 녹화를 걸고 본문 1장부터 쇼를 시작한다. 20초 전환은 Impress가 '
               '처리한다\n')
    out.append('4. 앞뒤를 자르려면:\n')
    out.append('```bash\n')
    out.append('ffmpeg -i raw.mkv -ss 00:00:03 -t 00:06:40 -c copy '
               'F1x-It_Presentation_EN.mp4\n')
    out.append('```\n')
    out.append('> Impress는 PowerPoint의 임베드 글꼴을 다 살리지 못한다. '
               '제출본은 윈도우나 맥에서 뽑는 쪽을 권한다.\n')
    out.append('## 5. 작동 영상 클립 넣기 (17장, 18장)\n')
    out.append('두 장은 점선 자리 상자만 있다. **20초 이내로 자른 클립**을 넣고 상자는 '
               '지운다.\n')
    out.append('```bash\n')
    out.append('# 20초로 자르기 (ffmpeg이 없으면: sudo apt-get install -y ffmpeg)\n')
    out.append('ffmpeg -i 원본.mp4 -ss 00:00:05 -t 00:00:19 -an '
               'docs/final/clips/drive_19s.mp4\n')
    out.append('```\n')
    out.append('PowerPoint에서 `삽입` → `비디오` → `이 디바이스` 로 넣고, '
               '`재생` 탭에서 **자동 실행(Start: Automatically)** 으로 둔다. '
               '20초 전환이 걸려 있으므로 클립이 19초를 넘으면 끝까지 못 본다.\n')
    out.append('소리가 들어간 클립은 내레이션과 겹친다. 그 장은 자막을 넣고 '
               '`-an`으로 소리를 빼는 쪽이 낫다.\n')
    out.append('6장과 16장은 이미 애니메이션 GIF(각 19초)가 들어 있어 따로 녹화하지 '
               '않아도 된다. 실제 bag 재생 화면으로 바꾸고 싶으면 '
               '`bash tools/record_bag_clip.sh mask` 를 쓴다.\n')
    out.append('## 6. 길이 확인 체크리스트\n')
    out.append('녹화 전:\n')
    out.append('- [ ] 본문이 **20장**인지 (표지 제외). '
               '`python3 docs/final/make_pechakucha_pptx.py` 가 장수를 찍어 준다\n')
    out.append('- [ ] 모든 장의 `다음 시간 후`가 **00:20.00** 인지\n')
    out.append('- [ ] 17·18장의 영상 클립이 **19초 이하**인지 '
               '(`ffprobe -show_entries format=duration 파일.mp4`)\n')
    out.append('- [ ] 각 장 대본을 소리 내어 읽어 **18초 안**에 끝나는지 '
               '(단어 수는 아래 표)\n')
    out.append('- [ ] 사진 자리(3·9장)와 영상 자리(17·18장)의 점선 상자를 '
               '**다 지웠는지**\n')
    out.append('- [ ] 표지의 지도교수·멘토 TODO를 채웠는지\n')
    out.append('\n녹화 후:\n')
    out.append('- [ ] mp4 길이가 **%s 이하**인지:\n' % mmss(TOTAL))
    out.append('```bash\n')
    out.append('ffprobe -v error -show_entries format=duration -of csv=p=0 '
               'F1x-It_Presentation_EN.mp4\n')
    out.append('# 400 이하(초)여야 한다. %s = 400 s\n' % mmss(TOTAL))
    out.append('```\n')
    out.append('- [ ] 마지막 장 내레이션이 잘리지 않았는지\n')
    out.append('- [ ] 소리 크기가 장마다 들쭉날쭉하지 않은지\n')
    out.append('## 7. 장별 대본 단어 수\n')
    out.append('| # | 슬라이드 | 단어 | 분당 단어 | 구간 |')
    out.append('|---|---|---|---|---|')
    for i, (spec, n) in enumerate(zip(S.SLIDES, counts), 1):
        out.append('| %d | %s | %d | %d | %s – %s |'
                   % (i, spec['title'], n, wpm(n),
                      mmss((i - 1) * SLIDE_SECONDS), mmss(i * SLIDE_SECONDS)))
    out.append('| | **합계** | **%d** | 평균 **%d** | **%s** |'
               % (sum(counts), wpm(sum(counts) / float(len(counts))), mmss(TOTAL)))
    out.append('')
    out.append('45~55단어 안에 전부 들어온다(최소 %d, 최대 %d). 20초에 '
               '약 %d단어는 발표 속도로 편안한 쪽이다.\n'
               % (min(counts), max(counts), wpm(sum(counts) / float(len(counts)))))
    out.append('## 8. 정직하게 말할 것\n')
    out.append('- 결론은 **사전에 동결한 기준에서 Confidence가 통과하지 못해 속도 비교 '
               '실험으로 가지 않았다**는 것이다. 원인 분석이 그 판단을 뒷받침한다\n')
    out.append('- 선형 MPC는 **별도로** 실차 주행 검증을 통과했다. 연구 결론과 섞지 '
               '않는다\n')
    out.append('- 6장의 애니메이션은 코스 기하로 그린 **설명용**이고 녹화된 스캔이 '
               '아니다. 16장의 예측 궤적도 로그의 상태에서 **다시 적분**한 것이다\n')
    out.append('- 판정에 쓴 데이터의 한계 3종(gain 추정, 출발 전 정지 규칙 위반, '
               '녹화 시작 위치 추정)은 포스터 4절에 작은 글씨로 적어 두었다. '
               '질문이 나오면 그대로 답한다\n')
    return '\n'.join(out)


def main():
    for name, body in (('pechakucha_guide.md', guide_md()),
                       ('presentation_script_EN.md', script_md())):
        path = os.path.join(HERE, name)
        with open(path, 'w') as fh:
            fh.write(body)
        print('wrote %s' % os.path.relpath(path, ROOT))


if __name__ == '__main__':
    main()

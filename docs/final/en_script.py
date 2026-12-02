# -*- coding: utf-8 -*-
"""발표 20장의 내용과 대본을 한 곳에 둔다.

`make_pechakucha_pptx.py`(슬라이드와 발표자 노트)와 `make_pechakucha_guide.py`(연습용 대본
파일과 안내서)가 둘 다 이 파일을 읽는다. 대본을 고칠 곳은 여기 하나뿐이다.

각 항목:
  title    슬라이드 제목 (영어)
  lead     제목 아래 짧은 문장 1~2개. 장당 두 줄을 넘기지 않는다
  visual   ('figure', 파일이름) | ('clip', 파일이름, 자리표시 설명) | ('slot', 표시, 설명)
  extra    선택. 작은 보조 그림이나 두 번째 상자
  en       영어 대본 (20초 = 45~55단어)
  ko       한국어 대본 (20초 분량)

숫자는 docs/final/tables/ 와 결과 폴더(bags/corrected_replay/, bags/20261123/)에서만 가져왔다.
사진과 영상은 아직 없어서 자리 표시만 둔다(docs/final/media/ 가 비어 있다).
"""

TITLE_EN = ('Slow Down When You Are Not Sure: '
            'Testing a Localization-Confidence Speed Controller on a 1/10 Scale Car')
TEAM = 'F1x-It'
MEMBERS = [
    'Wonjun Choi (leader), Dept. of Smart Mobility Engineering',
    'Seongbin Park, Dept. of Naval Architecture and Ocean Engineering',
    'Chaewon Min, Dept. of Computer Engineering',
]
ADVISOR = 'Advisor: TODO'
MENTOR = 'Mentor: TODO'
TERM = 'Fall 2026'

REPO_URL = 'https://github.com/wjchoi777/f1tenth_ws'

SLIDES = [
    dict(
        title='Every spot in a corridor looks the same',
        lead=['A self-driving car first has to answer one question: where am I?'],
        visual=('figure', 'en01_problem'),
        en='A self-driving car has to know where it is. Ours figures that out by matching '
           'laser scans against a map. In a long, featureless corridor every spot looks '
           'identical. Move five metres and the scan hardly changes, so the car cannot '
           'tell how far down the hall it has travelled.',
        ko='자율주행차는 먼저 자기 위치를 알아야 합니다. 우리 차는 라이다로 잰 주변 모습을 '
           '지도와 맞춰서 위치를 찾습니다. 그런데 특징 없는 긴 복도에서는 어디서 봐도 풍경이 '
           '똑같습니다. 5미터를 가도 보이는 모습이 거의 그대로여서, 차는 복도에서 얼마나 '
           '왔는지 알지 못합니다.',
    ),
    dict(
        title='Our idea: if you are not sure, slow down',
        lead=['Turn "how sure am I?" into one number, and let that number set the speed.'],
        visual=('figure', 'en02_idea'),
        en='So here is our idea. Ask the position estimator how sure it is, turn that into '
           'one number between zero and one, and let that number set the speed. Confident, '
           'drive the full target speed. Unsure, slow down. A human driver does exactly '
           'this in fog.',
        ko='그래서 생각한 것이 이것입니다. 위치 추정기에게 "얼마나 확신하느냐"를 묻고, 그 답을 '
           '0과 1 사이 숫자 하나로 바꾼 다음, 그 숫자로 속도를 정합니다. 확신하면 목표 속도 '
           '그대로 달리고, 모르겠으면 속도를 줄입니다. 사람도 안개 속에서 똑같이 합니다.',
    ),
    dict(
        title='Our car',
        lead=['A 1/10 scale racing platform. Everything it needs is on board.'],
        visual=('slot', '[PHOTO: car side view]',
                'Laser scanner on top, small computer and motor driver underneath, '
                'battery at the back. Landscape, plain background.'),
        extra=['Laser scanner - 270 degrees, 40 sweeps a second',
               'Onboard computer - does all the thinking',
               'Motor driver and battery - 0.26 to 0.66 m/s'],
        en='This is our car, a one-tenth scale racing platform. On top sits the laser '
           'scanner that sweeps two hundred seventy degrees, forty times a second. '
           'Underneath are the small computer that does all the thinking, the motor '
           'driver, and a battery. Everything on board, nothing remote.',
        ko='이것이 우리 차입니다. 10분의 1 크기 경주용 차체입니다. 위에는 270도를 1초에 '
           '40번 훑는 라이다가 달려 있습니다. 그 아래에는 모든 계산을 하는 작은 컴퓨터와 '
           '모터 드라이버, 배터리가 들어 있습니다. 필요한 것은 전부 차 위에 있고, 바깥에서 '
           '조종하지 않습니다.',
    ),
    dict(
        title='The whole system in six boxes',
        lead=['Only one thing changes between our test conditions: the target speed.'],
        visual=('figure', 'en03_system'),
        en='Here is the whole system in six boxes. The scanner feeds the position '
           'estimator. The estimator reports how unsure it is. That becomes a confidence '
           'number, which sets a target speed, which the controller turns into steering '
           'and throttle. A separate safety stop watches the untouched scan.',
        ko='시스템 전체를 상자 여섯 개로 그렸습니다. 라이다가 위치 추정기로 들어가고, 추정기는 '
           '자기가 얼마나 불확실한지를 알려 줍니다. 그것이 신뢰도 숫자가 되고, 신뢰도가 목표 '
           '속도를 정하고, 제어기가 그것을 조향과 가속으로 바꿉니다. 비상 정지는 따로, 건드리지 '
           '않은 원본 스캔을 봅니다.',
    ),
    dict(
        title='The test track',
        lead=['One straight corridor, driven one way, in four parts.'],
        visual=('figure', 'en04_track'),
        en='We test in a real corridor, two point nine metres wide, driven one way. The run '
           'has four parts: speed up, a blinded stretch in the middle, recover, then stop. '
           'The blinded stretch sits where both walls are completely flat, the hardest '
           'place for the car.',
        ko='실제 복도에서 시험합니다. 폭은 약 2.9미터이고 한쪽 방향으로만 달립니다. 한 번의 '
           '주행은 네 구간입니다. 가속, 가운데의 열화 구간, 회복, 그리고 정지입니다. 열화 '
           '구간은 양쪽 벽이 완전히 평평한 곳에 잡았습니다. 차에게 가장 어려운 자리입니다.',
    ),
    dict(
        title='Blinding the scanner on purpose',
        lead=['We delete beams in software, so we can make the car unsure on demand.'],
        visual=('clip', 'clip_lidar_mask',
                'Animation, 19 s - normal scanner above, blinded scanner below'),
        en='To make the car unsure on demand, we blind the scanner in software. We delete '
           'the beams pointing forwards, plus a third of the rest at random. Five hundred '
           'eighty one beams out of one thousand eighty one disappear. The car still sees '
           'enough to stay safe, just less to locate itself with.',
        ko='차를 원할 때 헷갈리게 만들려고, 라이다를 소프트웨어로 가립니다. 정면을 보는 빔을 '
           '지우고, 나머지 중에서도 3분의 1을 무작위로 지웁니다. 1081개 중 581개가 사라집니다. '
           '안전을 위한 거리 측정은 그대로 두고, 위치를 찾는 데 쓰는 정보만 줄입니다.',
    ),
    dict(
        title='Measuring "how sure am I?"',
        lead=['The estimator already draws an uncertainty ellipse. We turn its size into '
              'one number.'],
        visual=('figure', 'en06_confidence'),
        en='How do we measure being unsure? The estimator already reports an uncertainty '
           'ellipse around its best guess. A small ellipse means it is sure. A big one '
           'means it is guessing. We map that size onto a single confidence number: five '
           'centimetres counts as one, thirty centimetres counts as zero.',
        ko='불확실하다는 것을 어떻게 잴까요? 위치 추정기는 이미 자기 추정값 주위에 불확실성 '
           '타원을 그려 줍니다. 타원이 작으면 확신하는 것이고, 크면 찍고 있는 것입니다. 우리는 '
           '그 크기를 신뢰도 숫자 하나로 바꿉니다. 5센티미터면 1, 30센티미터면 0입니다.',
    ),
    dict(
        title='We wrote the pass marks down first',
        lead=['Three conditions, frozen in the repository before we looked at any data.'],
        visual=('figure', 'en07_rules'),
        en='Before looking at a single measurement, we wrote the pass marks down and froze '
           'them in the repository. All six runs must get worse when blinded. The main '
           'number must move more than chance. Confidence must drop by at least zero point '
           'one. Only then did we run the test.',
        ko='측정값을 하나도 보기 전에, 합격 기준을 적어서 저장소에 동결했습니다. 여섯 번의 '
           '주행이 모두 가렸을 때 나빠져야 하고, 주 지표가 우연보다 크게 움직여야 하고, '
           '신뢰도가 최소 0.1만큼 떨어져야 합니다. 그 다음에 시험을 돌렸습니다.',
    ),
    dict(
        title='Collecting the real data',
        lead=['Six real runs, each replayed twice over: once normal, once blinded.'],
        visual=('slot', '[PHOTO: corridor seen from the start line]',
                'Looking along the driving direction, with the flat walls of the blinded '
                'stretch visible. Car on the start marker if possible.'),
        extra=['6 recorded runs on the real car',
               '36 replays: 2 blinding levels x 3 repeats x 6 runs',
               'All 36 completed'],
        en='Then we drove. Six recorded runs down the real corridor, logging every scan, '
           'every position estimate and every command the car issued. We replayed each '
           'recording twice over, once normal and once blinded, three times each. Thirty '
           'six replays in total. Exactly the same drive, different blinding.',
        ko='그리고 실제로 달렸습니다. 실제 복도에서 여섯 번 주행하며 모든 스캔과 위치 추정값, '
           '모든 명령을 기록했습니다. 그 기록을 가린 조건과 안 가린 조건으로 각각 세 번씩 다시 '
           '재생했습니다. 모두 36번입니다. 같은 주행에 가리기만 다르게 넣은 것입니다.',
    ),
    dict(
        title='A bug of our own, found and fixed',
        lead=['The speed-to-motor number was 3.8 times wrong. Three measurements fixed it.'],
        visual=('figure', 'en08_gain'),
        en='Along the way we found a bug of our own. The number that converts speed into '
           'motor counts was nearly four times wrong, so the logged distance read one '
           'hundred ninety two metres instead of about forty nine. Three independent '
           'measurements pinned down the right value. We corrected the recordings and said so.',
        ko='작업 중에 우리 쪽 버그도 찾았습니다. 속도를 모터 값으로 바꾸는 환산 계수가 거의 '
           '4배 틀려서, 기록된 주행 거리가 실제 약 49미터 대신 192미터로 찍혔습니다. 서로 '
           '독립적인 세 가지 측정으로 올바른 값을 정했습니다. 기록을 보정했고, 보정했다는 '
           '사실도 그대로 적었습니다.',
    ),
    dict(
        title='The result: confidence did not react',
        lead=['All three frozen conditions failed. The verdict was NO-GO.'],
        visual=('figure', 'en09_phase5'),
        en='And the result? Confidence did not react the way we expected. Only two of six '
           'runs got worse when blinded. The main number drifted the wrong way, and '
           'confidence changed by three hundredths where we needed a tenth. All three '
           'frozen conditions failed. The verdict was no-go.',
        ko='결과는 어땠을까요? 신뢰도가 기대한 대로 반응하지 않았습니다. 여섯 번 중 두 번만 '
           '가렸을 때 나빠졌습니다. 주 지표는 오히려 반대쪽으로 움직였고, 신뢰도 변화는 '
           '0.1이 필요한데 0.03에 그쳤습니다. 동결해 둔 세 조건이 전부 불통과였습니다. '
           '판정은 NO-GO입니다.',
    ),
    dict(
        title='Is it just a bug? Six checks say no',
        lead=['The blinding worked. The number simply did not move.'],
        visual=('figure', 'en10_checks'),
        en='Our first thought was that we had broken something. So we checked six things: '
           'the axis directions, the formula, whether the beams really vanished, whether '
           'the blinding was strong enough, the particle count, and the replay inputs. All '
           'six came back clean. The blinding worked. The number simply did not move.',
        ko='처음에는 우리가 뭔가 잘못 짰다고 생각했습니다. 그래서 여섯 가지를 점검했습니다. '
           '축 방향, 계산식, 빔이 실제로 지워졌는지, 가리기가 충분히 강했는지, 파티클 수, '
           '재생 입력입니다. 여섯 개 모두 이상이 없었습니다. 가리기는 제대로 됐고, 숫자가 '
           '움직이지 않았을 뿐입니다.',
    ),
    dict(
        title='Why? The corridor itself',
        lead=['Flat parallel walls never carried much forward information to begin with.'],
        visual=('figure', 'en11_cause'),
        en='The reason is the corridor itself. Flat parallel walls tell you where you are '
           'side to side, and which way you are pointing, but almost nothing about how far '
           'along you are. Taping over the front view removes information that a straight '
           'corridor never carried in the first place.',
        ko='원인은 복도 그 자체였습니다. 평평하고 나란한 벽은 좌우 위치와 차가 향한 방향은 '
           '알려 주지만, 앞뒤로 얼마나 왔는지는 거의 알려 주지 않습니다. 정면을 가린다는 것은, '
           '직선 복도가 애초에 갖고 있지도 않던 정보를 없애는 일이었습니다.',
    ),
    dict(
        title='Would another signal help? No',
        lead=['Half a centimetre of steering, against a metre of free space.'],
        visual=('figure', 'en12_feasibility'),
        en='Two other signals did react, so we asked whether switching to them would help. '
           'At best they move confidence by six hundredths, still under our frozen tenth. '
           'Converted into steering at the end of the plan, that is half a centimetre, '
           'against a metre of free space. Far too small.',
        ko='반응한 신호가 두 개 있어서, 그쪽으로 바꾸면 되는지 따져 봤습니다. 가장 잘 나와도 '
           '신뢰도를 0.06밖에 못 움직입니다. 동결 기준 0.1에 여전히 못 미칩니다. 그것을 예측 '
           '구간 끝의 좌우 거리로 바꾸면 0.5센티미터입니다. 양옆으로 1미터가 비어 있는데 '
           '말입니다. 너무 작습니다.',
    ),
    dict(
        title='Our decision: stop, and say why',
        lead=['We did not run the speed comparison. We reported the negative instead.'],
        visual=('figure', 'en13_decision'),
        en='So we stopped. We did not run the speed comparison, because the input it '
           'depends on is not strong enough here. Loosening the pass marks after seeing the '
           'data would have produced a nicer number that means nothing. Reporting the '
           'honest negative, with its cause, is the result.',
        ko='그래서 멈췄습니다. 속도 비교 실험은 하지 않았습니다. 그 실험이 기대는 입력 신호가 '
           '여기서는 충분히 강하지 않기 때문입니다. 결과를 보고 기준을 느슨하게 바꿨다면 보기 '
           '좋은, 그러나 아무 의미 없는 숫자가 나왔을 것입니다. 원인까지 붙인 정직한 부정 결과가 '
           '우리의 결과입니다.',
    ),
    dict(
        title='Our controller plans one second ahead',
        lead=['Twenty steps, fifty milliseconds apart, recomputed twenty times a second.'],
        visual=('clip', 'clip_mpc_plan',
                'Animation, 19 s - the predicted path redrawn from a real logged run'),
        en='The other half of the project does work. Our controller predicts one second '
           'ahead, twenty steps of fifty milliseconds, and picks the steering that brings '
           'the car back to the centre line. It redoes that whole calculation twenty times '
           'a second, on the little computer on board.',
        ko='프로젝트의 나머지 절반은 제대로 동작합니다. 우리 제어기는 1초 앞을 내다봅니다. '
           '50밀리초짜리 스무 걸음을 미리 그려 보고, 차를 중앙선으로 되돌리는 조향을 고릅니다. '
           '그 계산 전체를 1초에 스무 번 다시 합니다. 차에 달린 작은 컴퓨터 위에서요.',
    ),
    dict(
        title='It drives itself',
        lead=['Three real runs, nobody touching anything.'],
        visual=('slot', '[VIDEO, clip of 20 s or less: autonomous run]',
                'Target 0.45 m/s, 18 m driven, stops inside the marked zone. '
                'Trim to 20 s or less before placing it here.'),
        extra_figure='en15_b0',
        en='And it drives. Three real runs, with nobody touching anything. It held within '
           'four hundredths of the target speed, stayed on the centre line, and stopped '
           'inside the zone we marked every single time. The hardest calculation finished '
           'in three milliseconds, against a fifteen millisecond budget.',
        ko='그리고 실제로 달립니다. 세 번 모두 사람이 손대지 않았습니다. 목표 속도와의 차이는 '
           '0.04 이내였고, 중앙선을 따라갔으며, 세 번 다 표시해 둔 정지 구간 안에서 섰습니다. '
           '가장 오래 걸린 계산도 3밀리초로, 15밀리초 기준에 크게 못 미쳤습니다.',
    ),
    dict(
        title='Safety first, and separately',
        lead=['A watchdog on the untouched scan. Once it latches, only a human releases it.'],
        visual=('slot', '[VIDEO, clip of 20 s or less: emergency stop]',
                'Run 204 - a person puts a box in front of the moving car and it stops '
                'dead. Trim to 20 s or less.'),
        extra_figure='en16_estop',
        en='Safety was never left to the clever part. A separate watchdog reads the '
           'untouched scan and stops the car if anything enters a box in front of it. Here '
           'a person steps in. The car stops dead and stays stopped. Only a human can '
           'release it.',
        ko='안전은 똑똑한 부분에 맡기지 않았습니다. 별도의 감시 노드가 가리지 않은 원본 스캔을 '
           '읽고, 차 앞 구역에 무언가 들어오면 차를 세웁니다. 여기서 사람이 앞으로 들어옵니다. '
           '차는 즉시 멈추고 계속 멈춰 있습니다. 푸는 것은 사람만 할 수 있습니다.',
    ),
    dict(
        title='What we learned',
        lead=['Knowing when to trust your own position is itself a safety feature.'],
        visual=('figure', 'en17_impact'),
        en='What we take away is that knowing when to trust your own position is itself a '
           'safety feature. Tunnels, car parks, long blank warehouse aisles all have this '
           'problem. And a negative result, reported with its cause, teaches more than a '
           'pass mark scraped through.',
        ko='우리가 얻은 것은, 자기 위치를 언제 믿어도 되는지를 아는 것 자체가 안전 기능이라는 '
           '점입니다. 터널, 지하 주차장, 길고 밋밋한 창고 통로가 모두 같은 문제를 갖고 있습니다. '
           '그리고 원인까지 붙인 부정 결과는 간신히 통과한 숫자보다 더 많은 것을 가르쳐 줍니다.',
    ),
    dict(
        title='Next steps, and thank you',
        lead=['A narrower course, stronger blinding, and a true position to compare against.'],
        visual=('figure', 'en18_next'),
        extra_figure='en19_qr_github',
        extra_slot=('[QR: video URL - TODO]',
                    'Add once the runs are uploaded'),
        en='To give the idea a fair chance, the test needs a narrower, curvier course, '
           'stronger blinding, and a true position reference to compare against. All three '
           'are things to design in from the start next time. Code and videos are behind '
           'these codes. Thank you for listening.',
        ko='이 아이디어에 공정한 기회를 주려면 더 좁고 굽은 코스, 더 강한 가리기, 그리고 '
           '비교할 수 있는 실제 위치 기준이 필요합니다. 세 가지 모두 다음에는 처음부터 그렇게 '
           '설계할 수 있는 것들입니다. 코드와 영상은 이 코드 안에 있습니다. 들어 주셔서 '
           '감사합니다.',
    ),
]

LIMITS = (
    'Honest limits: the judged data was corrected after recording (the speed gain was '
    'estimated from the same runs, the stop-before-start rule was broken, and the '
    'recording start positions are estimates); the blinding is synthetic, applied in '
    'software; and there is no ground-truth position to compare against.'
)


def word_count(text):
    return len(text.split())

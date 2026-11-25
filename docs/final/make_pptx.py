#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""발표 초안 pptx를 만든다 (python-pptx 없이 OOXML을 직접 쓴다).

노트북에 python-pptx가 없고 설치가 막혀 있어서, 최소 구성의 pptx(zip)를 직접 만든다.
슬라이드는 placeholder 상속을 쓰지 않고 도형(텍스트 상자, 그림)만으로 그린다. 그래야
레이아웃·마스터를 최소로 두고도 PowerPoint와 LibreOffice에서 똑같이 열린다.

내용은 docs/final/presentation_outline.md와 같다. 그림은 docs/final/figures/*.png를 쓴다.

    python3 docs/final/make_pptx.py
"""
import os
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, 'figures')
OUT = os.path.join(HERE, 'presentation_draft.pptx')

# 16:9 (13.333in x 7.5in)
W, H = 12192000, 6858000
EMU_IN = 914400

FONT_EA = '맑은 고딕'   # 발표용 PC가 Windows인 경우를 기준으로 둔다
FONT_LT = 'Arial'

INK = '1A202C'
MUTED = '718096'
ACCENT = 'C53030'       # 결과·경고
ACCENT2 = '2B6CB0'      # 일반 강조
OK = '2F855A'


def esc(text):
    return (text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'))


def tx(x, y, w, h, paras, anchor='t'):
    """텍스트 상자 하나. paras는 (글자, 크기pt, 굵게, 색, 들여쓰기레벨, 글머리여부) 목록."""
    body = []
    for text, size, bold, color, level, bullet in paras:
        if not text:
            body.append('<a:p><a:pPr lvl="%d"/><a:endParaRPr lang="ko-KR" sz="%d"/></a:p>'
                        % (level, size * 100))
            continue
        bu = ('<a:buFont typeface="Arial"/><a:buChar char="•"/>' if bullet
              else '<a:buNone/>')
        body.append(
            '<a:p><a:pPr lvl="%d" marL="%d" indent="%d">%s</a:pPr>'
            '<a:r><a:rPr lang="ko-KR" altLang="en-US" sz="%d" b="%d" dirty="0">'
            '<a:solidFill><a:srgbClr val="%s"/></a:solidFill>'
            '<a:latin typeface="%s"/><a:ea typeface="%s"/></a:rPr>'
            '<a:t>%s</a:t></a:r></a:p>'
            % (level, 228600 * level + (228600 if bullet else 0),
               -228600 if bullet else 0, bu, size * 100, 1 if bold else 0, color,
               FONT_LT, FONT_EA, esc(text)))
    return ('<p:sp><p:nvSpPr><p:cNvPr id="__ID__" name="tx__ID__"/><p:cNvSpPr txBox="1"/>'
            '<p:nvPr/></p:nvSpPr>'
            '<p:spPr><a:xfrm><a:off x="%d" y="%d"/><a:ext cx="%d" cy="%d"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
            '<p:txBody><a:bodyPr wrap="square" anchor="%s"><a:normAutofit/></a:bodyPr>'
            '<a:lstStyle/>%s</p:txBody></p:sp>'
            % (x, y, w, h, anchor, ''.join(body)))


def rect(x, y, w, h, color, alpha=None):
    fill = ('<a:solidFill><a:srgbClr val="%s">%s</a:srgbClr></a:solidFill>'
            % (color, '<a:alpha val="%d"/>' % alpha if alpha else ''))
    return ('<p:sp><p:nvSpPr><p:cNvPr id="__ID__" name="rc__ID__"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            '<p:spPr><a:xfrm><a:off x="%d" y="%d"/><a:ext cx="%d" cy="%d"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>%s<a:ln><a:noFill/></a:ln></p:spPr>'
            '<p:txBody><a:bodyPr/><a:lstStyle/><a:p/></p:txBody></p:sp>'
            % (x, y, w, h, fill))


def pic(x, y, w, h, rid):
    return ('<p:pic><p:nvPicPr><p:cNvPr id="__ID__" name="pic__ID__"/><p:cNvPicPr/>'
            '<p:nvPr/></p:nvPicPr>'
            '<p:blipFill><a:blip r:embed="%s"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
            '<p:spPr><a:xfrm><a:off x="%d" y="%d"/><a:ext cx="%d" cy="%d"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>'
            % (rid, x, y, w, h))


def slide_xml(shapes):
    out, idx = [], 2
    for shape in shapes:
        out.append(shape.replace('__ID__', str(idx)))
        idx += 1
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/>'
        '<p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>' + ''.join(out) +
        '</p:spTree></p:cSld><p:clrMapOvr><a:overrideClrMapping bg1="lt1" tx1="dk1" bg2="lt2" '
        'tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" '
        'accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/></p:clrMapOvr>'
        '</p:sld>')


# ---------------------------------------------------------------- 슬라이드 내용
M = 640000            # 좌우 여백
TITLE_Y = 420000
BODY_Y = 1500000


def title_bar(title, kicker=None):
    shapes = [rect(0, 0, W, 170000, ACCENT2)]
    if kicker:
        shapes.append(tx(M, TITLE_Y - 230000, W - 2 * M, 300000,
                         [(kicker, 12, False, MUTED, 0, False)]))
    shapes.append(tx(M, TITLE_Y, W - 2 * M, 700000, [(title, 30, True, INK, 0, False)]))
    return shapes


def bullets(items, y=BODY_Y, w=None, x=M, size=17):
    paras = []
    for item in items:
        if isinstance(item, tuple):
            text, level = item
        else:
            text, level = item, 0
        if text == '':
            paras.append(('', size, False, INK, 0, False))
        else:
            bold = text.startswith('**')
            clean = text.replace('**', '')
            color = ACCENT if clean.startswith('→') else INK
            paras.append((clean, size - 2 * level, bold, color, level, True))
    return tx(x, y, (w or (W - 2 * M)), H - y - 500000, paras)


def footer(text):
    return tx(M, H - 560000, W - 2 * M, 380000, [(text, 10, False, MUTED, 0, False)])


def build():
    """양식 섹션 순서: 표지 / 1 프로젝트 개요 / 2 수행과정 / 3 수행결과(동영상 URL) /
    4 예상효과 / 5 그 외 / 6 참고자료. 내용이 많은 섹션은 장을 나누되 순서는 지킨다.
    """
    slides = []

    def add(shapes, images=()):
        slides.append((shapes, list(images)))

    # ---------------- 표지
    add([rect(0, 0, W, H, 'F7FAFC'),
         rect(0, 0, 150000, H, ACCENT2),
         tx(M, 1750000, W - 2 * M, 1700000,
            [('LiDAR Localization Confidence 기반', 26, False, INK, 0, False),
             ('MPC 속도 조절의 실차 검증', 36, True, INK, 0, False),
             ('— 지표가 관문을 통과하지 못한 이유', 20, False, ACCENT, 0, False)]),
         tx(M, 4200000, W - 2 * M, 1400000,
            [('팀명 / 작품명 — TODO', 14, False, MUTED, 0, False),
             ('팀원 / 지도교수 / 멘토 — TODO', 14, False, MUTED, 0, False),
             ('F1TENTH · Jetson Nano · ROS Melodic · 2026-2학기', 14, False, MUTED, 0, False)])])

    # ---------------- 1. 프로젝트 개요
    add(title_bar('연구 질문과 목표', '1. 프로젝트 개요') + [
        bullets([
            '**LiDAR localization은 환경에 따라 추정 품질이 달라진다',
            ('특징이 적은 직선 복도에서 정합 품질이 떨어진다', 1),
            '**그런데 MPC는 그 추정값을 참값처럼 쓴다 → 위험 구간에서도 같은 속도',
            '',
            '**질문: 품질을 Confidence로 바꿔 속도를 줄이면(P), 평균 속도를 맞춘 고정 감속(B1)보다 안전한가?',
            ('핵심은 "느려서 안전"이 아니라 "언제 느려지는가"다', 1),
            '',
            '**목표: 제어 실험 앞에 관문을 두고, 지표가 열화에 반응하는지 먼저 검증한다',
            ('조건 B0(표준) / B1(고정 감속) / P(Confidence 기반), 레벨 L0(정상) / L2(강한 열화)', 1),
        ]),
        footer('Confidence는 실제 오차가 아니라 제어용 지표다. 위치 참값(GT)이 없어 주장은 "통제된 열화에 일관되게 반응한다"까지로 제한한다.')])

    add(title_bar('시스템 구성', '1. 프로젝트 개요') + [
        footer('열화는 /scan_loc에만 들어간다. 안전망과 분석 기준은 열화 없는 /scan_raw를 쓴다. 조건 간 차이는 v_ref_node의 목표 속도 하나뿐이다.')],
        [('fig01_system.png', 1180000, 1430000, 9830000, 4400000)])

    # ---------------- 2. 수행과정
    add(title_bar('코스와 열화 설계', '2. 수행과정') + [
        footer('구간 판정과 정지는 AMCL이 아니라 VESC 주행 거리로 한다. masking이 판정 입력을 바꾸는 순환을 피하기 위해서다.')],
        [('fig02_course.png', 760000, 1600000, 10670000, 4180000)])

    add(title_bar('실험 방법 — 먼저 동결하고, 그다음 측정했다', '2. 수행과정') + [
        bullets([
            '**통제된 열화 재생: 차를 움직이지 않고 같은 bag을 레벨만 바꿔 재생',
            ('같은 주행 비교라 주행 변동이 빠지고, 반복 재생으로 난수 변동 크기를 잰다', 1),
            '',
            '**블록 6개(실차 bag) × L0/L2 × 반복 3회 = 36회, 전부 completed',
            '**L2: 정면 ±0.8 rad 제거 + 바깥 30% 무작위 = 1081빔 중 581빔(53.7%)',
            '',
            '**판정 기준 3조건을 결과 보기 전에 git 태그로 동결 (phase5-criteria-v1)',
            ('① 6/6 블록 방향 일치  ② HL 정확 CI가 0 제외  ③ ΔConfidence >= 0.1', 1),
            ('판정 전에 "결과와 상관없이 공식으로 받아들인다"고 정해 두었다', 1),
        ]),
        footer('데이터 한계 3종: gain 추정 · 출발 전 정지 규칙 위반 · 녹화 시작 위치 추정 (사후 보정 bag)')])

    add(title_bar('수행 일정', '2. 수행과정') + [
        bullets([
            '**10/28 ~ 10/29  개발 환경(Docker, ROS Melodic)과 시각화 구축',
            '**11/09  /scan_raw 분리와 재현 가능한 열화(M2 masking) 설계',
            '**11/13  복도 편도 trial 설계, Confidence·제어기·안전 지표 구현',
            '**11/19  복도 재매핑과 직선 코스 확정, 재생·분석 도구',
            '**11/20  판정 기준 동결(git 태그) → 실차 bag 6개 기록, 선형 MPC·비상 정지 구현',
            '**11/22  사후 보정 → Phase 5 판정 NO-GO → 판정 검증(6항목)',
            '**11/23  원인 분석(열화 분해 36회 추가 재생), v2 미진행 결정, MPC B0 실차 검증',
            '**11/25 ~ 11/26  Jetson 환경 정리, 결과 문서·그림·표, 보고서와 발표',
        ], size=16),
        footer('커밋 날짜 기준(git log). 실차 세션은 trial 기록으로 보강했다. 자세한 것은 docs/final/project_record.md')])

    # ---------------- 3. 수행결과
    add(title_bar('결과 ①: Phase 5 판정 = NO-GO', '3. 수행결과') + [
        tx(M, 5750000, W - 2 * M, 600000,
           [('세 조건 모두 불통과. 주 지표(sigma_along)는 방향이 오히려 반대였다 — 6블록 중 4블록에서 L2의 공분산이 더 작았다.',
             15, True, ACCENT, 0, False)]),
        footer('반복 재생 변동(0.0137)이 블록별 차이의 최대 크기(0.0244)와 같은 규모다 → 신호가 잡음에 묻힌다.')],
        [('fig03_phase5.png', 900000, 1380000, 10390000, 4200000)])

    add(title_bar('결과 ②: 먼저 "버그인가"를 가렸다', '3. 수행결과') + [
        bullets([
            '**기준·지표·설정을 바꾸지 않고 6항목만 확인',
            '',
            '① 축 매핑 — 정상 (합성 공분산 투입 시험)',
            '② sigma_xy 정의 — 정상 (최대 고유값, trace 아님)',
            '③ masking 동작 — 정상 (지운 빔은 AMCL 우도 계산에서 완전히 제외)',
            '④ 열화 강도 — **AMCL이 쓰는 유효 빔 약 57 → 27개 (52% 감소)',
            '⑤ 파티클 수 — L0 506.1 / L2 506.7개, 퍼짐과 공분산이 1% 안에서 일치',
            '⑥ 재생 입력 — 정상',
            '',
            '→ 버그 없음. 열화는 충분했고 sigma_along이 반응하지 않았다',
        ]),
        footer('공분산 수축은 파티클 분포에서 실재한다. 다만 그 수축이 유의한지는 이 단계에서 답하지 않는다.')])

    add(title_bar('결과 ③: 원인 분석 — 열화를 성분으로 쪼개 다시 재생', '3. 수행결과') + [
        tx(M, 5700000, W - 2 * M, 700000,
           [('좌우·방향 열화는 정면 cone 제거에서만 나온다. 무작위 드롭은 빔을 더 많이 지워도 효과가 0에 가깝다.',
             15, True, OK, 0, False)]),
        footer('탐색적 분석이다. Phase 5 판정과 동결 파일을 바꾸지 않았고, 판정 기준을 분석 전에 따로 고정해 커밋한 뒤 돌렸다.')],
        [('fig04_cause.png', 760000, 1330000, 10670000, 4280000)])

    add(title_bar('결과 ④: 왜 앞뒤 성분은 반응하지 않았나', '3. 수행결과') + [
        bullets([
            '**정면 빔: 멀리 있는 벽을 얕은 각도로 맞는다',
            ('→ 방향(yaw)과 좌우 위치에 가장 큰 지렛대. 지우면 둘 다 나빠진다', 1),
            '**복도 방향(앞뒤): 평평한 벽 어디에서도 정보가 나오지 않는다',
            ('→ 앞뒤로 움직여도 scan이 거의 같다. 53.7%를 지워도 변화가 없다', 1),
            '**측면 빔: 같은 벽을 여러 빔이 중복해서 본다',
            ('→ 30% 무작위로 줄여도 정보가 거의 줄지 않는다', 1),
            '',
            '**원인은 계산 오류가 아니라 주 지표와 코스 기하의 불일치다',
            ('열화 구간을 특징 없는 곳에 둔 것은 설계상 옳았지만,', 1),
            ('같은 이유로 그 구간에는 복도 방향 정보가 애초에 없다', 1),
        ]),
        footer('교훈: 지표는 코스에서 어떤 방향 정보가 열화되는지 먼저 확인한 뒤 고른다.')])

    add(title_bar('결과 ⑤: 그러면 지표를 바꾸면 되지 않나? (아니다)', '3. 수행결과') + [
        tx(M, 5700000, W - 2 * M, 700000,
           [('세 단계 모두 기준에 못 미친다. 새 기준 동결 + 새 실차 데이터 비용을 들여도 같은 관문에서 다시 걸린다.',
             15, True, ACCENT, 0, False)]),
        footer('게다가 secondary 신호를 결과를 보고 primary로 올리면 선택 편향이다. 쓰려면 새 태그로 다시 동결하고 새 데이터로 확인해야 한다.')],
        [('fig05_feasibility.png', 900000, 1330000, 10390000, 4280000)])

    add(title_bar('결과 ⑥: MPC B0 실차 검증 (연구 결론과 무관)', '3. 수행결과') + [
        tx(M, 5700000, W - 2 * M, 700000,
           [('통과 기준 1~5 모두 충족: 3/3 완주 · 정지 구간 안 정지 · 주행 중 QP 실패 0회 · 조향 포화 0 · p99 3.2~3.4 ms',
             15, True, OK, 0, False)]),
        footer('연구는 Phase 5 NO-GO로 끝났다. 이 절은 "구현한 MPC가 실차에서 한 번 돈다"까지만 본 1회 세션 기록이다.')],
        [('fig06_b0_drive.png', 760000, 1330000, 10670000, 4280000)])

    add(title_bar('결과 ⑦: 안전 설계 — 전방 비상 정지', '3. 수행결과') + [
        tx(M, 5700000, W - 2 * M, 700000,
           [('입력은 열화 없는 /scan_raw. 사람이 앞에 서면 래치되고 스스로 풀리지 않는다 (해제는 사람만).',
             15, True, OK, 0, False)]),
        footer('d_min(270° 최소 거리)은 복도 측면 벽 때문에 항상 작아 비상 정지 기준으로 쓸 수 없었다 → 전방 구역 전용 노드를 따로 만들었다.')],
        [('fig07_estop.png', 900000, 1330000, 10390000, 4280000)])

    # 동영상 URL (양식 요구 항목)
    add(title_bar('동영상', '3. 수행결과') + [
        rect(M, 1500000, W - 2 * M, 1050000, 'F7FAFC'),
        tx(M + 200000, 1620000, W - 2 * M - 400000, 900000,
           [('① MPC B0 실차 주행 (bag 재생 화면)', 15, True, INK, 0, False),
            ('URL: TODO', 13, False, ACCENT, 0, False)]),
        rect(M, 2700000, W - 2 * M, 1050000, 'F7FAFC'),
        tx(M + 200000, 2820000, W - 2 * M - 400000, 900000,
           [('② L0 vs L2 비교 (같은 bag, masking 레벨만 다르게 재생)', 15, True, INK, 0, False),
            ('URL: TODO', 13, False, ACCENT, 0, False)]),
        rect(M, 3900000, W - 2 * M, 1050000, 'F7FAFC'),
        tx(M + 200000, 4020000, W - 2 * M - 400000, 900000,
           [('③ 전방 비상 정지 시연 (204 회차)', 15, True, INK, 0, False),
            ('URL: TODO', 13, False, ACCENT, 0, False)]),
        tx(M, 5150000, W - 2 * M, 700000,
           [('촬영·편집 절차와 자막은 docs/final/video_guide.md에 있다. ②는 bag 재생 화면이므로 "실차 주행 영상"으로 소개하지 않는다.',
             13, False, MUTED, 0, False)]),
        footer('영상 ①·③에는 "연구 결론과 무관 — 구현 검증" 자막을, ②에는 사후 보정 데이터 한계 3종을 자막으로 넣는다.')])

    # ---------------- 4. 예상효과
    add(title_bar('예상효과 — 미래자동차 분야와의 연계', '4. 예상효과') + [
        bullets([
            '**① 안전 관문(gate) 설계 방법론',
            ('요구사항 → 사전 합격 기준 동결 → 측정 → 판정. 실패해도 "어디서 왜"를 말할 수 있다', 1),
            '**② 측위 신뢰도를 제어에 연동하는 구조',
            ('진단 지표 → 정규화 신뢰도 → 목표 속도를 별도 노드로 분리. 바꿀 때 영향 범위가 좁다', 1),
            '**③ 설계 전에 "규모 계산"을 하라는 결과',
            ('저속·짧은 예측에서는 공분산 변화가 제어량으로 거의 전달되지 않는다(저속 물류·주차 보조)', 1),
            '**④ 열화 주입 + 재생 평가 틀',
            ('주행 변동을 빼고 같은 데이터로 성분 분해까지 가능 → 재현 가능한 회귀 시험', 1),
            '**⑤ 안전망 분리 원칙',
            ('비상 정지 입력을 열화되지 않는 원본 센서로 고정 — 시험 조건이 안전 기능을 약화시키지 않는다', 1),
        ], size=16),
        footer('자세한 것은 결과 보고서 6절.')])

    add(title_bar('향후 경진대회·학술대회 연계 계획(안)', '4. 예상효과') + [
        bullets([
            '**경진대회',
            ('F1TENTH 자율주행 경주 — 이미 구현한 실차 MPC 스택과 안전망 (속도 상한 확대 필요)', 1),
            ('국내 대학생 자율주행 경진대회 — 측위 신뢰도 연동 감속 아이디어', 1),
            ('교내·사업단 성과 전시 — 보고서·발표·영상 (바로 가능)', 1),
            '',
            '**학술대회·논문',
            ('국내 학술대회 포스터/구두 — 사전 동결 기준으로 지표 반응성을 검증한 음성 결과와 원인 분석', 1),
            ('워크숍·기술 보고 — 열화 주입 + 재생 평가 틀, 규모 계산 방법', 1),
            '',
            '**먼저 해결할 것: 속도 상한(0.66 m/s), 조향 중립값·정렬, 지표 재설계(새 동결+새 데이터), 코스',
        ], size=16),
        footer('대회·학회 일정과 참가 요건은 아직 확인하지 않았다(TODO). 확인 전에는 "참가 예정"이 아니라 "검토 대상"으로 읽는다.')])

    # ---------------- 5. 그 외
    add(title_bar('그 외 — 한계', '5. 그 외') + [
        bullets([
            '**사후 보정 데이터 — gain 추정 · 출발 전 정지 규칙 위반 · 녹화 시작 위치 추정',
            '**위치 참값(GT)이 없다 — 대용 기준도 같은 라이다·같은 맵을 쓴다',
            ('앞뒤 기준의 공통 편향(약 7 cm)이 측정된 오차와 같은 규모 → 조건 사이 비교로만 썼다', 1),
            '**합성 열화 두 가지(각도 제거·무작위 드롭), 강도는 L2 하나뿐',
            '**코스 한 곳, 차량 한 대, 속도 상한 0.66 m/s, 블록 6개',
            '**앞바퀴 정렬이 틀어져 있고 고치지 않았다 (B0 횡오차에 영향)',
            '**제어 실험(P vs B1)을 하지 않았다 — 원래 질문에는 답하지 않는다',
        ]),
        footer('원인 분석과 보조 신호 결과는 탐색적이다. 검정 결과처럼 쓰지 않는다.')])

    add(title_bar('그 외 — AI 활용과 팀의 판단', '5. 그 외') + [
        bullets([
            '**개발과 분석 전반에 Claude(Claude Code)를 코드 작성·데이터 분석·문서 작성 보조로 사용',
            '',
            '**팀이 직접 한 것',
            ('실험 설계 결정(코스, 열화 강도, 조건 구성)', 1),
            ('판정 기준 결정과 동결 — 결과를 보기 전에 정하고 git 태그로 고정', 1),
            ('실차 조작 — 주행, 비상 정지 시험, 거리 측정', 1),
            '',
            '**판단이 갈린 사례: B0 기준 2의 "QP 실패 96건"',
            ('원자료(모드·solver_status·반복·시각)를 직접 확인한 뒤 집계 오류로 팀이 판단', 1),
            ('기준 문구는 바꾸지 않고 도구만 고쳤고, 원자료 숫자는 그대로 표기', 1),
        ], size=16),
        footer('결론: 기준을 먼저 동결하고 그대로 판정했다. "결과가 안 나왔다"가 아니라 "왜 나올 수 없었는가"를 숫자로 보였다.')])

    # ---------------- 6. 참고자료
    add(title_bar('참고자료', '6. 참고자료') + [
        bullets([
            '**문헌 (본문에서 실제로 쓰는 것만 남긴다)',
            ('[1] M. O\'Kelly et al., "F1TENTH: An Open-source Evaluation Environment for Autonomous Racing," arXiv:1901.07720, 2019', 1),
            ('[2] W. Hess et al., "Real-time loop closure in 2D LIDAR SLAM," IEEE ICRA, 2016', 1),
            ('[3] F. Borrelli, A. Bemporad, M. Morari, Predictive Control for Linear and Hybrid Systems, Cambridge, 2017', 1),
            ('[4] J. Kong et al., "Kinematic and dynamic vehicle model-based MPC," IEEE IV, 2015', 1),
            ('[5] L. Hewing et al., "Learning-based MPC: Toward safe learning in control," Annu. Rev. Control, 2020', 1),
            '',
            '**사용 소프트웨어: ROS Melodic(amcl, urg_node, vesc_driver), OSQP 0.6.3, F1TENTH f1tenth_system',
            '**산출물: 결과 문서(phase5_result, phase5_cause_analysis, mpc_b0_result), 그림 8종·표 8종, 저장소 f1tenth_ws',
        ], size=14),
        footer('관련 연구 인용은 실제로 읽고 확인한 것만 넣는다(일부 TODO). 우리가 수정한 외부 코드 범위는 jetson/patches/에 패치로 남겼다.')])

    return slides


# ---------------------------------------------------------------- pptx 쓰기
REL_NS = 'http://schemas.openxmlformats.org/package/2006/relationships'
PML = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'


def theme_xml():
    def scheme():
        names = [('dk1', '000000'), ('lt1', 'FFFFFF'), ('dk2', '1A202C'), ('lt2', 'F7FAFC'),
                 ('accent1', '2B6CB0'), ('accent2', 'C53030'), ('accent3', '2F855A'),
                 ('accent4', 'DD6B20'), ('accent5', '6B46C1'), ('accent6', '718096'),
                 ('hlink', '2B6CB0'), ('folHlink', '6B46C1')]
        out = []
        for name, color in names:
            if name in ('dk1', 'lt1'):
                out.append('<a:%s><a:sysClr val="%s" lastClr="%s"/></a:%s>'
                           % (name, 'windowText' if name == 'dk1' else 'window', color, name))
            else:
                out.append('<a:%s><a:srgbClr val="%s"/></a:%s>' % (name, color, name))
        return ''.join(out)

    fill = ('<a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
            '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
            '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>')
    line = ('<a:lnStyleLst>'
            '<a:ln w="6350"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>'
            '<a:ln w="12700"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>'
            '<a:ln w="19050"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>'
            '</a:lnStyleLst>')
    effect = ('<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle>'
              '<a:effectStyle><a:effectLst/></a:effectStyle>'
              '<a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>')
    bg = ('<a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
          '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
          '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst>')
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="conf">'
            '<a:themeElements><a:clrScheme name="conf">' + scheme() + '</a:clrScheme>'
            '<a:fontScheme name="conf">'
            '<a:majorFont><a:latin typeface="%s"/><a:ea typeface="%s"/><a:cs typeface=""/></a:majorFont>'
            '<a:minorFont><a:latin typeface="%s"/><a:ea typeface="%s"/><a:cs typeface=""/></a:minorFont>'
            '</a:fontScheme>'
            '<a:fmtScheme name="conf">' % (FONT_LT, FONT_EA, FONT_LT, FONT_EA) +
            fill + line + effect + bg +
            '</a:fmtScheme></a:themeElements><a:objectDefaults/><a:extraClrSchemeLst/></a:theme>')


MASTER = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
          'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
          '<p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill>'
          '<a:effectLst/></p:bgPr></p:bg>'
          '<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
          '<p:grpSpPr/></p:spTree></p:cSld>'
          '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" '
          'accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" '
          'folHlink="folHlink"/>'
          '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>'
          '</p:sldMaster>')

LAYOUT = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
          'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
          'type="blank" preserve="1">'
          '<p:cSld name="빈 화면"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/>'
          '<p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/></p:spTree></p:cSld>'
          '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>')


def write(slides):
    n = len(slides)
    media = {}
    for _, images in slides:
        for name, _, _, _, _ in images:
            media.setdefault(name, 'image%d.png' % (len(media) + 1))

    ct = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Default Extension="png" ContentType="image/png"/>'
          '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
          '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>'
          '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>'
          '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>'
          '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
          '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>']
    for i in range(1, n + 1):
        ct.append('<Override PartName="/ppt/slides/slide%d.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>' % i)
    ct.append('</Types>')

    root_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Relationships xmlns="%s">'
                 '<Relationship Id="rId1" Type="%s/officeDocument" Target="ppt/presentation.xml"/>'
                 '<Relationship Id="rId2" Type="%s/metadata/core-properties" Target="docProps/core.xml"/>'
                 '<Relationship Id="rId3" Type="%s/extended-properties" Target="docProps/app.xml"/>'
                 '</Relationships>'
                 % (REL_NS, PML, 'http://schemas.openxmlformats.org/package/2006/relationships',
                    PML))

    pres_rels = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="%s">' % REL_NS,
                 '<Relationship Id="rId1" Type="%s/slideMaster" Target="slideMasters/slideMaster1.xml"/>' % PML]
    sld_ids = []
    for i in range(1, n + 1):
        rid = 'rId%d' % (i + 1)
        pres_rels.append('<Relationship Id="%s" Type="%s/slide" Target="slides/slide%d.xml"/>'
                         % (rid, PML, i))
        sld_ids.append('<p:sldId id="%d" r:id="%s"/>' % (255 + i, rid))
    pres_rels.append('<Relationship Id="rId%d" Type="%s/theme" Target="theme/theme1.xml"/>'
                     % (n + 2, PML))
    pres_rels.append('</Relationships>')

    presentation = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                    '<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
                    'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
                    'saveSubsetFonts="1">'
                    '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
                    '<p:sldIdLst>' + ''.join(sld_ids) + '</p:sldIdLst>'
                    '<p:sldSz cx="%d" cy="%d"/><p:notesSz cx="%d" cy="%d"/></p:presentation>'
                    % (W, H, H, W))

    with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.writestr('[Content_Types].xml', ''.join(ct))
        zf.writestr('_rels/.rels', root_rels)
        zf.writestr('docProps/core.xml',
                    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                    '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
                    'xmlns:dc="http://purl.org/dc/elements/1.1/">'
                    '<dc:title>LiDAR Localization Confidence 기반 MPC 속도 조절의 실차 검증</dc:title>'
                    '</cp:coreProperties>')
        zf.writestr('docProps/app.xml',
                    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                    '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
                    '<Slides>%d</Slides></Properties>' % n)
        zf.writestr('ppt/presentation.xml', presentation)
        zf.writestr('ppt/_rels/presentation.xml.rels', ''.join(pres_rels))
        zf.writestr('ppt/theme/theme1.xml', theme_xml())
        zf.writestr('ppt/slideMasters/slideMaster1.xml', MASTER)
        zf.writestr('ppt/slideMasters/_rels/slideMaster1.xml.rels',
                    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="%s">'
                    '<Relationship Id="rId1" Type="%s/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
                    '<Relationship Id="rId2" Type="%s/theme" Target="../theme/theme1.xml"/>'
                    '</Relationships>' % (REL_NS, PML, PML))
        zf.writestr('ppt/slideLayouts/slideLayout1.xml', LAYOUT)
        zf.writestr('ppt/slideLayouts/_rels/slideLayout1.xml.rels',
                    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="%s">'
                    '<Relationship Id="rId1" Type="%s/slideMaster" Target="../slideMasters/slideMaster1.xml"/>'
                    '</Relationships>' % (REL_NS, PML))
        for name, target in media.items():
            with open(os.path.join(FIG, name), 'rb') as stream:
                zf.writestr('ppt/media/' + target, stream.read())
        for i, (shapes, images) in enumerate(slides, start=1):
            rels = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="%s">' % REL_NS,
                    '<Relationship Id="rId1" Type="%s/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>' % PML]
            shapes = list(shapes)
            for j, (name, x, y, w, h) in enumerate(images, start=2):
                rels.append('<Relationship Id="rId%d" Type="%s/image" Target="../media/%s"/>'
                            % (j, PML, media[name]))
                shapes.append(pic(x, y, w, h, 'rId%d' % j))
            rels.append('</Relationships>')
            zf.writestr('ppt/slides/slide%d.xml' % i, slide_xml(shapes))
            zf.writestr('ppt/slides/_rels/slide%d.xml.rels' % i, ''.join(rels))
    print('wrote %s (%d slides)' % (OUT, n))


if __name__ == '__main__':
    write(build())

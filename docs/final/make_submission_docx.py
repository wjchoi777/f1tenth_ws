#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""제출용 결과 보고서를 만든다 — 학교 hwp 양식의 구조를 그대로 옮긴 docx.

    python3 docs/final/make_submission_docx.py

양식: docs/templates/결과보고서_팀명.hwp (hwp 5.0 OLE에서 본문 텍스트를 읽어 구조를 옮겼다.
LibreOffice에 hwp 필터가 없어 모양 자체를 변환하지는 못했다.)
결과: docs/final/결과보고서_F1x-It.docx

양식 구조: 표지(작품명 국/영문, 팀명, 제작기간, 작동 여부, 교과목 구분, 과제 유형,
지도교수 신청사항, 참가인원 표, 제출문·서명) + 본문(팀명·작품명 머리 표, 1~9 항목).
분량 기준은 5~8쪽이고, 양식 안내대로 본문 10 pt / 줄간격 160(= 16 pt 고정)으로 쓴다.
hwp의 160%는 글자 크기의 1.6배이므로 Word에서는 '고정 16 pt'가 같은 값이다.

숫자는 저장소 결과 문서에서만 가져왔다. 실차 사진 자리는 표시만 둔다.
"""
import glob
import os
import unicodedata

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
FIG = os.path.join(HERE, 'figures')
OUT = os.path.join(HERE, unicodedata.normalize('NFC', '결과보고서_F1x-It.docx'))

FONT = 'Malgun Gothic'
FONT_EA = '맑은 고딕'
BODY_PT = 10
SMALL_PT = 9
LINE_BODY = Pt(16)
LINE_BULLET = Pt(15)
LINE_TABLE = Pt(12)
LINE_TIGHT = Pt(15)
LINE_SUB = Pt(13)
LINE_BIG = 1.12
INK = RGBColor(0x1A, 0x1A, 0x1A)
GRAY = RGBColor(0x60, 0x60, 0x60)
BLUE = RGBColor(0x1F, 0x4E, 0x79)
RED = RGBColor(0xA6, 0x1B, 0x1B)

CHECK_ON = '☑'
CHECK_OFF = '☐'


def set_font(run, size=BODY_PT, bold=False, color=INK, italic=False):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    run.font.name = FONT
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = rPr.makeelement(qn('w:rFonts'), {})
        rPr.insert(0, rFonts)
    rFonts.set(qn('w:ascii'), FONT)
    rFonts.set(qn('w:hAnsi'), FONT)
    rFonts.set(qn('w:eastAsia'), FONT_EA)


def spacing(para, line=None, before=2, after=2):
    pf = para.paragraph_format
    pf.line_spacing = LINE_BODY if line is None else line
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)


def para(doc, text, size=BODY_PT, bold=False, color=INK, align=None, line=None,
         before=1, after=1, indent=0.0, italic=False):
    p = doc.add_paragraph()
    spacing(p, line, before, after)
    if align is not None:
        p.alignment = align
    if indent:
        p.paragraph_format.left_indent = Cm(indent)
    for chunk, is_bold in split_bold(text):
        r = p.add_run(chunk)
        set_font(r, size, bold or is_bold, color, italic)
    return p


def split_bold(text):
    """**굵게** 표시를 런으로 나눈다."""
    out = []
    for i, chunk in enumerate(text.split('**')):
        if chunk:
            out.append((chunk, i % 2 == 1))
    return out or [('', False)]


def bullet(doc, text, size=BODY_PT, indent=0.5, marker='· ', color=INK, line=LINE_BULLET):
    p = doc.add_paragraph()
    spacing(p, line, 0, 1)
    pf = p.paragraph_format
    pf.left_indent = Cm(indent + 0.4)
    pf.first_line_indent = Cm(-0.4)
    for chunk, is_bold in split_bold(marker + text):
        r = p.add_run(chunk)
        set_font(r, size, is_bold, color)
    return p


def heading(doc, text, size=12):
    p = doc.add_paragraph()
    spacing(p, LINE_TIGHT, 6, 1)
    r = p.add_run(text)
    set_font(r, size, True, BLUE)
    return p


def sub(doc, text, size=10.5):
    p = doc.add_paragraph()
    spacing(p, LINE_SUB, 4, 1)
    r = p.add_run(text)
    set_font(r, size, True, INK)
    return p


def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    el = tcPr.makeelement(qn('w:shd'), {qn('w:val'): 'clear', qn('w:color'): 'auto',
                                        qn('w:fill'): hexcolor})
    tcPr.append(el)


def table(doc, rows, widths=None, size=SMALL_PT, header=True, line=LINE_TABLE):
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for r_i, row in enumerate(rows):
        for c_i, text in enumerate(row):
            cell = t.cell(r_i, c_i)
            if widths:
                cell.width = Cm(widths[c_i])
            p = cell.paragraphs[0]
            spacing(p, line, 1, 1)
            for chunk, is_bold in split_bold(str(text)):
                r = p.add_run(chunk)
                set_font(r, size, is_bold or (header and r_i == 0), INK)
            if header and r_i == 0:
                shade(cell, 'DCE6F1')
    return t


def figure(doc, name, cap, width_cm=12.5):
    p = doc.add_paragraph()
    spacing(p, 1.0, 2, 0)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(os.path.join(FIG, name + '.png'), width=Cm(width_cm))
    c = doc.add_paragraph()
    spacing(c, Pt(10.5), 1, 2)
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = c.add_run(cap)
    set_font(r, SMALL_PT, False, GRAY)
    return p


def photo_slot(doc, label, note):
    rows = [[label], [note]]
    t = doc.add_table(rows=2, cols=1)
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, text in enumerate([label, note]):
        cell = t.cell(i, 0)
        cell.width = Cm(14.0)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        spacing(p, Pt(12), 6 if i == 0 else 1, 6 if i else 1)
        r = p.add_run(text)
        set_font(r, SMALL_PT, i == 0, BLUE if i == 0 else GRAY)
    shade(t.cell(0, 0), 'F2F2F2')
    shade(t.cell(1, 0), 'F2F2F2')
    return t


def page_break(doc):
    p = doc.add_paragraph()
    p.add_run().add_break(WD_BREAK.PAGE)
    return p


TITLE_KO = 'LiDAR 기반 Localization Confidence-Aware MPC를 이용한 F1TENTH 적응형 주행제어'
TITLE_EN = ('Confidence-Aware Model Predictive Control for Adaptive F1TENTH Driving '
            'Using LiDAR-Based Localization')
TEAM = 'F1x-It (픽스잇)'


def setup(doc):
    sec = doc.sections[0]
    sec.top_margin = Cm(1.6)
    sec.bottom_margin = Cm(1.6)
    sec.left_margin = Cm(1.8)
    sec.right_margin = Cm(1.8)
    style = doc.styles['Normal']
    style.font.name = FONT
    style.font.size = Pt(BODY_PT)
    style.element.rPr.rFonts.set(qn('w:eastAsia'), FONT_EA)


def cover(doc):
    para(doc, '융합프로젝트 교과목', size=13, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER,
         before=0, after=2, line=LINE_BIG)
    para(doc, '프로젝트 결과보고서', size=22, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER,
         before=2, after=6, line=LINE_BIG)

    rows = [
        ['작품(과제)명\n(Project Name)', '국문명', TITLE_KO],
        ['', '영문명', TITLE_EN],
        ['팀명(Team Name)', '국문명', 'F1x-It (픽스잇)'],
        ['', '영문명', 'F1x-It'],
        ['작품제작기간', '', '2026-2학기'],
        ['작품작동 여부', '', '%s 작동   %s 비작동   %s 기타' % (CHECK_ON, CHECK_OFF, CHECK_OFF)],
        ['교과목 구분', '',
         '%s 알파프로젝트(다학년 연구프로젝트)   %s 캡스톤 디자인   %s 기타 (        )   → 확인 필요'
         % (CHECK_OFF, CHECK_OFF, CHECK_OFF)],
        ['과제 유형', '',
         '%s 산업체연계과제   %s 교수제시과제   %s 학생자유과제   → 확인 필요'
         % (CHECK_OFF, CHECK_OFF, CHECK_OFF)],
    ]
    t = table(doc, rows, widths=[3.82, 1.91, 11.67], size=9, header=False)
    t.cell(0, 0).merge(t.cell(1, 0))
    t.cell(2, 0).merge(t.cell(3, 0))
    for r in (4, 5, 6, 7):
        t.cell(r, 1).merge(t.cell(r, 2))
    for r in range(8):
        shade(t.cell(r, 0), 'DCE6F1')

    para(doc, '신 청 사 항 (지도교수)', size=10.5, bold=True, before=6, after=1)
    table(doc, [['소 속', '성 명', 'E-mail', '연락처'],
                ['TODO', 'TODO', 'TODO', 'TODO']],
          widths=[4.88, 3.18, 5.73, 3.61], size=9.5)

    para(doc, '참 가 인 원 (학생)', size=10.5, bold=True, before=6, after=1)
    table(doc, [
        ['No.', '성명', '소속학과', '학번', '휴대전화', 'E-mail', '역할'],
        ['1', '최원준', '스마트모빌리티공학과', '12234004', 'TODO', 'TODO', '팀장'],
        ['2', '박성빈', '조선해양공학과', '12240565', 'TODO', 'TODO', '팀원'],
        ['3', '민채원', '컴퓨터공학과', '12243885', 'TODO', 'TODO', '팀원'],
    ], widths=[1.06, 1.91, 3.82, 2.33, 2.55, 2.55, 3.18], size=9)

    para(doc, '미래자동차 혁신융합대학 사업단에서 주관하는 융합프로젝트 교과목 예산 지원과 관련하여 '
              '<프로젝트 결과보고서>를 작성하여 다음과 같이 제출합니다.', size=10.5, before=4, after=3)
    para(doc, '2026년        월        일', size=11, align=WD_ALIGN_PARAGRAPH.CENTER,
         before=4, after=4)
    para(doc, '팀장명 :  최   원   준            (서명/인)', size=11,
         align=WD_ALIGN_PARAGRAPH.RIGHT, before=2, after=6)
    para(doc, '미래자동차 혁신융합대학 사업단장 귀하', size=12, bold=True,
         align=WD_ALIGN_PARAGRAPH.CENTER, before=3, after=5, line=LINE_BIG)
    for note in ['※ 프로젝트 결과보고서를 과제별로 1건씩 작성 요망',
                 '※ 팀원 중 팀장을 선정하고 각자 담당 역할을 역할 칸에 작성',
                 '※ 붙임. 프로젝트 결과 보고서 1부. (5 ~ 8page 이내로 작성 요망)']:
        para(doc, note, size=9, color=GRAY, before=0, after=0, line=1.1)


def body(doc):
    page_break(doc)
    para(doc, '프로젝트 결과 보고서', size=16, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER,
         before=0, after=6, line=LINE_BIG)
    table(doc, [['팀 명', TEAM, '작품(과제)명', TITLE_KO]],
          widths=[1.91, 3.61, 2.76, 9.12], size=9.5, header=False)

    heading(doc, '1. 개발동기 및 목적, 필요성')
    para(doc, 'LiDAR 기반 localization은 주변 기하에 따라 추정 품질이 달라진다. **긴 직선 복도나 대칭 벽면처럼 '
              '구조적 특징이 빈약한 구간에서는 정합 품질이 떨어진다.** 그런데 모델 예측 제어기(MPC)는 '
              'localization이 주는 상태 추정값을 **참값처럼** 써서, 위험 구간에서도 평소와 같은 속도로 달린다.')
    para(doc, '연구 질문 — **localization 품질을 지표(Confidence)로 바꿔 속도를 줄이는 방식(P)이, 평균 속도를 맞춘 '
              '고정 감속(B1)보다 안전한가?** 핵심은 "느려서 안전하다"가 아니라 같은 평균 속도에서 **"언제 '
              '느려지는가"가 안전성을 바꾸는지**를 보는 것이다.', color=BLUE)
    bullet(doc, '측위 진단 정보를 하위 제어가 즉시 받아 쓰는 구조는 센서 이상 환경에서 실패율을 낮출 수 있다. '
                '다만 그 구조가 효과를 내려면 **지표가 먼저 품질 저하에 반응**해야 하고, 이 전제를 검증하지 않고 '
                '제어 비교부터 하면 효과가 없을 때 **왜 없는지** 말할 수 없다. 그래서 제어 실험 '
                '**앞에 관문(Phase 5)** 을 두었다.')
    bullet(doc, '설계 원칙 — ① 인위적 열화는 localization 입력 scan에만 넣는다 ② 판정 기준과 열화 강도는 결과를 '
                '보기 전에 동결한다 ③ 위치 참값(GT)이 없으므로 주장은 "통제된 열화에 일관되게 반응한다"까지로 '
                '제한한다.')
    para(doc, '**제어 실험(P vs B1)은 진행하지 않았다.** 관문에서 지표가 사전 동결 기준을 통과하지 못했기 때문이다. '
              '이 보고서는 시스템 구현, 판정(NO-GO), 판정 검증, 원인 분석, 실현 가능성, 그리고 연구 결론과 무관한 '
              'MPC 실차 검증을 보고한다. **"결과가 안 나왔다"가 아니라 "왜 이 설정에서는 나올 수 없었는가"까지 '
              '숫자로 보이는 것**이 이 과제의 기여다.', color=RED)

    heading(doc, '2. 과제 해결 방안 및 과정')
    sub(doc, '2.1 실험 방법 — 통제된 열화 재생(replay)과 기준 동결')
    para(doc, '차를 다시 달리게 하지 않고 같은 bag을 masking 레벨만 바꿔 재생하며 AMCL을 새로 돌린다. 같은 주행의 '
              '비교라 주행 변동이 빠지고, 반복 재생으로 **AMCL 난수 변동의 크기 자체**를 잴 수 있다.')
    table(doc, [
        ['항목', '값'],
        ['블록 / 레벨 / 반복', '실차 bag 6개(2026-11-20) × L0·L2 × 3회 = **36회, 전부 completed**'],
        ['L2 열화', '정면 ±0.8 rad 제거(367빔) + 바깥 714빔의 30% 무작위 드롭(214빔) = 1081빔 중 **581빔(53.7%)**. '
                    '지운 빔에 inf를 넣어 AMCL 우도 계산에서 제외(seed 42)'],
        ['주 지표 / 동결 기준', 'sigma_along = AMCL 위치 공분산의 **복도 방향** 표준편차(열화 구간 평균). '
                            '① 방향 일치 6/6 ② primary 차이의 Hodges–Lehmann 정확 CI가 0 제외 ③ ΔConfidence '
                            'HL ≥ 0.1 (git 태그 phase5-criteria-v1, 2026-11-20)'],
    ], widths=[3.18, 14.22])
    para(doc, '기준 ③의 0.1은 "평균 속도 허용 오차보다 작은 감속은 두 조건을 구분하지 못한다"에서 나온 값이고, '
              '**결과를 보기 전에** 근거까지 파일 주석에 적어 동결했다. **데이터의 한계 3종(아래 모든 숫자에 붙는다)** '
              '— 11/20 bag은 speed_to_erpm_gain 설정이 2000(실제 약 7630)이어서 오도메트리가 3.81배 부풀었고, 원본은 '
              '그대로 두고 ERPM·서보 명령에서 궤적을 다시 적분한 **보정 bag**으로 재생했다. 그래서 gain은 추정값, '
              '출발 전 1초 정지 규칙 위반, 녹화 시작 위치는 추정이다.', size=10.5)

    sub(doc, '2.2 결과 — Phase 5 판정 = NO-GO')
    table(doc, [
        ['#', '조건', '기준', '결과', '통과'],
        ['1', '방향 일치', '6 / 6', '**2 / 6**', '미달'],
        ['2', 'primary CI', 'CI가 0 제외', 'HL **−0.0092**, CI [−0.0244, +0.0040]', '미달'],
        ['3', 'dynamic range', '≥ 0.1', 'HL **−0.032**', '미달'],
    ], widths=[0.90, 2.94, 2.94, 9.04, 1.58])
    para(doc, '세 조건 모두 불통과이고 **주 지표는 방향이 오히려 반대**였다 — 6블록 중 4블록에서 L2의 공분산이 더 '
              '작게(= 더 자신 있게) 나왔다. 반복 재생 변동(0.0137)이 블록별 차이의 최대 크기(0.0244)와 같은 규모여서 '
              '**신호가 잡음에 묻힌다.** 이 복도에서는 sigma_xy ≈ sigma_along이라 Confidence가 주 지표의 무반응을 '
              '그대로 물려받았다. 판정 규칙에 따라 **제어 실험으로 넘어가지 않고 종료**했다.')
    figure(doc, 'fig03_phase5',
           '그림 1. Phase 5 판정. (a) 블록별 sigma_along (b) HL 추정과 정확 CI(96.9%) (c) 동결한 세 조건. '
           '사후 보정 데이터의 한계 3종이 모든 숫자에 붙는다.', 10.0)

    sub(doc, '2.3 판정 검증 — 계산 오류가 아니다')
    para(doc, '"정보를 뺏었는데 확신이 커졌다"는 결과는 버그를 의심하게 한다. **기준·지표·설정을 하나도 바꾸지 않고** '
              '6항목만 확인했다.')
    table(doc, [
        ['#', '점검', '결과'],
        ['1', '축 매핑', '정상 — 합성 공분산 투입 시험에서 along/cross가 올바르게 갈린다'],
        ['2', 'sigma_xy 정의', '정상 — trace가 아니라 2×2 최대 고유값의 제곱근'],
        ['3', 'masking 동작', '정상 — inf를 넣은 빔은 AMCL likelihood_field가 건너뛴다(upstream 코드 확인)'],
        ['4', '열화 강도', '약하지 않았다 — AMCL이 쓰는 유효 빔 약 **57 → 약 27개(52% 감소)**'],
        ['5', '파티클 수', '설명이 아니다 — L0 506.1 / L2 506.7개, 공분산과 독립으로 잰 퍼짐이 1% 안에서 일치'],
        ['6', '재생 입력', '정상 — L0의 /scan_loc = /scan_raw, L2는 구간 안 647 scan만 열화'],
    ], widths=[0.85, 2.76, 13.79])
    para(doc, '**결론은 버그 없음**이고, 공분산 수축은 파티클 분포에서 실재한다. 다만 그 수축이 유의한지는 이 '
              '단계에서 답하지 않는다 — Phase 5의 −0.0092는 원인 분석의 재생 반복 변동(0.008 ~ 0.018) 범위 안이다.')

    sub(doc, '2.4 원인 분석 — 왜 반응하지 않았는가 (탐색적)')
    para(doc, '판정 후에 한 탐색적 분석이다. 동결 파일과 판정은 바꾸지 않았고, 분석 기준을 분석 전에 고정해 커밋한 뒤 '
              '돌렸다.', size=10.5)
    bullet(doc, '**과신인가 — 약하거나 없다.** /scan_raw로 masking과 무관한 대용 기준을 만들어 봤고, 사전 고정 기준 '
                '두 가지 모두 불통과(2/6, 비 1.10)였다.')
    bullet(doc, '**어느 성분이 반응하나 — 좌우·방향이다.** sigma_cross·sigma_yaw는 6/6 블록에서 나빠지고 CI가 0을 '
                '제외하며, 방향 오차도 같이 커지므로 **정직하게 나빠진 것**이다(과신이 아니다).')
    bullet(doc, '**어느 열화가 만드나 — 정면 cone 제거뿐이다.** 열화를 정면 cone 제거(L2F)와 무작위 드롭(L2R)으로 '
                '쪼개 다시 재생했다(36회). L2F만으로 L2 효과의 **77%(cross), 89%(yaw)** 가 재현되고, L2R은 빔을 더 '
                '많이(324 > 214) 지웠는데도 효과가 거의 0이다.')
    figure(doc, 'fig04_cause',
           '그림 2. 열화 성분 분해(열화 구간 중앙값). (a) 앞뒤 성분은 어느 조건에도 반응하지 않는다. '
           '(b)(c) 좌우·방향은 L2·L2F에서 6/6 블록이 나빠진다. 탐색적 분석이며 판정을 바꾸지 않는다.', 10.0)
    para(doc, '**기하적 설명.** 정면 빔은 멀리 있는 벽을 얕은 각도로 맞아 방향과 좌우 위치에 가장 큰 지렛대를 준다. '
              '복도 방향(앞뒤) 정보는 평평한 벽 어디에서도 나오지 않고, 측면 빔은 중복이 많아 30% 드롭으로는 정보가 '
              '거의 줄지 않는다. → **원인은 계산 오류가 아니라 primary(sigma_along)와 코스 기하의 불일치다.**')

    sub(doc, '2.5 실현 가능성 — 지표를 바꾸면 되는가 (아니다)')
    para(doc, '반응한 성분으로 primary를 바꾸는 Quality-v2를 하지 않은 이유는 두 가지다. ① **선택 편향** — 두 신호는 '
              '동결 기준에서 secondary(탐색적)로 지정한 것이라 데이터를 본 뒤 올리면 "잘 나온 것을 고른" 것이 된다. '
              '② **그 비용을 들여도 기준에 못 미친다.**')
    table(doc, [
        ['성분', 'Δsigma (HL)', 'ΔConfidence', 'Δ목표 속도', '동결 기준 0.1', '허용 오차 0.033 m/s'],
        ['sigma_cross → score_xy', '+0.0097', '**0.039**', '0.015 m/s', '미달', '미달'],
        ['sigma_yaw → score_yaw', '+0.0072', '**0.060**', '0.024 m/s', '미달', '미달'],
    ], widths=[4.67, 2.55, 2.55, 2.55, 2.33, 2.76])
    figure(doc, 'fig05_feasibility',
           '그림 3. 제어까지 전달되는 양. (a) ΔConfidence 0.039 ~ 0.060 < 동결 기준 0.1 (b) Δ목표 속도 '
           '0.015 ~ 0.024 m/s < 평균 속도 허용 오차 0.033 m/s (c) 예측 거리 0.66 m에서 횡방향으로 환산해도 '
           '좌우 여유의 1% 이하다.', 10.0)
    table(doc, [
        ['단계', 'Δsigma', '매핑 폭', 'ΔConfidence', '속도 폭', 'Δ목표 속도', '예측 거리', '횡방향'],
        ['이번 값', '0.007 ~ 0.010', '0.25 m / 0.12 rad', '0.039 ~ 0.060', '0.398 m/s',
         '0.015 ~ 0.024 m/s', '0.66 m', '**< 1 cm**'],
        ['왜 작았나', '열화가 복도 방향 정보를 거의 건드리지 못한다', '경로–벽 여유로 정한 값이라 넓다', '—',
         'gain 7630에서 ERPM 한계', '허용 오차 0.033 m/s보다 작다', '저속 × 1 s', '좌우 여유의 1% 이하'],
    ], widths=[1.91, 2.33, 2.76, 2.12, 1.91, 2.55, 1.70, 2.12])
    para(doc, '**이 코스·이 속도·이 열화에서는 어느 성분으로 바꾸어도 제어적으로 의미 있는 차이가 나오지 않는다.** '
              'P와 B1을 돌려도 두 조건의 평균 속도가 허용 오차 안에서 같아져 비교가 성립하지 않는다. '
              '"속도가 낮으면 예측 거리가 짧고, 짧으면 각도 불확실성이 횡방향으로 바뀌는 양이 작다"는 관계는 '
              '기하적이므로, 비슷한 저속 실내 플랫폼에서는 이 규모를 먼저 계산해 볼 것을 제안한다.')

    heading(doc, '3. 출품과제의 기술')
    figure(doc, 'fig01_system',
           '그림 4. 시스템 구성 — 노드와 토픽 연결. 인위적 열화는 /scan_loc에만 들어가고, 안전망과 분석 기준은 열화 없는 '
           '/scan_raw를 쓴다. 조건(B0/B1/P) 사이 차이는 v_ref_node의 목표 속도 하나뿐이다.', 6.0)
    bullet(doc, '**AMCL** — ROS Melodic amcl, likelihood_field 모델, min_particles 500, '
                'laser_max_range −1.0. 입력은 masking이 적용된 /scan_loc이다.')
    bullet(doc, '**Quality 추출(quality_node)** — /amcl_pose와 /particlecloud에서 위치 공분산을 복도 방향·가로로 '
                '투영한 sigma_along / sigma_cross, 최대 고유값의 제곱근 sigma_xy, sigma_yaw, 그리고 공분산과 '
                '독립으로 잰 파티클 퍼짐(spread_*)을 낸다. **복도 축으로 나누는 것**이 설계의 핵심이다 — '
                '직선 복도에서 AMCL은 좌우는 잘 맞히고 앞뒤를 잘 틀리는데, x/y로 보면 그 차이가 섞여 안 보인다.')
    bullet(doc, '**scan masking(scan_mask_node)** — /scan을 /scan_raw(원본, 안전·분석용)와 /scan_loc(열화)로 '
                '분기한다. 레벨 전환은 **주행 거리**로만 하여 masking이 판정 입력을 바꾸는 순환을 피한다.')
    bullet(doc, '**선형 MPC(C++14, OSQP 0.6.3)** — kinematic bicycle(뒷바퀴 축, 상태 [x, y, yaw, v], 입력 '
                '[조향, 가속])을 기준 경로·속도 주위에서 선형화한 LTV MPC를 QP로 푼다. N = 20, dt = 0.05 s'
                '(예측 1.0 s), 제어 주기 20 Hz. 횡오차는 소프트 제약(slack)이라 풀이가 실패하는 대신 벌점을 받는다. '
                'Jetson Nano에서 주기를 맞추려고 Python을 쓰지 않았다.')
    bullet(doc, '**조건 사이 차이는 목표 속도 함수 하나뿐**이고, 그것을 구조로 지키려고 v_ref_node로 뗐다. '
                'fail-safe(pose 지연 0.5 s, v_ref·Confidence 끊김, Confidence 낮음·급락, QP 연속 3회 실패, '
                'estop 노드 1.0 s 침묵)는 전부 "감속 또는 정지"만 하고 비용·제약을 건드리지 않는다.')
    bullet(doc, '**전방 비상 정지(estop_node)** — d_min(270° 최소 거리)은 복도 측면 벽 때문에 항상 작아 쓸 수 없어 '
                '전방 직사각형 구역만 보는 노드를 따로 만들었다. 입력은 **반드시 /scan_raw**(열화 조건에서만 안전망이 '
                '약해지면 안 된다), 구역을 조향에 따라 휘게 하지 않으며 **해제는 사람만** 한다.')

    heading(doc, '4. 개념설계 및 상세설계(계산)')
    para(doc, '**Quality → Confidence(동결).** score_xy = clip((sigma_xy_bad − sigma_xy)/(sigma_xy_bad − '
              'sigma_xy_good), 0, 1), score_yaw도 같은 꼴, **Confidence = min(score_xy, score_yaw)**, tau = 0.3 s. '
              '경계는 sigma_xy 0.05 / 0.30 m(복도 폭에서 무시할 수준 / 경로–벽 여유 0.43 m의 대부분을 잃는 수준), '
              'sigma_yaw 0.03 / 0.15 rad(lookahead 1 m에서 약 3 cm / 15 cm)이고 2026-11-13에 결과를 보기 전에 '
              '물리적 근거와 함께 정했다.', size=10.5)
    para(doc, '**MPC 최적화 문제.** J = Σ_k ( q_y·e_y² + q_psi·e_psi² + q_v·(v − v_ref)² + r_δ·δ² + r_Δδ·Δδ² + '
              'r_a·a² + r_Δa·Δa² ) + 종단항(×5) + slack 벌점,  s.t. x_{k+1} = A_k x_k + B_k u_k + c_k, |δ| ≤ 0.21 rad, '
              '|Δδ| ≤ 1.5 rad/s·dt, −2.0 ≤ a ≤ 1.5 m/s², |e_y| ≤ e_y_limit + slack. '
              '가중치 q_y 10, q_psi 5, q_v 1, r_δ 1, r_Δδ 20, r_a 0.5, r_Δa 2, e_y_limit = 1.4375 − 0.135 − 0.30 = '
              '**1.0025 m**.', size=10.5)
    table(doc, [
        ['항목', '계산'],
        ['속도 상한·하한 / B0 목표 / 예측 거리', '5000 ERPM / 7630 = **0.655 m/s**, 2000 ERPM / 7630 = '
                                        '**0.262 m/s**, B0 목표 **0.45 m/s**(2026-11-23 확정), 예측 거리 '
                                        '0.655 × 20 × 0.05 = **0.66 m**'],
        ['최소 회전 반경', '0.33 / tan(0.21) = **1.55 m** → 복도에서 U턴 불가, 매 trial 사람이 차를 들어 재배치'],
        ['estop 구역', 'x 0.16 m(실측) ~ 0.16 + v·0.15 s + v²/(2·2.0) + 여유 0.25 m, 반폭 0.135 + 0.10 = '
                       '**0.235 m** (0.45 m/s에서 x 0.16 ~ 0.46 m). 측면 벽 1.44 m, 0.4 m 돌출 기둥 1.04 m는 구역 밖'],
    ], widths=[3.82, 13.58])

    heading(doc, '5. 재료구입 및 활용 내역')
    para(doc, '**학과 보유 장비를 활용**했다. 아래는 구입 내역이 아니라 활용 내역이고, 구입 금액·구매처는 저장소에 '
              '집행 기록이 없어 **TODO**다.', size=10.5, color=RED)
    table(doc, [
        ['품목', '사양', '활용'],
        ['F1TENTH 1/10 섀시 + BLDC 모터', 'wheelbase 0.33 m, 차 폭 0.27 m(실측)', '실차 주행 플랫폼'],
        ['VESC 모터 드라이버 / 조향 서보', 'FW 6.2, ±5000 ERPM / 중앙 0.5304, ±0.21 rad', '속도·조향 명령, 오도메트리'],
        ['NVIDIA Jetson Nano', 'L4T R32.6.1, Ubuntu 18.04, 전원 MAXN', 'ROS Melodic 스택, MPC 20 Hz 실시간 연산'],
        ['Hokuyo UST-10LX', '270°, 1081빔, 약 40 Hz, 이더넷', '측위 입력과 안전 지표(두 갈래로 분기)'],
        ['3S LiPo 배터리 / 받침대·줄자·상자', '세션 중 11.5 ~ 12.2 V', '전원 / 바퀴 띄운 시험, 거리 보정, 비상 정지 시험'],
        ['소프트웨어(무상·오픈소스)', 'ROS Melodic, OSQP 0.6.3, f1tenth_system, Docker', '측위·구동·QP 풀이·분석 환경'],
        ['**구입 금액 / 구매처**', '**TODO**', '학과 보유 장비 활용'],
    ], widths=[4.88, 6.58, 5.94])
    para(doc, '**실험 환경(코스).** 맵 corridor_20261119_204017의 가로 복도, 폭 **2.875 m**를 편도로 주행한다. '
              '가속 0 ~ 6.87 m, 진입 ~ 7.87 m, **열화 7.87 ~ 14.07 m**, 회복 ~ 17.57 m, 정지 ~ 22.05 m이고 열화 '
              '구간은 양쪽 벽이 평평한 특징 없는 구간 안에 잡았다. **시뮬레이션은 쓰지 않았고** 실차 bag '
              '10개와 재생 108회로만 검증했다.')
    figure(doc, 'fig02_course',
           '그림 5. 직선 복도 코스와 구간 배치. 열화 구간은 양쪽 벽이 평평한 특징 없는 구간(맵 x 5.6 ~ 12.8) '
           '안에 양쪽 0.5 m 여유를 두고 잡았고, 구간 판정과 정지는 AMCL이 아니라 VESC 주행 거리로 한다.', 9.8)
    heading(doc, '6. 프로젝트 결과와 미래자동차 분야와의 연계 방향')
    table(doc, [
        ['#', '결과', '숫자'],
        ['1', '**Phase 5 NO-GO** — 사전 동결한 세 조건 모두 불통과', '방향 일치 2/6, CI가 0 포함, ΔC −0.032'],
        ['2', '**계산 오류가 아님** — 6항목 검증', 'AMCL 유효 빔 52% 감소, 파티클 수 동일(506개)'],
        ['3', '**원인: 지표와 코스 기하의 불일치**', '좌우·방향 6/6 반응, 앞뒤는 어느 조건에도 무반응'],
        ['4', '**열화 성분 분해**', '정면 cone 제거가 cross 77% / yaw 89% 재현'],
        ['5', '**실현 가능성 없음(현재 조건)**', 'ΔC 0.039 ~ 0.060, Δv 0.015 ~ 0.024 m/s, 횡방향 < 1 cm'],
        ['6', '(엔지니어링) **MPC B0 실차 3/3 완주**', 'Jetson QP p99 3.2 ~ 3.4 ms, 조향 포화 0'],
    ], widths=[0.85, 8.06, 8.49])
    bullet(doc, '**안전 관문(gate) 설계 방법론** — 기준을 측정 전에 동결했기 때문에 실패했을 때도 어디에서 왜 '
                '실패했는지 말할 수 있었다. ADAS 기능의 사내 검증 절차(요구사항 → 사전 합격 기준 → 측정 → 판정)와 '
                '그대로 닿는다.')
    bullet(doc, '**측위 신뢰도를 제어에 연동하는 구조** — 진단 지표 → 정규화 신뢰도 → 목표 속도를 별도 노드로 분리해 '
                '조건 간 차이가 함수 하나뿐이 되게 했다. 진단 신호를 제어가 소비 가능한 형태로 표준화하는 문제와 같다.')
    bullet(doc, '**설계 전 "규모 계산"** — 저속·짧은 예측에서는 공분산 변화가 제어량으로 거의 전달되지 않는다. '
                '저속 실내 물류 로봇·주차 보조처럼 예측 거리가 짧은 시스템에서 먼저 확인해야 한다.')
    bullet(doc, '**열화 주입(fault injection) + 재생 평가, 안전망 분리** — 같은 로그를 조건만 바꿔 재생하면 주행 '
                '변동이 빠지고 같은 데이터로 성분 분해까지 된다(센서 고장·오염 시나리오 검증과 회귀 시험). 비상 정지 '
                '입력을 열화되지 않는 원본 센서로 고정하고 자동 해제를 없앤 설계는 "시험 조건이 안전 기능을 '
                '약화시키지 않는다"의 구체적 예다.')

    heading(doc, '7. 향후 미래자동차 관련 경진대회, 학술대회 연계 계획(안)')
    para(doc, '**계획(안)이다. 아래 대회·학회의 올해 일정과 참가 요건은 아직 확인하지 않았다. 확인 전에는 '
              '"참가 예정"이 아니라 "검토 대상"으로 읽는다.**', size=10, color=RED)
    table(doc, [
        ['구분', '대상', '무엇을 내보낼 수 있나', '먼저 할 것', '상태'],
        ['경진대회', 'F1TENTH 자율주행 경주', '실차 선형 MPC 스택과 안전망', '속도 상한 확대, 경로 추종 튜닝, 장애물 회피', '일정·요건 미확인'],
        ['경진대회', '국내 대학생 자율주행 경진대회', '같은 스택 + 측위 신뢰도 연동 감속 아이디어',
         '실차 속도 범위 확대, 신뢰도 지표 재설계', '일정·요건 미확인'],
        ['학술대회', '국내 학술대회(예: 한국자동차공학회, 제어로봇시스템학회)',
         '사전 동결 기준으로 지표 반응성을 검증했고 실패했다는 음성 결과', '관련 연구 정리, 블록 수 보강 여부',
         '투고 검토 수준'],
        ['전시·보고', '교내·사업단 성과 전시', '보고서·발표 자료, 주행·비상 정지 영상', '영상 촬영과 편집', '바로 가능'],
    ], widths=[1.91, 3.82, 4.88, 4.46, 2.33])
    para(doc, '먼저 해결할 것: ① 속도 상한(현재 0.66 m/s, ERPM 한계) ② 조향 중립값·앞바퀴 정렬 ③ 지표 재설계는 '
              '**새 기준 동결 + 새 데이터**로 ④ 코스는 특징이 있는 곳(코너, S자)에서 다시 설계 — 이번 데이터를 보고 '
              '바꾸는 것은 선택 편향이다.', size=10.5)

    heading(doc, '8. 기타')
    sub(doc, '8.1 한계 (결과를 인용하는 모든 곳에 같이 쓴다)')
    table(doc, [
        ['#', '한계', '내용'],
        ['1', '사후 보정 데이터', 'gain 추정 / 출발 전 정지 규칙 위반 / 녹화 시작 위치 추정'],
        ['2', '참값(GT)이 없다', '원인 분석의 기준도 같은 라이다·같은 맵을 쓴다. 절대 오차로 쓸 수 없어 조건 간 '
                               '비교로만 썼다'],
        ['3', '합성 열화', '각도 제거 + 무작위 드롭 두 가지만. 반사율 저하·다중 반사·유리면 같은 실제 열화 양상은 '
                          '보지 않았고 강도도 L2 하나뿐이다'],
        ['4', '코스 한 곳, 차량 한 대', '직선 복도 한 곳. 코너·S자·다른 건물은 확인하지 않았다'],
        ['5', '저속 / 블록 6개', '속도 상한 0.66 m/s이고 규모 계산은 이 속도에 묶여 있다. 블록 6개는 동결 기준의 '
                            '최소치(6블록 정확 CI는 95%를 요구하면 실제 96.9%)'],
        ['6', '앞바퀴 정렬이 틀어져 있다', '서보 중립값 0.5304를 고치지 않았다. 재생 결과에는 영향이 없지만(조향을 '
                                  '쓰지 않는다) B0 실차 검증의 횡오차에는 영향이 있다'],
        ['7', '제어 실험을 하지 않았다', '원래 질문("P가 B1보다 안전한가")에 이 보고서는 답하지 않는다. 답하지 못한 '
                                  '이유를 보고한다'],
    ], widths=[0.85, 4.67, 11.88])
    sub(doc, '8.2 엔지니어링 성과: MPC B0 실차 검증 (연구 결론에 포함하지 않는다)')
    para(doc, '구현한 선형 MPC가 실차에서 한 번 도는지 본 **1회 세션 기록**이다. 통과 기준은 측정 전에 정했다'
              '(2026-11-23, 목표 0.45 m/s, 3회).', size=10.5)
    table(doc, [
        ['#', '기준', '결과', '판정'],
        ['1', '3/3 완주, 정지 구간(17.57 ~ 22.05 m) 안에서 정지', 'estop 0회, 18.015 / 17.858 / 17.918 m', '통과'],
        ['2', 'QP 실패 0회', '**주행 중 0회** (원자료 96/0/0 — 96건은 MPC 비활성 구간을 도구가 실패로 센 집계 오류. '
                            '기준 문구·임계값은 그대로 두고 도구만 고쳤다)', '통과'],
        ['3', '지속적 조향 포화 없음', '포화 비율 0, 최장 연속 0.00 s', '통과'],
        ['4', '비상 정지 정상 동작', '현장 8단계 확인 + 204 회차 bag 기록', '통과'],
        ['5', 'Jetson 풀이 시간 p99 < 15 ms', '테스트 1.27 ~ 1.35 ms, 주행 중 3.2 ~ 3.4 ms', '통과'],
    ], widths=[0.85, 5.30, 9.34, 1.91])
    para(doc, '**기록만 하는 숫자**(사전에 상한을 두지 않기로 했다): 횡오차 |e_y| 평균 0.064 ~ 0.088 m로 세 번 모두 '
              '같은 쪽으로 치우쳤다. 원인은 서보 중립값과 앞바퀴 정렬이며 고치지 않았다(e_y는 제어 수렴 지표이고 '
              '위치 참값이 아니다). 비상 정지는 204 회차에서 실제로 동작했다 — **시연을 위해 주행 중 사람이 차 앞에 '
              '장애물을 놓았고**, 래치 후 명령 속도 0이 396주기 동안 유지됐다(사람이 개입한 회차라 통과 기준 '
              '판정에서는 제외했다).', size=10.5)
    figure(doc, 'fig06_b0_drive',
           '그림 6. MPC B0 최소 검증 3회(2026-11-23). (a) 목표 0.45 m/s에 평균 0.411 ~ 0.442 m/s (b) 횡오차는 세 번 '
           '모두 같은 쪽으로 6 ~ 9 cm — 기준이 아니라 기록만 한다 (c) Jetson QP 풀이 시간.', 10.0)
    figure(doc, 'fig07_estop',
           '그림 7. 전방 비상 정지. (a) 204 회차에서 사람이 전방 구역에 들어오자 obstacle로 래치되고 명령 속도가 '
           '0이 된 뒤 396주기 동안 스스로 풀리지 않았다 (b) 구역은 laser frame 기준 직사각형이고 길이가 속도에 '
           '비례한다. 측면 벽과 돌출 기둥은 구역 밖이라 걸리지 않는다.', 9.2)
    photo_slot(doc, '[사진: 차 전체] / [사진: 코스 전경] / [사진: 주행 중 차] / [사진: 비상 정지 시연]',
               '실차 측면(3절), 출발점에서 본 복도(5절), MPC 주행 중인 차, 장애물을 놓아 비상 정지를 시연하는 장면 '
               '— 캡션 예) 사진 1. F1TENTH 실차 구성. 사진 2. 실험 코스. 사진 3. B0 주행. 사진 4. 비상 정지 시연'
               '(장애물은 사람이 놓았다).')
    sub(doc, '8.3 안전 사고와 일탈, 일정과 역할')
    bullet(doc, '**인명 피해·차량 파손 없음.** 202 ~ 204 회차에서 이전 trial 후 MPC를 disable하지 않아 비상 정지를 '
                '푸는 순간 차가 바로 출발한 일이 있었다(부상·파손 없음). 절차를 보완해 trial 종료마다 enable '
                'false를 확인한다. 일탈 전체는 docs/mpc_b0_result_20261123.md 6절.')
    bullet(doc, '**일정** — 10/28 개발 환경, 11/09 열화(M2) 설계, 11/13 실험 설계, 11/19 코스 확정, **11/20 기준 '
                '동결(태그) → 실차 bag 6개**, 11/22 판정과 검증, 11/23 원인 분석·종료 결정·MPC B0 실차 검증, '
                '11/25 ~ 26 보고. **동결 → 측정 → 판정** 순서를 지켰다.')
    table(doc, [
        ['역할', '담당', '근거'],
        ['총괄 / 실차 구축·실험 / 실험 설계와 판정', '최원준 (팀장)', '실차 세션 진행, 판정 결정'],
        ['Quality 검증(M2) / 판정 기준 동결', '민채원 (**확인 필요**)', 'PR #1·#2·#3의 커밋 작성자 계정'],
        ['MPC(M3) / 제어', '박성빈 (**확인 필요**)', '저장소에 해당 커밋 계정이 없어 추정'],
        ['지도교수 / 멘토', 'TODO / TODO', '—'],
    ], widths=[6.37, 4.67, 6.37])
    para(doc, '※ 담당 칸은 git 커밋 작성자와 PR 기록으로 추정한 **초안**이다(MPC(M3) 커밋은 팀장 계정이라 근거가 '
              '약하다). 제출 전에 팀이 확정한다.', size=9.5, color=RED)
    sub(doc, '8.4 AI 활용과 팀의 판단')
    para(doc, '개발과 분석 전반에 **Claude(Claude Code)** 를 **코드 작성, 데이터 분석, 문서 작성 보조**로 썼다. '
              '**실험 설계 결정, 판정 기준, 실차 조작은 팀이 직접 했다.** 판단이 갈린 사례로, 도구가 낸 "QP 실패 '
              '96건"을 그대로 쓸지 집계 오류로 볼지는 원자료(모드·solver_status·반복·시각)를 직접 확인한 뒤 팀이 '
              '결정했고, 기준 문구는 바꾸지 않고 도구만 고쳤다.', size=10)

    heading(doc, '9. 참고문헌', 12.0)
    refs = [
        '[1] M. O\'Kelly et al., "F1TENTH: An Open-source Evaluation Environment for Autonomous Racing," '
        'arXiv:1901.07720, 2019.',
        '[2] W. Hess, D. Kohler, H. Rapp, D. Andor, "Real-time loop closure in 2D LIDAR SLAM," IEEE ICRA, '
        'pp. 1271–1278, 2016.',
        '[3] F. Borrelli, A. Bemporad, M. Morari, Predictive Control for Linear and Hybrid Systems, '
        'Cambridge University Press, 2017.',
        '[4] J. Kong, M. Pfeiffer, G. Schildbach, F. Borrelli, "Kinematic and dynamic vehicle model-based '
        'model predictive control for autonomous vehicles," IEEE IV, pp. 1094–1099, 2015.',
        '[5] L. Hewing, K. P. Wabersich, M. Menner, M. N. Zeilinger, "Learning-based model predictive '
        'control: Toward safe learning in control," Annual Review of Control, Robotics, and Autonomous '
        'Systems, vol. 3, pp. 269–296, 2020.',
        '[6] 사용 소프트웨어 — ROS Melodic, OSQP 0.6.3, F1TENTH f1tenth_system(수정 범위 패치 2개, 5절).',
    ]
    for ref in refs:
        para(doc, ref, size=9, line=1.08, before=0, after=0, indent=0.6)


def main():
    doc = Document()
    setup(doc)
    cover(doc)
    body(doc)
    doc.save(OUT)
    print('만들었다: %s' % OUT)
    return OUT


if __name__ == '__main__':
    main()

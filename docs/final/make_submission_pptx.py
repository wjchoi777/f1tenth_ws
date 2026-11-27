#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""제출용 발표 자료를 만든다 — 학교 양식 pptx를 열어 그 디자인 그대로 내용을 채운다.

    python3 docs/final/make_submission_pptx.py

양식: docs/templates/결과발표자료_팀명.pptx (표지 + 섹션 1~6 안내 장)
결과: docs/final/결과발표자료_F1x-It.pptx

양식의 마스터·글꼴(임베드)·로고·구분선·제목 자리를 그대로 쓴다. 섹션 안내 장은 그 섹션의
첫 장으로 쓰고(안내 문구를 우리 내용으로 바꾼다), 장이 더 필요하면 같은 레이아웃으로 만든
뒤 구분선과 로고를 양식에서 복사해 붙인다.

실차 사진과 영상은 사람이 넣는다. 들어갈 자리에 빈 상자와 표시만 둔다(docs/final/media_slots.md).
숫자는 저장소 결과 문서에서만 가져왔다.
"""
import copy
import glob
import io
import os
import unicodedata

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt, Emu

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
FIG = os.path.join(HERE, 'figures')
TPL_DIR = os.path.join(ROOT, 'docs', 'templates')
OUT = os.path.join(HERE, unicodedata.normalize('NFC', '결과발표자료_F1x-It.pptx'))

FONT = '맑은 고딕'
INK = '262626'
BLUE = '0070C0'
RED = 'C00000'
GREEN = '2F855A'
GRAY = '767676'

TITLE_PT = 20
BODY_PT = 13
SMALL_PT = 11
CAP_PT = 10

LINE_Y = 0.78
TOP = 0.93
BOTTOM = 7.15


def template(pattern):
    hits = glob.glob(os.path.join(TPL_DIR, pattern))
    if not hits:
        raise SystemExit('양식 파일이 없다: %s/%s' % (TPL_DIR, pattern))
    return hits[0]


def _ea(run):
    """한글 글꼴(동아시아)까지 지정한다. font.name은 latin만 바꾼다."""
    rPr = run._r.get_or_add_rPr()
    for tag in ('a:latin', 'a:ea', 'a:cs'):
        el = rPr.find(qn(tag))
        if el is None:
            el = rPr.makeelement(qn(tag), {})
            rPr.append(el)
        el.set('typeface', FONT)


def style(run, size=BODY_PT, bold=False, color=INK):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)
    _ea(run)


def spacing(para, pct=110, before=2, after=2):
    para.line_spacing = pct / 100.0
    para.space_before = Pt(before)
    para.space_after = Pt(after)


def write(tf, items, size=BODY_PT, spc=112):
    """items: (level, text, bold, color) 또는 (level, text). level 0은 '-' 글머리."""
    tf.word_wrap = True
    first = True
    for item in items:
        level = item[0]
        text = item[1]
        bold = item[2] if len(item) > 2 else False
        color = item[3] if len(item) > 3 else INK
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        spacing(p, spc)
        p.level = 0
        marker = {0: '- ', 1: '  · ', 2: '     ', 3: ''}[level]
        if level >= 1:
            p.space_before = Pt(0)
        r = p.add_run()
        r.text = marker + text
        style(r, size - (1 if level == 1 else 0), bold, color)
    return tf


def textbox(slide, box, items, size=BODY_PT, spc=112, fill=None, border=None):
    left, top, width, height = box
    if fill or border:
        shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,
                                       Inches(left), Inches(top), Inches(width), Inches(height))
        if fill:
            shape.fill.solid()
            shape.fill.fore_color.rgb = RGBColor.from_string(fill)
        else:
            shape.fill.background()
        if border:
            shape.line.color.rgb = RGBColor.from_string(border)
            shape.line.width = Pt(0.75)
        else:
            shape.line.fill.background()
        shape.shadow.inherit = False
        tf = shape.text_frame
        tf.margin_left = Inches(0.14)
        tf.margin_right = Inches(0.1)
        tf.margin_top = Inches(0.08)
        tf.margin_bottom = Inches(0.06)
    else:
        shape = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
        tf = shape.text_frame
        tf.margin_left = 0
        tf.margin_top = 0
    write(tf, items, size=size, spc=spc)
    return shape


def caption(slide, box, text):
    left, top, width = box[0], box[1], box[2]
    shape = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(0.3))
    tf = shape.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_top = 0
    p = tf.paragraphs[0]
    spacing(p, 105, 0, 0)
    r = p.add_run()
    r.text = text
    style(r, CAP_PT, False, GRAY)
    return shape


def figure(slide, name, left, top, width, cap=None):
    path = os.path.join(FIG, name + '.png')
    pic = slide.shapes.add_picture(path, Inches(left), Inches(top), width=Inches(width))
    if cap:
        caption(slide, (left, top + Emu(pic.height).inches + 0.04, width), cap)
    return pic


def slot(slide, box, label, note=None):
    """사람이 사진·영상을 넣을 빈 자리."""
    left, top, width, height = box
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,
                                   Inches(left), Inches(top), Inches(width), Inches(height))
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor.from_string('F2F2F2')
    shape.line.color.rgb = RGBColor.from_string(BLUE)
    shape.line.width = Pt(1)
    shape.line.dash_style = 4
    shape.shadow.inherit = False
    tf = shape.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    spacing(p, 110, 0, 0)
    r = p.add_run()
    r.text = label
    style(r, SMALL_PT, True, BLUE)
    if note:
        p2 = tf.add_paragraph()
        p2.alignment = PP_ALIGN.CENTER
        spacing(p2, 110, 0, 0)
        r2 = p2.add_run()
        r2.text = note
        style(r2, CAP_PT, False, GRAY)
    return shape


def table(slide, box, rows, widths=None, size=SMALL_PT, header=True):
    left, top, width, height = box
    nrow, ncol = len(rows), len(rows[0])
    shape = slide.shapes.add_table(nrow, ncol, Inches(left), Inches(top),
                                   Inches(width), Inches(height))
    tbl = shape.table
    tbl.first_row = header
    tbl.horz_banding = True
    if widths:
        total = float(sum(widths))
        for i, w in enumerate(widths):
            tbl.columns[i].width = Inches(width * w / total)
    for r_i, row in enumerate(rows):
        tbl.rows[r_i].height = Inches(0.24)
        for c_i, cell in enumerate(row):
            text = cell[0] if isinstance(cell, tuple) else cell
            color = cell[1] if isinstance(cell, tuple) else (None)
            tc = tbl.cell(r_i, c_i)
            tc.margin_left = Inches(0.06)
            tc.margin_right = Inches(0.04)
            tc.margin_top = Inches(0.02)
            tc.margin_bottom = Inches(0.02)
            tf = tc.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            spacing(p, 100, 0, 0)
            run = p.add_run()
            run.text = text
            style(run, size, bold=(r_i == 0 and header) or bool(color),
                  color=color or INK)
    return shape


class Deck(object):
    def __init__(self):
        self.prs = Presentation(template('*.pptx'))
        self.sections = {}
        for s in list(self.prs.slides)[1:]:
            num = s.shapes[0].text_frame.text.strip()[0]
            self.sections[int(num)] = s
        self.decor = {}
        src = self.sections[1]
        for sh in src.shapes:
            if sh.shape_type == MSO_SHAPE_TYPE.LINE:
                self.decor['line'] = copy.deepcopy(sh._element)
            elif sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
                self.decor['logo'] = sh.image.blob
                self.decor['logo_box'] = (Emu(sh.left).inches, Emu(sh.top).inches,
                                          Emu(sh.width).inches, Emu(sh.height).inches)
        self.order = [self.prs.slides[0]]

    def lead(self, num, title):
        """양식의 섹션 안내 장을 그 섹션의 첫 장으로 쓴다. 안내 문구 상자는 비운다."""
        slide = self.sections[num]
        for sh in list(slide.shapes):
            if sh.name.startswith('TextBox'):
                sh._element.getparent().remove(sh._element)
        self.set_title(slide, title)
        self.order.append(slide)
        return slide

    def more(self, title):
        layout = self.sections[1].slide_layout
        slide = self.prs.slides.add_slide(layout)
        slide._element.set('showMasterSp', '0')
        for sh in list(slide.placeholders):
            if sh.placeholder_format.idx != 0:
                sh._element.getparent().remove(sh._element)
        slide.shapes._spTree.append(copy.deepcopy(self.decor['line']))
        box = self.decor['logo_box']
        slide.shapes.add_picture(io.BytesIO(self.decor['logo']), Inches(box[0]), Inches(box[1]),
                                 Inches(box[2]), Inches(box[3]))
        self.set_title(slide, title)
        self.order.append(slide)
        return slide

    def set_title(self, slide, text):
        ph = slide.shapes[0]
        tf = ph.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        r = p.add_run()
        r.text = text
        style(r, TITLE_PT, False, INK)

    def reorder(self):
        tree = self.prs.slides._sldIdLst
        by_slide = {}
        for el, slide in zip(list(tree), list(self.prs.slides)):
            by_slide[id(slide._element)] = el
        for el in list(tree):
            tree.remove(el)
        for slide in self.order:
            tree.append(by_slide[id(slide._element)])

    def save(self):
        self.reorder()
        self.prs.save(OUT)
        return OUT


def cover(prs):
    slide = prs.slides[0]
    by_name = {}
    for sh in slide.shapes:
        by_name.setdefault((sh.name, sh.shape_type), sh)

    def retext(shape, lines, size=None):
        tf = shape.text_frame
        keep = tf.paragraphs[0].runs[0]
        for r in list(tf.paragraphs[0].runs)[1:]:
            r._r.getparent().remove(r._r)
        for p in list(tf.paragraphs)[1:]:
            p._p.getparent().remove(p._p)
        keep.text = lines[0]
        if size:
            keep.font.size = Pt(size)
        _ea(keep)
        for extra in lines[1:]:
            p = tf.add_paragraph()
            p.alignment = tf.paragraphs[0].alignment
            r = p.add_run()
            r.text = extra
            r._r.get_or_add_rPr().append(copy.deepcopy(keep._r.get_or_add_rPr()))
            style(r, (size or 18) - 4, False, INK)

    for sh in list(slide.shapes):
        if sh.has_text_frame and '샘플 양식' in sh.text_frame.text:
            sh._element.getparent().remove(sh._element)
            continue
        if sh.has_text_frame and sh.text_frame.text.strip() == '2026-하계':
            retext(sh, ['2026-2학기'])
            continue
        if sh.name == '부제목 2' and sh.shape_type == MSO_SHAPE_TYPE.PLACEHOLDER:
            retext(sh, ['LiDAR 기반 Localization Confidence-Aware MPC를 이용한 '
                        'F1TENTH 적응형 주행제어'], size=18)
            continue
        if sh.name == '부제목 2' and sh.shape_type == MSO_SHAPE_TYPE.TEXT_BOX:
            tf = sh.text_frame
            tf.clear()
            rows = [
                '지도교수 : TODO',
                '멘      토 : TODO',
                '팀      명 : F1x-It (픽스잇)',
                '팀      원 : 최원준(팀장, 스마트모빌리티공학과), 박성빈(조선해양공학과), 민채원(컴퓨터공학과)',
                '작품제작기간 : 2026-2학기',
            ]
            for i, text in enumerate(rows):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                spacing(p, 120, 0, 0)
                r = p.add_run()
                r.text = text
                style(r, 14, bold=(i in (2, 3)), color=INK)

    textbox(slide, (1.31, 3.62, 10.62, 0.5),
            [(3, 'Confidence-Aware Model Predictive Control for Adaptive F1TENTH Driving '
                 'Using LiDAR-Based Localization', False, GRAY)], size=12, spc=105)
    return slide


def build():
    deck = Deck()
    prs = deck.prs
    cover(prs)

    s = deck.lead(1, '1. 프로젝트 개요')
    textbox(s, (0.35, 0.93, 6.6, 6.0), [
        (0, '프로젝트 소개', True, BLUE),
        (1, 'LiDAR localization의 추정 품질을 지표(Confidence)로 바꿔 MPC의 목표 속도를 조절하는 F1TENTH 실차 스택'),
        (1, '조건(B0/B1/P) 사이 차이는 목표 속도 함수 하나뿐 — v_ref 노드를 따로 뗐다'),
        (0, '프로젝트 달성 목표', True, BLUE),
        (1, '품질이 나쁜 구간에서만 감속(P)이, 평균 속도를 맞춘 고정 감속(B1)보다 안전한가'),
        (1, '핵심은 "느려서 안전하다"가 아니라 "언제 느려지는가"가 차이를 만드는지'),
        (0, '추진배경 및 필요성', True, BLUE),
        (1, 'MPC는 localization이 주는 위치를 참값처럼 쓴다 — 특징 없는 직선 복도에서 품질이 떨어져도 같은 속도로 달린다'),
        (1, '측위 진단 신호를 제어가 바로 소비하는 구조는 센서 이상 환경의 실패율을 낮출 수 있다'),
        (1, '단, 지표가 먼저 "열화에 반응"해야 한다 → 제어 비교 앞에 관문(Phase 5)을 둔다'),
        (0, '예상 결과물', True, BLUE),
        (1, '실차 스택(AMCL → Quality → Confidence → MPC), 열화 주입·재생 평가 틀, 사전 동결 판정 체계'),
    ], size=12)
    textbox(s, (7.2, 0.93, 5.8, 3.1), [
        (3, '이번 프로젝트의 결론', True, RED),
        (0, '관문(Phase 5) 판정 = NO-GO — 사전 동결한 세 조건 모두 불통과'),
        (1, '방향 일치 2/6, primary CI가 0 포함, ΔConfidence −0.032 (기준 0.1)'),
        (0, '규칙대로 제어 실험(P vs B1)으로 넘어가지 않고 종료했다'),
        (0, '"결과가 안 나왔다"가 아니라 "왜 이 설정에서는 나올 수 없었는가"를 숫자로 추적한 것이 기여'),
    ], size=12, fill='F7F7F7', border=RED)
    textbox(s, (7.2, 4.25, 5.8, 1.6), [
        (3, '엔지니어링 성과 (연구 결론과 무관)', True, GREEN),
        (0, '선형 MPC(C++14, OSQP) 실차 B0 주행 3/3 완주, Jetson QP p99 3.2 ~ 3.4 ms'),
        (0, '전방 비상 정지: 열화 없는 원본 scan만 보고, 해제는 사람만'),
    ], size=12, fill='F7F7F7', border=GREEN)

    s = deck.more('1. 프로젝트 개요 — 시스템 구성')
    figure(s, 'fig01_system', 0.3, 1.0, 5.3,
           '그림 1. 노드와 토픽 연결. 열화는 /scan_loc에만 들어가고 안전망과 분석 기준은 /scan_raw를 쓴다.')
    textbox(s, (5.85, 1.0, 4.2, 5.0), [
        (0, '라이다 입력을 두 갈래로 나눈다', True, BLUE),
        (1, '/scan_raw — 원본. 안전망(estop)과 분석 기준'),
        (1, '/scan_loc — 인위적 열화(M2). AMCL만 본다'),
        (1, '안전 지표까지 열화하면 "측정하려는 위험"이 같이 바뀐다'),
        (0, 'AMCL → Quality → Confidence → 목표 속도', True, BLUE),
        (1, 'Quality: 위치 공분산을 복도 방향(along)·가로(cross)로 투영'),
        (1, 'Confidence = min(score_xy, score_yaw), tau 0.3 s'),
        (0, '선형 MPC (C++14, OSQP 0.6.3)', True, BLUE),
        (1, 'kinematic bicycle 선형화, N=20, dt=0.05 s, 20 Hz'),
        (1, 'Confidence는 목표 속도만 바꾼다 — 비용·제약은 조건 간 동일'),
        (0, '구간 판정과 정지는 VESC 주행 거리로 한다', True, BLUE),
        (1, '열화가 판정 입력까지 바꾸는 순환을 피한다'),
    ], size=12)
    slot(s, (10.2, 1.0, 2.85, 2.2), '[사진: 차 전체]',
         '라이다·Jetson이 보이는 측면 전체 사진')
    slot(s, (10.2, 3.4, 2.85, 2.0), '[사진: Jetson·배선]',
         '연산부와 VESC 배선 근접 사진')

    s = deck.lead(2, '2. 프로젝트 수행과정')
    table(s, (0.35, 0.95, 6.5, 1.8), [
        ['역할', '담당', '근거'],
        ['총괄 / 실차 구축·실험 / 실험 설계와 판정', '최원준 (팀장)', '실차 세션 진행, 판정 결정'],
        ['Quality 검증(M2)·판정 기준 동결', '', ''],
        ['MPC(M3)·제어', '', ''],
        ['지도교수 / 멘토', 'TODO / TODO', '—'],
    ], widths=[3.2, 1.9, 2.4], size=11)
    textbox(s, (0.35, 2.95, 6.5, 0.6), [
        (3, '※ 팀원 담당 칸은 제출 전에 팀이 직접 적는다. 팀원은 박성빈(조선해양공학과), 민채원(컴퓨터공학과)이다.',
         False, GRAY),
    ], size=11)
    textbox(s, (7.1, 0.95, 5.9, 5.6), [
        (0, '수행 일정 (git 커밋 날짜 기준)', True, BLUE),
        (1, '10/28 ~ 29  ROS Melodic 개발 환경(Docker), 시각화'),
        (1, '11/09  /scan_raw 분리와 재현 가능한 열화(M2) 설계'),
        (1, '11/13  복도 편도 trial 설계, Confidence·제어기·구간 트리거'),
        (1, '11/19  복도 재매핑과 직선 코스 확정, 재생·판정 도구'),
        (1, '11/20  판정 기준 동결(태그 phase5-criteria-v1) → 실차 bag 6개'),
        (1, '11/22  사후 보정, Phase 5 판정 NO-GO, 판정 검증 6항목'),
        (1, '11/23  원인 분석, 종료 결정, MPC B0 실차 검증 3회 + 비상 정지'),
        (1, '11/25 ~ 26  Jetson 묶음, B0 결과, 보고서·발표 자료'),
        (0, '순서가 중요하다', True, RED),
        (1, '동결(11/20) → 측정 → 판정(11/22). 기준을 결과 뒤에 바꾸지 않았다'),
        (0, '수행 과정에서 발생한 문제 해결 과정은 다음 장', True, BLUE),
    ], size=12)

    s = deck.more('2. 수행과정 — 코스와 열화 설계')
    textbox(s, (0.35, 0.93, 12.6, 1.1), [
        (0, '폭 2.875 m 직선 복도를 편도로 한 번 통과한다. 출발 마커(맵 x −1.77)에서 서쪽으로 '
            '가속(0 ~ 6.87 m) → 진입 → 열화(7.87 ~ 14.07 m) → 회복 → 정지(17.57 ~ 22.05 m)'),
        (0, '열화 구간은 양쪽 벽이 평평한 특징 없는 구간(맵 x 5.6 ~ 12.8) 안에 양쪽 0.5 m 여유를 두고 잡았다 '
            '— 효과가 다른 특징에 가려지지 않게 한 선택이고, 뒤에서 이 선택이 결과를 지배한다'),
    ], size=12)
    figure(s, 'fig02_course', 0.55, 2.15, 11.6,
           '그림 2. 직선 복도 코스와 구간 배치. 구간 판정과 정지는 AMCL이 아니라 VESC 주행 거리로 한다.')
    textbox(s, (0.55, 6.35, 12.4, 0.7), [
        (0, 'L2 열화: 정면 ±0.8 rad 제거(367빔) + 바깥 714빔의 30% 무작위 드롭(214빔) = 1081빔 중 581빔(53.7%). '
            '지운 빔에 inf를 넣어 AMCL 우도 계산에서 완전히 제외한다. seed 42로 재현 가능하다.'),
    ], size=11)

    s = deck.more('2. 수행과정 — 데이터의 한계: 속도 gain 사후 보정')
    textbox(s, (0.35, 0.93, 12.65, 0.6), [
        (0, '11/20 bag은 speed_to_erpm_gain 설정이 2000(실제 약 7630)인 상태로 찍혔다. 원본을 그대로 두고 '
            'ERPM과 서보 명령에서 궤적을 다시 적분한 보정 bag으로 재생해 판정했다.'),
    ], size=12)
    figure(s, 'fig08_gain', 0.75, 1.55, 11.2,
           '그림 8. (a) 독립적인 세 추정(맵 정합 7629, 줄자 기둥 간격 7627±16, 보정 주행 7629)이 0.04% 안에서 '
           '일치해 7630을 채택했다 (b) 설정 2000 때문에 오도메트리가 3.81배 부풀었다(192 m vs 실제 약 49 m).')
    textbox(s, (0.35, 5.3, 6.3, 1.7), [
        (0, '데이터의 한계 3종 — 결과를 인용하는 모든 곳에 같이 쓴다', True, RED),
        (1, 'gain은 추정값이다(줄자 교차 확인으로 0.2% 안에서 일치)'),
        (1, '출발 전 1초 정지 규칙 위반(check_bags.py가 6개 모두 FAIL)'),
        (1, '녹화 시작 위치는 추정이다'),
    ], size=11)
    textbox(s, (6.95, 5.3, 6.08, 1.7), [
        (0, '그래도 판정을 그대로 받아들인 이유', True, BLUE),
        (1, '판정 전에 "결과와 상관없이 이 판정을 공식으로 받아들인다"고 정해 두었다'),
        (1, '보정은 원본을 고치지 않고 사본으로 했고, 보정 절차와 추정 근거를 문서로 남겼다'),
    ], size=11)

    s = deck.more('2. 수행과정 — 실험 방법: 먼저 동결하고 측정했다')
    textbox(s, (0.35, 0.95, 7.3, 5.6), [
        (0, '통제된 열화 재생(replay)', True, BLUE),
        (1, '차를 다시 달리게 하지 않고, 같은 bag을 masking 레벨만 바꿔 재생하며 AMCL을 새로 돌린다'),
        (1, '같은 주행의 비교라 주행 변동이 빠지고, 반복 재생으로 AMCL 난수 변동의 크기 자체를 잴 수 있다'),
        (0, '규모', True, BLUE),
        (1, '블록 6개(11/20 실차 bag) × 레벨 2개(L0/L2) × 반복 3회 = 36회, 전부 completed'),
        (1, '주 지표: sigma_along — AMCL 위치 공분산의 복도 방향 표준편차(열화 구간 평균)'),
        (0, '기준을 데이터 보기 전에 동결했다', True, RED),
        (1, 'phase5_criteria.yaml, git 태그 phase5-criteria-v1 (2026-11-20)'),
        (1, '"결과가 어떻게 나오든 이 판정을 공식으로 받아들인다"를 미리 정하고 돌렸다'),
        (0, '데이터의 한계 3종 (모든 숫자에 붙는다)', True, RED),
        (1, 'speed_to_erpm_gain 설정 2000(실제 약 7630) → 오도메트리 3.81배 부풀음, 사후 보정 bag으로 재생'),
        (1, 'gain은 추정값 / 출발 전 1초 정지 규칙 위반 / 녹화 시작 위치는 추정'),
    ], size=12)
    table(s, (7.85, 1.0, 5.15, 1.2), [
        ['#', '동결 조건', '기준'],
        ['1', '방향 일치', '6/6 블록에서 L2가 나쁨'],
        ['2', 'primary CI', 'HL 정확 CI가 0 제외'],
        ['3', 'dynamic range', 'ΔConfidence HL ≥ 0.1'],
    ], widths=[0.4, 1.9, 2.9], size=11)
    textbox(s, (7.85, 2.5, 5.15, 1.0), [
        (3, '기준 3의 0.1은 "P와 B1의 평균 속도 허용 오차보다 작은 감속은 두 조건을 구분하지 못한다"에서 나온 값이고, '
            '근거까지 파일 주석에 적어 동결했다.', False, GRAY),
    ], size=11)
    slot(s, (7.85, 3.7, 5.15, 2.6), '[사진: 코스 전경]',
         '복도 출발점에서 서쪽을 본 사진 (열화 구간의 평평한 벽이 보이게)')

    s = deck.more('2. 수행과정 — 문제 해결 과정')
    table(s, (0.35, 0.95, 12.65, 4.4), [
        ['문제', '증상', '원인', '해결'],
        ['오도메트리가 3.81배 부풀었다',
         '11/20 bag의 /trial/distance 최종값 192 m (실제 복도 약 20 m)',
         'speed_to_erpm_gain 설정 2000, 실제 약 7630',
         '원본을 그대로 두고 ERPM·서보 명령에서 궤적을 다시 적분한 보정 bag으로 재생. '
         'gain은 맵 정합 7629 / 줄자 기둥 간격 7627±16 / 보정 주행 7629로 교차 확인해 7630 채택'],
        ['안전망으로 쓰려던 d_min을 쓸 수 없었다',
         '270° 최소 거리는 복도 측면 벽(약 1.44 m) 때문에 항상 작다',
         '안전 지표(분석용)와 비상 정지 판단(제어용)의 요구가 다르다',
         'd_min_node는 고치지 않고 전방 직사각형 구역만 보는 estop_node를 따로 만들었다. '
         '구역을 조향에 따라 휘게 하지 않고, 자동 해제를 없앴다'],
        ['NO-GO가 버그인지 먼저 가려야 했다',
         '열화를 넣었는데 주 지표가 오히려 작아졌다(= 더 자신 있다)',
         '지표를 바꾸면 선택 편향, 버그를 놔두면 틀린 보고',
         '기준·지표·설정을 바꾸지 않고 6항목만 확인 → 버그 없음. 이어서 "왜 반응하지 않는가"를 '
         '열화 성분 분해로 따로 물었다'],
        ['판정 도구가 풀지도 않은 주기를 실패로 셌다',
         'B0 1회차에서 QP 실패 96건 (2·3회차는 0건)',
         '녹화가 enable보다 4.6 s 먼저 시작돼 MPC 비활성 주기가 집계에 들어갔다',
         '기준 문구·임계값은 그대로 두고 도구 집계만 고쳤다(status 0 & 반복 0 = 풀이 미실행). '
         '원자료는 solve_fail_raw로 병기, 단위 테스트 6개 추가'],
    ], widths=[2.1, 3.1, 2.8, 4.65], size=10)
    textbox(s, (0.35, 5.55, 12.65, 1.0), [
        (0, '공통 원칙: 결과를 본 뒤 판정 기준이나 판정 도구를 고치지 않는다. 고친 것은 집계 오류 하나이고 '
            '수정 전·후 결과 파일을 둘 다 남겼다. 사례 7건 전체는 docs/final/project_record.md 2절.', False, BLUE),
    ], size=11)

    s = deck.lead(3, '3. 프로젝트 수행결과')
    textbox(s, (0.35, 0.95, 6.4, 5.6), [
        (0, '주요기능 — S/W', True, BLUE),
        (1, 'scan_mask_node: /scan → /scan_raw(원본) + /scan_loc(열화). 레벨 전환은 주행 거리로만'),
        (1, 'quality_node: AMCL 공분산을 복도 방향·가로·yaw로 분해'),
        (1, 'confidence_node: 동결된 선형 매핑 → Confidence(0 ~ 1)'),
        (1, 'v_ref_node: 조건(B0/B1/P)별 목표 속도. 조건 간 차이는 이 함수 하나뿐'),
        (1, 'MPC 노드(C++14, OSQP 0.6.3): LTV MPC, N=20, dt=0.05 s, 20 Hz'),
        (1, 'estop_node: /scan_raw 전방 직사각형 구역, 래치 해제는 사람만'),
        (1, '도구: 재생 파이프라인, 사후 보정, 판정·원인 분석 계산, 단위 테스트'),
        (0, '주요기능 — H/W', True, BLUE),
        (1, 'F1TENTH 1/10 섀시(wheelbase 0.33 m), VESC FW 6.2(±5000 ERPM)'),
        (1, 'Jetson Nano(L4T R32.6.1, ROS Melodic) — MPC를 보드에서 20 Hz로 푼다'),
        (1, 'Hokuyo UST-10LX 270°, 1081빔 — 두 갈래로 분기'),
        (1, '실제 속도 범위 0.26 ~ 0.66 m/s (ERPM 한계)'),
    ], size=12)
    table(s, (7.0, 0.95, 6.0, 3.3), [
        ['#', '결과', '숫자'],
        ['1', 'Phase 5 NO-GO (세 조건 모두 불통과)', '방향 2/6, CI가 0 포함, ΔC −0.032'],
        ['2', '계산 오류가 아니다 (6항목 검증)', 'AMCL 유효 빔 52% 감소, 파티클 506개 동일'],
        ['3', '원인: 지표와 코스 기하의 불일치', '좌우·방향 6/6 반응, 앞뒤는 무반응'],
        ['4', '열화 성분 분해', '정면 cone 제거가 cross 77% / yaw 89% 재현'],
        ['5', '실현 가능성 없음(현재 조건)', 'ΔC 0.039 ~ 0.060, Δv 0.015 ~ 0.024 m/s'],
        ['6', '(엔지니어링) MPC B0 실차 3/3 완주', 'QP p99 3.2 ~ 3.4 ms, 조향 포화 0'],
    ], widths=[0.35, 2.9, 2.75], size=11)
    textbox(s, (7.0, 4.55, 6.0, 1.9), [
        (3, '성과 (공모전·논문·등록 등)', True, BLUE),
        (0, '현재 외부 성과 없음. 국내 학술대회 투고는 검토 단계이고 확정 일정은 없다(4장)'),
        (0, '산출물: 저장소 전체(재현용 zip), 결과 문서 6종, 그림 8종·표 8종, bag(Release)'),
    ], size=12, fill='F7F7F7', border=GRAY)

    s = deck.more('3. 수행결과 ① Phase 5 판정 = NO-GO')
    table(s, (0.35, 0.95, 6.3, 1.1), [
        ['#', '조건', '기준', '결과', '통과'],
        ['1', '방향 일치', '6/6', '2/6', ('미달', RED)],
        ['2', 'primary CI', 'CI가 0 제외', 'HL −0.0092, CI [−0.0244, +0.0040]', ('미달', RED)],
        ['3', 'dynamic range', '≥ 0.1', 'HL −0.032', ('미달', RED)],
    ], widths=[0.3, 1.2, 1.1, 3.1, 0.6], size=10)
    textbox(s, (6.95, 0.95, 6.1, 1.2), [
        (0, '주 지표는 방향이 오히려 반대였다 — 6블록 중 4블록에서 L2의 공분산이 더 작다(= 더 자신 있다)'),
        (0, '반복 재생 변동(중앙값 0.0137)이 블록별 차이의 최대 크기(0.0244)와 같은 규모 → 신호가 잡음에 묻힌다'),
        (0, '판정 규칙대로 제어 실험(P, B1)과 pilot으로 넘어가지 않고 종료했다'),
    ], size=11)
    figure(s, 'fig03_phase5', 1.35, 2.3, 10.5,
           '그림 3. Phase 5 판정. (a) 블록별 sigma_along (b) HL 추정과 정확 CI(96.9%) '
           '(c) 동결한 세 조건. 사후 보정 데이터의 한계 3종이 모든 숫자에 붙는다.')

    s = deck.more('3. 수행결과 ② 판정 검증 — 계산 오류가 아니다')
    table(s, (0.35, 0.95, 7.4, 2.4), [
        ['#', '점검', '결과'],
        ['1', '축 매핑', '정상 — 합성 공분산 투입 시험에서 along/cross가 올바르게 갈린다'],
        ['2', 'sigma_xy 정의', '정상 — trace가 아니라 2×2 최대 고유값의 제곱근'],
        ['3', 'masking 동작', '정상 — inf를 넣은 빔은 AMCL likelihood_field가 건너뛴다(upstream 코드 확인)'],
        ['4', '열화 강도', '약하지 않았다 — AMCL이 쓰는 유효 빔 약 57 → 약 27개(52% 감소)'],
        ['5', '파티클 수', '설명이 아니다 — L0 506.1 / L2 506.7개, 퍼짐과 공분산이 1% 안에서 일치'],
        ['6', '재생 입력', '정상 — L0의 /scan_loc = /scan_raw, L2는 구간 안 647 scan만 열화'],
    ], widths=[0.3, 1.5, 5.6], size=11)
    textbox(s, (8.0, 0.95, 5.0, 3.0), [
        (0, '"정보를 뺏었는데 확신이 커졌다"는 결과는 버그를 의심하게 한다', True, BLUE),
        (1, '기준·지표·설정을 하나도 바꾸지 않고 확인만 했다'),
        (0, '결론: 버그 없음', True, RED),
        (1, '공분산 수축은 파티클 분포에서 실재한다'),
        (1, '다만 그 수축이 유의한지는 이 단계에서 답하지 않는다 — Phase 5의 −0.0092는 '
            '원인 분석의 재생 반복 변동(0.008 ~ 0.018) 범위 안이다'),
    ], size=12)
    textbox(s, (0.35, 3.75, 12.65, 1.2), [
        (3, '파티클 퍼짐(spread_*)은 공분산과 독립으로 /particlecloud에서 직접 쟀다. 두 값이 1% 안에서 '
            '일치하므로 "공분산 계산만 틀렸다"는 설명이 성립하지 않는다. 이 검증은 지표를 바꾸지 않았고, '
            '다음 장의 원인 분석은 판정 뒤에 한 탐색적 분석이다.', False, GRAY),
    ], size=11)

    s = deck.more('3. 수행결과 ③ 원인 분석 — 왜 반응하지 않았는가')
    textbox(s, (0.35, 0.93, 12.65, 0.6), [
        (0, '열화를 정면 cone 제거(L2F)와 무작위 드롭(L2R)으로 쪼개 같은 bag에 다시 적용했다(추가 재생 36회). '
            '판정과 동결 파일은 바꾸지 않았고, 분석 기준을 분석 전에 따로 고정해 커밋한 뒤 돌렸다.'),
    ], size=12)
    figure(s, 'fig04_cause', 0.55, 1.6, 11.6,
           '그림 4. 열화 성분 분해(열화 구간 중앙값). (a) 앞뒤 성분은 어느 조건에도 반응하지 않는다 '
           '(b)(c) 좌우·방향은 L2·L2F에서 6/6 반응. 탐색적 분석이며 판정을 바꾸지 않는다.')
    textbox(s, (0.35, 5.85, 12.65, 1.0), [
        (0, 'L2F(정면 cone 제거)만으로 L2 효과의 77%(cross), 89%(yaw)가 재현된다. L2R(무작위 드롭)은 빔을 더 '
            '많이(324 > 214) 지웠는데도 효과가 거의 0이다', True, BLUE),
        (0, '방향 오차(abs_e_yaw)도 같이 커지므로 cross·yaw는 정직하게 나빠진 것이다(과신이 아니다)'),
    ], size=11)

    s = deck.more('3. 수행결과 ③-2 기하적 설명 — 왜 앞뒤 정보가 없는가')
    table(s, (0.35, 1.0, 12.65, 2.2), [
        ['빔', '주는 정보', '지우면'],
        ['정면 빔 (±0.8 rad, 367빔)',
         '멀리 있는 벽을 얕은 각도로 맞아 방향(yaw)과 좌우 위치에 가장 큰 지렛대를 준다',
         'yaw·cross가 나빠진다 — 관측된 반응은 전부 여기서 나왔다'],
        ['복도 방향(앞뒤) 정보',
         '평평한 벽에서는 어디에서도 나오지 않는다. 앞뒤로 움직여도 scan이 거의 같다',
         '53.7%를 지워도 변화가 없다 — 주 지표 sigma_along이 무반응인 이유'],
        ['측면 빔 (바깥 714빔)', '같은 벽을 여러 빔이 중복해서 본다',
         '30% 무작위로 줄여도 정보가 거의 줄지 않는다'],
    ], widths=[2.6, 5.6, 4.45], size=12)
    textbox(s, (0.35, 3.45, 6.3, 3.2), [
        (0, '정리', True, RED),
        (0, 'NO-GO의 원인은 지표 계산 오류가 아니라 primary(sigma_along)와 코스 기하(특징 없는 직선 복도)의 '
            '불일치다'),
        (0, '열화 구간을 특징 없는 곳에 둔 것은 설계상 옳았다 — 효과가 다른 특징에 가려지지 않는다. '
            '그러나 같은 이유로 그 구간에는 복도 방향 정보가 애초에 없다'),
        (0, '"어디에 열화를 넣을까"와 "무엇을 주 지표로 삼을까"는 같이 정해야 하는 문제였다', True, BLUE),
    ], size=12)
    textbox(s, (6.95, 3.45, 6.08, 3.2), [
        (0, '다음에 한다면', True, BLUE),
        (1, '지표를 고르기 전에, 그 코스에서 어떤 방향 정보가 열화되는지 별도 bag으로 먼저 확인한다'),
        (1, '판정 데이터와 다른 bag으로 하면 선택 편향이 아니다'),
        (1, '특징이 있는 코스(코너, S자) 또는 더 긴 예측 거리(= 더 빠른 플랫폼)로 처음부터 설계한다'),
    ], size=12)

    s = deck.more('3. 수행결과 ④ 실현 가능성 — 지표를 바꿔도 안 된다')
    textbox(s, (0.35, 0.93, 12.65, 0.6), [
        (0, '"반응한 성분(sigma_cross, sigma_yaw)으로 primary를 바꾸면 되지 않나?" — (1) 두 신호는 동결 기준에서 '
            'secondary(탐색적)로 지정한 것이라 데이터를 본 뒤 올리면 선택 편향이고, (2) 그 비용을 들여도 기준에 못 미친다.'),
    ], size=12)
    figure(s, 'fig05_feasibility', 0.55, 1.55, 11.6,
           '그림 5. 제어까지 전달되는 양. (a) ΔConfidence 0.039 ~ 0.060 < 동결 기준 0.1 '
           '(b) Δ목표 속도 0.015 ~ 0.024 m/s < 평균 속도 허용 오차 0.033 m/s (c) 횡방향 환산 < 좌우 여유의 1%.')
    textbox(s, (0.35, 5.55, 12.65, 1.5), [
        (0, '전달 경로: Δsigma 0.007 ~ 0.010 → (매핑 폭 0.25 m / 0.12 rad) → ΔC 0.039 ~ 0.060 → '
            '(속도 폭 0.398 m/s) → Δ목표 속도 0.015 ~ 0.024 m/s → (예측 거리 0.66 m) → 횡방향 1 cm 미만', True, BLUE),
        (0, '이 코스·이 속도·이 열화에서는 어느 성분으로 바꾸어도 제어적으로 의미 있는 차이가 나오지 않는다. '
            'P와 B1을 돌려도 평균 속도가 허용 오차 안에서 같아져 비교가 성립하지 않는다 → Quality-v2를 진행하지 않았다', True, RED),
        (0, '제안: 저속·짧은 예측 거리를 가진 시스템(실내 물류 로봇, 주차 보조)에서 불확실성 기반 속도 제어를 '
            '설계할 때는 이 규모 계산을 먼저 해 볼 것'),
    ], size=11)

    s = deck.more('3. 수행결과 ⑤ MPC B0 실차 검증 (연구 결론과 무관)')
    table(s, (0.35, 0.95, 9.4, 1.5), [
        ['#', '사전 기준', '결과', '판정'],
        ['1', '3/3 완주, 정지 구간(17.57 ~ 22.05 m) 안에서 정지', 'estop 0회, 18.015 / 17.858 / 17.918 m', ('통과', GREEN)],
        ['2', 'QP 실패 0회', '주행 중 0회 (원자료 96/0/0 — 96건은 풀이 미실행 집계 오류)', ('통과', GREEN)],
        ['3', '지속적 조향 포화 없음', '포화 비율 0, 최장 연속 0.00 s', ('통과', GREEN)],
        ['4', '비상 정지 정상 동작', '현장 8단계 확인 + 204 회차 bag 기록', ('통과', GREEN)],
        ['5', 'Jetson 풀이 시간 p99 < 15 ms', '테스트 1.27 ~ 1.35 ms, 주행 중 3.2 ~ 3.4 ms', ('통과', GREEN)],
    ], widths=[0.3, 3.4, 4.9, 0.8], size=10)
    figure(s, 'fig06_b0_drive', 0.35, 2.75, 9.4,
           '그림 6. MPC B0 최소 검증 3회(2026-11-23). (a) 목표 0.45 m/s에 평균 0.411 ~ 0.442 m/s '
           '(b) 횡오차는 세 번 모두 같은 쪽으로 6 ~ 9 cm — 기준이 아니라 기록만 한다 (c) QP 풀이 시간.')
    slot(s, (9.95, 0.95, 3.08, 2.3), '[사진: 주행 중 차]',
         '복도에서 MPC로 달리는 차를 뒤/옆에서 찍은 사진')
    textbox(s, (9.95, 3.45, 3.08, 3.2), [
        (0, '이 절의 결과는 연구 결론에 포함하지 않는다', True, RED),
        (1, '구현한 MPC가 실차에서 도는지 본 1회 세션 기록이다'),
        (0, '기록만 하는 숫자', True, BLUE),
        (1, '|e_y| 평균 0.064 ~ 0.088 m, 세 번 모두 같은 쪽(−)'),
        (1, '원인은 서보 중립값(0.5304)과 앞바퀴 정렬 — 고치지 않았다'),
        (1, 'e_y는 AMCL pose로 계산한 제어 수렴 지표이고 위치 참값이 아니다'),
    ], size=11)

    s = deck.more('3. 수행결과 ⑥ 전방 비상 정지')
    figure(s, 'fig07_estop', 0.35, 1.5, 8.0,
           '그림 7. (a) 204 회차에서 사람이 전방 구역에 들어오자 obstacle로 래치되고 명령 속도가 0이 되었으며 '
           '396주기 동안 스스로 풀리지 않았다 (b) 구역 기하.')
    textbox(s, (8.6, 0.95, 4.43, 3.2), [
        (0, '왜 따로 만들었나', True, BLUE),
        (1, 'd_min(270° 최소 거리)은 복도 측면 벽 때문에 항상 작아 기준으로 쓸 수 없다'),
        (0, '구역 (laser frame)', True, BLUE),
        (1, 'x 0.16 m(실측) ~ 0.16 + 반응거리 + 제동거리 + 여유 0.25 m, 반폭 0.235 m'),
        (1, '0.45 m/s에서 x 0.16 ~ 0.46 m'),
        (0, '설계 판단', True, RED),
        (1, '입력은 반드시 /scan_raw — 열화 조건에서만 안전망이 약해지면 안 된다'),
        (1, '구역을 조향에 따라 휘게 하지 않는다 — 조향이 틀렸을 때 안전망까지 무너지면 안 된다'),
        (1, '자동 해제를 없앴다 — 해제는 사람만(/safety/estop_reset)'),
    ], size=11)
    slot(s, (8.6, 4.3, 4.43, 2.2), '[사진: 비상 정지 시연]',
         '차 앞에 장애물(상자)을 둔 순간 — 204 회차는 사람이 주행 중 차 앞에 장애물을 놓은 회차다')
    textbox(s, (0.35, 4.3, 8.0, 0.9), [
        (3, '204 회차는 사람이 주행 중 차 앞에 장애물을 놓아 비상 정지를 시연한 회차다. 그래서 통과 기준 판정에서는 '
            '제외하고 비상 정지 동작 증거로만 썼다.', False, GRAY),
    ], size=11)

    s = deck.more('3. 수행결과 — 작동 동영상과 산출물')
    textbox(s, (0.35, 0.93, 12.65, 0.5), [
        (0, '영상은 유튜브에 올려 링크로 첨부한다(파일 첨부 아님). 아래 세 개 자리에 URL을 넣는다.', True, BLUE),
    ], size=12)
    slots = [
        ('[영상 URL ①] MPC B0 실차 주행', 'bag 재생 화면 40 ~ 50 s — 목표 0.45 m/s로 18 m 주행 후 정지 구간에서 정지'),
        ('[영상 URL ②] 비상 정지 시연', '20 ~ 25 s — 전방 장애물에 래치, 명령 속도 0, 스스로 풀리지 않는다'),
        ('[영상 URL ③] L0 vs L2 재생 비교', '30 ~ 40 s 2분할 — 같은 주행에 masking만 다르게 넣은 bag 재생 화면'),
    ]
    for i, (label, note) in enumerate(slots):
        slot(s, (0.35 + i * 4.3, 1.6, 4.0, 2.3), label, note)
    textbox(s, (0.35, 4.2, 6.3, 2.4), [
        (0, '영상에 반드시 자막으로 적는 것', True, RED),
        (1, '①②는 실차 bag 재생 화면이다 (실차 주행을 그 자리에서 촬영한 것이 아니다)'),
        (1, '③은 실차를 두 번 달린 것이 아니라 같은 주행 데이터에 열화만 다르게 넣은 것이다'),
        (1, '사후 보정 데이터의 한계 3종'),
        (0, '실차 사진·영상(사람이 찍은 것)은 docs/final/media_slots.md의 목록대로 넣는다'),
    ], size=11)
    textbox(s, (6.95, 4.2, 6.08, 2.4), [
        (0, '산출물', True, BLUE),
        (1, '재현용 소스코드 zip (README의 5절만 보고 빌드할 수 있다)'),
        (1, '결과 문서: Phase 5 판정, 판정 검증, 원인 분석, 실현 가능성, B0 결과'),
        (1, '그림 8종·표 8종 (make_figures.py로 재생성)'),
        (1, '실차 bag: private GitHub Release bags-20261126 (용량 때문에 저장소에 넣지 않는다)'),
    ], size=11)

    s = deck.lead(4, '4. 예상효과')
    textbox(s, (0.35, 0.95, 6.4, 5.6), [
        (0, '기대효과 — 기존과의 차별점', True, BLUE),
        (1, '① 안전 관문(gate) 설계 방법론 — 제어 비교 앞에 지표 반응성 관문을 두고 기준을 측정 전에 동결했다. '
            '그래서 실패했을 때도 어디에서 왜 실패했는지 말할 수 있다 (요구사항 → 사전 합격 기준 → 측정 → 판정)'),
        (1, '② 측위 신뢰도를 제어에 연동하는 구조 — 진단 지표 → 정규화 신뢰도 → 목표 속도를 별도 노드로 분리해 '
            '조건 간 차이가 함수 하나뿐이 되게 했다. 바꿀 때 영향 범위가 좁다'),
        (1, '③ 설계 전에 규모 계산을 하라는 결과 — 저속·짧은 예측에서는 공분산 변화가 제어량으로 거의 전달되지 않는다'),
        (1, '④ 열화 주입 + 재생 평가 틀 — 물리 환경을 바꾸지 않고 localization 입력에만 열화를 주고 같은 로그를 '
            '조건만 바꿔 재생한다. 주행 변동이 빠지고 같은 데이터로 성분 분해까지 된다'),
        (1, '⑤ 안전망 분리 원칙 — 안전 기능 입력을 열화되지 않는 원본 센서로 고정하고 자동 해제를 없앴다. '
            '"시험 조건이 안전 기능을 약화시키지 않는다"의 구체적 예다'),
    ], size=12)
    textbox(s, (7.0, 0.95, 6.03, 3.2), [
        (0, '활용분야', True, BLUE),
        (1, 'ADAS·자율주행 기능의 사내 검증 절차 — 사전 합격 기준 동결과 음성 결과 보고 체계'),
        (1, '센서 고장·오염 시나리오 기반 검증과 재현 가능한 회귀 시험 (열화 주입 + 재생)'),
        (1, '저속 실내 물류 로봇, 주차 보조 — 불확실성 기반 속도 제어의 규모 계산'),
        (1, '측위 모듈의 진단 신호 표준화(제어가 소비 가능한 형태)'),
        (1, 'F1TENTH 교육·경진대회용 실차 MPC 스택과 안전망'),
    ], size=12)
    textbox(s, (7.0, 4.35, 6.03, 2.2), [
        (0, '다음에 한다면', True, RED),
        (1, '지표를 고르기 전에 그 코스에서 어떤 방향 정보가 열화되는지 별도 bag으로 먼저 확인한다'),
        (1, 'Δsigma → ΔC → Δ속도 → 횡방향 여유 규모를 먼저 계산한다'),
        (1, '특징이 있는 코스 또는 더 긴 예측 거리(= 더 빠른 플랫폼)로 처음부터 설계한다'),
        (1, 'gain과 조향 중립값을 줄자로 실측한 뒤 데이터를 찍는다'),
    ], size=11)

    s = deck.more('4. 예상효과 — 향후 경진대회·학술대회 연계 계획(안)')
    table(s, (0.35, 0.95, 12.65, 3.0), [
        ['구분', '대상', '무엇을 내보낼 수 있나', '먼저 할 것', '상태'],
        ['경진대회', 'F1TENTH 자율주행 경주', '실차 선형 MPC 스택(Jetson 20 Hz, QP p99 3.4 ms)과 안전망',
         '속도 상한 확대(gain·ERPM 재설정), 경로 추종 튜닝, 장애물 회피', '일정·요건 미확인'],
        ['경진대회', '국내 대학생 자율주행 경진대회', '같은 스택 + 측위 신뢰도 연동 감속 아이디어',
         '실차 속도 범위 확대, 신뢰도 지표 재설계', '일정·요건 미확인'],
        ['학술대회', '국내 학술대회 (예: 한국자동차공학회, 제어로봇시스템학회) 포스터/구두',
         '사전 동결 기준으로 지표 반응성을 검증했고 실패했다는 음성 결과(negative result)와 원인 분석',
         '관련 연구 정리, 블록 수 보강 여부 결정', '투고 검토 수준'],
        ['전시·보고', '교내·사업단 성과 전시', '보고서·발표 자료, 주행·비상 정지 영상', '영상 촬영과 편집', '바로 가능'],
    ], widths=[1.0, 2.6, 3.9, 3.3, 1.5], size=10)
    textbox(s, (0.35, 2.75, 6.3, 2.4), [
        (0, '계획(안)이다', True, RED),
        (1, '위 대회·학회의 올해 일정과 참가 요건은 아직 확인하지 않았다'),
        (1, '확인 전에는 "참가 예정"이 아니라 "검토 대상"으로 읽는다'),
        (0, '음성 결과를 그대로 내보내는 것이 이 프로젝트의 강점이다', True, BLUE),
        (1, '기준을 미리 동결하고 판정 후 바꾸지 않았다는 기록(git 태그, 커밋 순서)이 함께 있어 '
            '결과가 부정적이어도 재현 가능한 보고가 된다'),
    ], size=11)
    textbox(s, (6.95, 2.75, 6.08, 2.4), [
        (0, '연계를 위해 먼저 해결할 것', True, BLUE),
        (1, '속도 상한 — 현재 0.66 m/s(ERPM 한계). 구동계 설정 재검토가 필요하다'),
        (1, '조향 중립값·앞바퀴 정렬 — 이번에 고치지 않았다. 고속에서는 그대로 두면 안 된다'),
        (1, '지표 재설계 — 반응한 성분으로 바꾸려면 새 기준 동결 + 새 데이터'),
        (1, '코스 — 특징이 있는 코스(코너, S자)에서 다시 설계. 이번 데이터를 보고 바꾸는 것은 선택 편향'),
    ], size=11)

    s = deck.lead(5, '5. 그 외 — 한계')
    table(s, (0.35, 0.95, 7.5, 3.6), [
        ['#', '한계', '내용'],
        ['1', '사후 보정 데이터', 'gain 추정 / 출발 전 정지 규칙 위반 / 녹화 시작 위치 추정'],
        ['2', '참값(GT)이 없다', '원인 분석의 기준도 같은 라이다·같은 맵을 쓴다. 공통 편향이 측정값과 같은 규모라 '
                                 '절대 오차로 쓸 수 없고 조건 간 비교로만 썼다'],
        ['3', '합성 열화', '각도 제거 + 무작위 드롭 두 가지만. 반사율 저하·다중 반사·유리면은 보지 않았다. 강도도 L2 하나'],
        ['4', '코스 한 곳, 차량 한 대', '직선 복도 한 곳. 코너·S자·다른 건물은 확인하지 않았다'],
        ['5', '저속', '속도 상한 0.66 m/s. 규모 계산은 이 속도에 묶여 있다'],
        ['6', '블록 6개', '동결 기준의 최소치. 6블록 정확 CI는 95%를 요구하면 실제 96.9%가 된다'],
        ['7', '앞바퀴 정렬이 틀어져 있다', '서보 중립값 0.5304를 고치지 않았다. B0 주행의 횡오차에 영향이 있다'],
        ['8', '제어 실험을 하지 않았다', '원래 질문("P가 B1보다 안전한가")에 이 보고는 답하지 않는다'],
    ], widths=[0.3, 1.9, 5.3], size=10)
    table(s, (8.05, 0.95, 4.98, 2.6), [
        ['말할 수 있다', '말할 수 없다'],
        ['이 코스·이 열화에서 sigma_along은 반응하지 않는다', '다른 코스에서도 그렇다'],
        ['sigma_cross·sigma_yaw는 일관되게 반응한다(탐색적)', '그 성분이 좋은 Quality 지표다'],
        ['반응량이 제어로 전달되는 크기가 허용 오차보다 작다', 'Confidence 기반 속도 제어가 일반적으로 쓸모없다'],
        ['공분산 수축이 파티클 분포에서 실재한다', '그것이 과신이다 / 아니다 (GT 없음)'],
        ['열화는 AMCL 유효 빔을 52% 줄일 만큼 충분했다', '더 강한 열화에서는 어떤가'],
    ], widths=[2.5, 2.5], size=10)
    textbox(s, (8.05, 3.75, 4.98, 1.4), [
        (0, '안전 사고와 일탈', True, RED),
        (1, '인명 피해·차량 파손 없음'),
        (1, '202 ~ 204 의도치 않은 출발: 이전 trial 후 MPC를 disable하지 않아 비상 정지를 푸는 순간 출발. '
            '절차 보완 — trial 종료마다 enable false 확인'),
    ], size=10)

    s = deck.more('5. 그 외 — 배운 점과 AI 활용')
    textbox(s, (0.35, 0.95, 6.4, 5.6), [
        (0, '프로젝트를 통해 배운 점', True, BLUE),
        (1, '기술 — 파티클 필터 공분산의 의미와 한계, 공분산을 좌표축이 아니라 환경 축(복도 방향/가로)으로 '
            '분해해야 보인다는 것'),
        (1, '기술 — LTV MPC를 QP로 푸는 구현(OSQP)과 임베디드 보드에서 주기를 맞추는 문제(C++14, p99 3.4 ms)'),
        (1, '기술 — ROS 토픽 분기로 "시험 조건이 안전 기능을 약화시키지 않는" 구조를 만드는 방법'),
        (1, '방법 — 판정 기준을 측정 전에 동결하면 결과가 나쁘게 나와도 보고할 수 있다. '
            '거꾸로 기준을 뒤에 고치면 그 뒤의 모든 숫자가 의미를 잃는다'),
        (1, '방법 — 직관에 반하는 결과가 나오면 먼저 "버그인가"를 지표를 바꾸지 않고 가린다'),
        (1, '방법 — 설계 전에 전달량 규모 계산(Δ지표 → Δ제어량)을 해 보면 되는지 안 되는지 미리 안다'),
        (1, '교훈 — 센서·구동계 보정값(gain, 서보 중립값)을 먼저 실측하지 않으면 그 뒤 데이터 전체에 '
            '한계가 붙는다'),
    ], size=12)
    table(s, (7.0, 0.95, 6.03, 2.4), [
        ['구분', '누가 했나'],
        ['실험 설계(코스, 열화 강도, 조건 구성)', '팀'],
        ['판정 기준 결정과 동결', '팀 (결과 보기 전, git 태그로 고정)'],
        ['실차 조작(주행, 비상 정지 시험, 측정)', '팀'],
        ['코드 작성·리팩터링, 단위 테스트', '팀 + Claude'],
        ['데이터 분석 스크립트, 그림·표 생성', '팀 + Claude'],
        ['문서·보고서·발표 자료 초안', '팀 + Claude'],
    ], widths=[3.6, 2.4], size=11)
    textbox(s, (7.0, 3.55, 6.03, 2.8), [
        (0, 'AI 활용', True, BLUE),
        (1, '개발과 분석 전반에 Claude(Claude Code)를 코드 작성·데이터 분석·문서 작성 보조로 사용했다'),
        (1, '실험 설계 결정, 판정 기준, 실차 조작은 팀이 직접 했다'),
        (0, '판단이 갈린 사례', True, RED),
        (1, '도구가 낸 "QP 실패 96건"을 그대로 쓸지 집계 오류로 볼지 — 원자료(모드·status·반복·시각)를 '
            '직접 확인한 뒤 팀이 결정했고, 기준 문구는 바꾸지 않고 도구만 고쳤다'),
    ], size=11)

    s = deck.lead(6, '6. 참고자료')
    textbox(s, (0.35, 0.95, 7.4, 5.6), [
        (0, '참고문헌', True, BLUE),
        (2, '[1] M. O\'Kelly et al., "F1TENTH: An Open-source Evaluation Environment for '
            'Autonomous Racing," arXiv:1901.07720, 2019.'),
        (2, '[2] W. Hess, D. Kohler, H. Rapp, D. Andor, "Real-time loop closure in 2D LIDAR SLAM," '
            'IEEE ICRA, pp. 1271–1278, 2016.'),
        (2, '[3] F. Borrelli, A. Bemporad, M. Morari, Predictive Control for Linear and Hybrid '
            'Systems, Cambridge University Press, 2017.'),
        (2, '[4] J. Kong, M. Pfeiffer, G. Schildbach, F. Borrelli, "Kinematic and dynamic vehicle '
            'model-based model predictive control for autonomous vehicles," IEEE IV, pp. 1094–1099, 2015.'),
        (2, '[5] L. Hewing, K. P. Wabersich, M. Menner, M. N. Zeilinger, "Learning-based model '
            'predictive control: Toward safe learning in control," Annual Review of Control, '
            'Robotics, and Autonomous Systems, vol. 3, pp. 269–296, 2020.'),
        (0, '사용한 소프트웨어', True, BLUE),
        (1, 'ROS Melodic (amcl, urg_node, vesc_driver), OSQP 0.6.3, F1TENTH f1tenth_system'),
        (1, '우리가 수정한 범위는 jetson/patches/f1tenth_system/에 패치 2개로 남겼다'),
    ], size=11)
    textbox(s, (7.95, 0.95, 5.08, 5.6), [
        (0, '저장소 결과 문서', True, BLUE),
        (1, 'docs/phase5_result_20261120.md — Phase 5 판정'),
        (1, 'docs/phase5_cause_analysis.md — 판정 검증·원인 분석·실현 가능성'),
        (1, 'docs/bag_correction_20261120.md — 사후 보정'),
        (1, 'docs/mpc_b0_result_20261123.md — B0 결과'),
        (1, 'docs/experiment_design.md, docs/estop.md — 설계'),
        (0, '제출물', True, BLUE),
        (1, '결과발표자료_F1x-It.pptx (이 파일)'),
        (1, '결과보고서_F1x-It.docx'),
        (1, 'F1x-It_소스코드.zip (README 5절로 재현)'),
        (1, '실차 bag: private Release bags-20261126'),
        (0, '그림·표 출처', True, BLUE),
        (1, 'docs/final/figures (8종, make_figures.py), docs/final/tables (8종)'),
    ], size=11)

    path = deck.save()
    print('만들었다: %s (%d장)' % (path, len(deck.order)))
    return path


if __name__ == '__main__':
    build()

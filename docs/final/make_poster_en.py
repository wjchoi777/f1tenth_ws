#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""영어 포스터를 만든다 — A0 세로(841 x 1189 mm).

    python3 docs/final/make_poster_en.py

결과: docs/final/F1x-It_Poster_EN.pptx (+ 같은 폴더에 PDF, LibreOffice가 있으면)

docs/templates/ 에는 발표자료 pptx와 보고서 hwp 양식만 있고 **포스터 양식은 없다.**
그래서 발표 자료와 같은 색·글꼴 느낌으로 새로 짰다. 양식이 나중에 생기면 그것을 따른다.

글씨 크기: 본문 28 pt(기준 최소 24 pt 위), 소제목 40 pt, 제목 86 pt.
그림은 docs/final/figures_en/, 사진 자리는 점선 상자다(docs/final/media/ 가 비어 있다).
숫자는 docs/final/tables/ 와 결과 폴더에서만 가져왔다.
"""
import os
import sys

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Mm, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
FIG = os.path.join(HERE, 'figures_en')
OUT = os.path.join(HERE, 'F1x-It_Poster_EN.pptx')

sys.path.insert(0, HERE)
import en_script as S                                                  # noqa: E402

FONT = 'Segoe UI'
FONT_EA = '맑은 고딕'
INK = '15202B'
MUTED = '5B6B7A'
BLUE = '1F6FEB'
RED = 'C0392B'
GREEN = '1E7A46'
BAND = 'E8F0FB'
EDGE = 'C9D7E8'

W, H = 33.11, 46.81                 # 841 x 1189 mm, 인치
MARGIN = 1.35
COL_W = (W - 2 * MARGIN - 0.9) / 2.0
COL_X = (MARGIN, MARGIN + COL_W + 0.9)

TITLE_PT = 86
SUB_PT = 40
HEAD_PT = 40
BODY_PT = 28
NUM_PT = 44
SMALL_PT = 20


def _face(run):
    rPr = run._r.get_or_add_rPr()
    for tag, typeface in (('a:latin', FONT), ('a:ea', FONT_EA), ('a:cs', FONT)):
        el = rPr.find(qn(tag))
        if el is None:
            el = rPr.makeelement(qn(tag), {})
            rPr.append(el)
        el.set('typeface', typeface)


def style(run, size, bold=False, color=INK):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)
    _face(run)


def text(slide, box, lines, size=BODY_PT, color=INK, bold=False, align=PP_ALIGN.LEFT,
         bullet=False, spc=1.2, after=10):
    left, top, width, height = box
    shape = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width),
                                     Inches(height))
    tf = shape.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    for i, line in enumerate(lines):
        body, bold_i, color_i = (line if isinstance(line, tuple) else (line, bold, color))
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spc
        p.space_before = Pt(0)
        p.space_after = Pt(after)
        run = p.add_run()
        run.text = ('•  ' + body) if bullet else body
        style(run, size, bold_i, color_i)
    return shape


def card(slide, box, heading, accent=BLUE):
    """제목 띠가 있는 카드. 반환값은 내용에 쓸 수 있는 영역이다."""
    left, top, width, height = box
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top),
                                   Inches(width), Inches(height))
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor.from_string('FFFFFF')
    shape.line.color.rgb = RGBColor.from_string(EDGE)
    shape.line.width = Pt(2)
    shape.shadow.inherit = False
    shape.text_frame.text = ''
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left + 0.35),
                                 Inches(top + 0.45), Inches(0.22), Inches(0.95))
    bar.fill.solid()
    bar.fill.fore_color.rgb = RGBColor.from_string(accent)
    bar.line.fill.background()
    bar.shadow.inherit = False
    text(slide, (left + 0.80, top + 0.40, width - 1.2, 1.1), [heading], size=HEAD_PT,
         bold=True, color=INK)
    return (left + 0.55, top + 1.75, width - 1.1, height - 2.3)


def picture(slide, name, area, max_h=None, center=True):
    path = os.path.join(FIG, name + '.png')
    left, top, width, height = area
    probe = slide.shapes.add_picture(path, 0, 0)
    nat_w, nat_h = Emu(probe.width).inches, Emu(probe.height).inches
    probe._element.getparent().remove(probe._element)
    limit_h = min(height, max_h) if max_h else height
    scale = min(width / nat_w, limit_h / nat_h)
    w, h = nat_w * scale, nat_h * scale
    x = left + (width - w) / 2.0 if center else left
    slide.shapes.add_picture(path, Inches(x), Inches(top), Inches(w), Inches(h))
    return top + h


def slot(slide, box, label, note):
    left, top, width, height = box
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top),
                                  Inches(width), Inches(height))
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor.from_string('F4F7FA')
    shape.line.color.rgb = RGBColor.from_string(BLUE)
    shape.line.width = Pt(2.5)
    shape.line.dash_style = 4
    shape.shadow.inherit = False
    tf = shape.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = label
    style(run, BODY_PT, True, BLUE)
    p2 = tf.add_paragraph()
    p2.alignment = PP_ALIGN.CENTER
    p2.space_before = Pt(8)
    run2 = p2.add_run()
    run2.text = note
    style(run2, SMALL_PT, False, MUTED)
    return shape


def stat(slide, box, value, label, color=INK):
    left, top, width, height = box
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top),
                                  Inches(width), Inches(height))
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor.from_string(BAND)
    shape.line.fill.background()
    shape.shadow.inherit = False
    tf = shape.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = value
    style(run, NUM_PT, True, color)
    p2 = tf.add_paragraph()
    p2.alignment = PP_ALIGN.CENTER
    run2 = p2.add_run()
    run2.text = label
    style(run2, SMALL_PT, False, MUTED)
    return shape


def build():
    prs = Presentation()
    prs.slide_width = Mm(841)
    prs.slide_height = Mm(1189)
    slide = prs.slides.add_slide(prs.slide_layouts[6])

    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width,
                                prs.slide_height)
    bg.fill.solid()
    bg.fill.fore_color.rgb = RGBColor.from_string('F7FAFD')
    bg.line.fill.background()
    bg.shadow.inherit = False

    # ------------------------------------------------------------- 머리말
    head = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(6.5))
    head.fill.solid()
    head.fill.fore_color.rgb = RGBColor.from_string(BAND)
    head.line.fill.background()
    head.shadow.inherit = False
    text(slide, (MARGIN, 0.75, W - 2 * MARGIN, 2.6),
         ['Slow Down When You Are Not Sure'], size=TITLE_PT, bold=True,
         align=PP_ALIGN.CENTER, spc=1.0, after=0)
    text(slide, (MARGIN, 3.00, W - 2 * MARGIN, 1.3),
         ['Testing a localization-confidence speed controller on a 1/10 scale car'],
         size=SUB_PT, color=MUTED, align=PP_ALIGN.CENTER, spc=1.0, after=0)
    text(slide, (MARGIN, 4.45, W - 2 * MARGIN, 1.6),
         ['Team F1x-It   |   ' + ' / '.join(m.split(',')[0] for m in S.MEMBERS),
          'Advisor: TODO   |   Mentor: TODO   |   ' + S.TERM],
         size=26, color=INK, align=PP_ALIGN.CENTER, spc=1.1, after=4)

    # --------------------------------------------------- 1. 동기 / 2. 접근
    area = card(slide, (COL_X[0], 7.1, COL_W, 10.8), '1  Motivation')
    text(slide, (area[0], area[1], area[2], 2.4),
         ['A self-driving car must know where it is. Ours matches laser scans to a map.',
          'In a long corridor with flat walls, every spot looks the same - so the car '
          'loses track of how far it has gone.'],
         size=BODY_PT, after=14)
    picture(slide, 'en01_problem', (area[0], area[1] + 3.1, area[2], 5.7))

    area = card(slide, (COL_X[1], 7.1, COL_W, 10.8), '2  Our idea')
    text(slide, (area[0], area[1], area[2], 2.4),
         ['Ask the position estimator how sure it is, turn that into one number, '
          'and let the number set the speed.',
          'Confident: full speed. Unsure: slow down.'],
         size=BODY_PT, after=14)
    picture(slide, 'en02_idea', (area[0], area[1] + 3.1, area[2], 5.7))

    # ------------------------------------------------------------- 3. 방법
    area = card(slide, (MARGIN, 18.4, W - 2 * MARGIN, 10.4), '3  Approach')
    half = (area[2] - 0.9) / 2.0
    text(slide, (area[0], area[1], half, 1.6),
         ['Six blocks. Only the target speed changes between conditions; the safety '
          'stop reads the untouched scan.'], size=BODY_PT, after=10)
    picture(slide, 'en03_system', (area[0], area[1] + 2.1, half, 3.6))
    text(slide, (area[0], area[1] + 5.9, half, 1.6),
         ['We blind the scanner in software - 581 of 1081 beams deleted (53.7 %) - '
          'so we can make the car unsure on demand.'], size=BODY_PT, after=10)

    right = area[0] + half + 0.9
    text(slide, (right, area[1], half, 1.6),
         ['One straight corridor 2.875 m wide, driven one way: speed up, blinded '
          'stretch, recover, stop.'], size=BODY_PT, after=10)
    picture(slide, 'en04_track', (right, area[1] + 2.1, half, 3.2))
    picture(slide, 'en05_mask', (right, area[1] + 5.5, half, 2.9))

    # ------------------------------------------------------------- 4. 결과
    area = card(slide, (MARGIN, 29.3, W - 2 * MARGIN, 7.8), '4  Key results', accent=RED)
    text(slide, (area[0], area[1] - 0.25, area[2], 1.3),
         [('Verdict: NO-GO. All three pass marks, frozen before we saw any data, failed.',
           True, RED)], size=32, after=8)
    row_y = area[1] + 1.15
    box_w = (area[2] - 1.8) / 3.0
    stat(slide, (area[0], row_y, box_w, 2.1), '2 of 6',
         'runs got worse when blinded (needed 6)', color=RED)
    stat(slide, (area[0] + box_w + 0.9, row_y, box_w, 2.1), '0.03',
         'confidence change (needed 0.10)', color=RED)
    stat(slide, (area[0] + 2 * (box_w + 0.9), row_y, box_w, 2.1), '0.5 cm',
         'best case at the end of the plan, in 1.03 m of free space', color=RED)
    text(slide, (area[0], row_y + 2.35, area[2], 2.9),
         ['Cause: a straight corridor carries almost no forward information to begin '
          'with. Taping over the front view removes what the corridor never had. '
          'Six separate checks (axes, formula, beams actually removed, blinding '
          'strength, particle count, replay inputs) found no bug - the blinding '
          'worked, the number simply did not move.',
          'So we did not run the speed comparison. Loosening the pass marks after '
          'seeing the data would have produced a nicer number that means nothing.'],
         size=24, after=8)
    text(slide, (area[0], area[1] + 5.15, area[2], 0.9), [S.LIMITS], size=18,
         color=MUTED, spc=1.05, after=0)

    # -------------------------------------------- 5. 실차 주행과 비상 정지
    area = card(slide, (MARGIN, 37.4, W - 2 * MARGIN, 5.3),
                '5  The controller on the real car', accent=GREEN)
    slot(slide, (area[0], area[1] - 0.15, 7.2, 2.9), '[PHOTO: car driving]',
         'In the corridor, side or rear view')
    slot(slide, (area[0] + 7.6, area[1] - 0.15, 7.2, 2.9),
         '[PHOTO: emergency stop]', 'Box in front of the stopped car')
    right5 = area[0] + 15.4
    text(slide, (right5, area[1] - 0.25, area[2] - 15.4, 3.1),
         [('It does drive itself - 3 of 3 runs, nobody touching anything.', True, GREEN),
          '0.411 - 0.442 m/s against a 0.45 m/s target. Stopped inside the marked zone '
          '(17.57 - 22.05 m) every time. Hardest solve 3.4 ms against a 15 ms budget. '
          'Zero emergency stops during the runs.',
          'A separate watchdog reads the untouched scan, latches on anything in front, '
          'and only a human can release it.'],
         size=24, after=8)

    # ------------------------------------------------------- 6. 결론 + QR + 한계
    area = card(slide, (MARGIN, 43.1, W - 2 * MARGIN, 3.3), '6  Conclusion', accent=GREEN)
    text(slide, (area[0], area[1] - 0.30, area[2] - 6.2, 1.9),
         ['Knowing when to trust your own position is itself a safety feature.',
          'A negative result reported with its cause is still a result.',
          'Next time: a narrower course, stronger blinding, and a true position to '
          'compare against.'],
         size=25, bullet=True, after=6)
    picture(slide, 'en19_qr_github', (area[0] + area[2] - 5.9, 43.55, 2.5, 2.5))
    slot(slide, (area[0] + area[2] - 2.9, 43.75, 2.5, 2.0), '[QR: video]', 'TODO')

    prs.save(OUT)
    return OUT


def main():
    path = build()
    print('wrote %s' % os.path.relpath(path, ROOT))
    print('  크기: 841 x 1189 mm (A0 세로), 1쪽')


if __name__ == '__main__':
    main()

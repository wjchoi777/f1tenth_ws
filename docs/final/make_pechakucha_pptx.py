#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""영어 페차쿠차 발표 자료를 만든다 — 표지 1장 + 본문 정확히 20장.

    python3 docs/final/make_pechakucha_pptx.py

양식: docs/templates/결과발표자료_팀명.pptx (디자인·마스터·글꼴·로고·구분선을 그대로 쓴다)
결과: docs/final/F1x-It_Presentation_EN.pptx

평가 기준에 맞춘 것
  - 본문 정확히 20장. 표지는 세지 않는다
  - 모든 장에 자동 전환 20초(advTm 20000)를 넣어 PowerPoint에서 바로 녹화할 수 있게 한다
  - 장당 글은 제목 + 짧은 문장 1~2개. 큰 그림이나 클립 하나가 주인공이다
  - 발표자 노트에 영어 대본(45~55단어)과 한국어 대본을 같이 넣는다

내용과 대본은 docs/final/en_script.py 하나에만 있다. 그림은 docs/final/figures_en/,
클립은 docs/final/clips/ 에서 읽는다. 사진과 영상은 사람이 넣는다(점선 자리 표시).
"""
import copy
import glob
import io
import os
import sys

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
FIG = os.path.join(HERE, 'figures_en')
CLIPS = os.path.join(HERE, 'clips')
TPL_DIR = os.path.join(ROOT, 'docs', 'templates')
OUT = os.path.join(HERE, 'F1x-It_Presentation_EN.pptx')

sys.path.insert(0, HERE)
import en_script as S                                                  # noqa: E402

FONT = 'Segoe UI'
FONT_EA = '맑은 고딕'
INK = '262626'
BLUE = '0070C0'
GRAY = '767676'

ADVANCE_MS = 20000

TITLE_PT = 24
LEAD_PT = 15
BODY_PT = 14
CAP_PT = 11

LINE_Y = 0.78
SLIDE_W = 13.3333
CONTENT_TOP = 1.46
CONTENT_BOTTOM = 7.12


# --------------------------------------------------------------------- 서식
def _face(run):
    """latin과 동아시아 글꼴을 같이 지정한다. font.name은 latin만 바꾼다."""
    rPr = run._r.get_or_add_rPr()
    for tag, typeface in (('a:latin', FONT), ('a:ea', FONT_EA), ('a:cs', FONT)):
        el = rPr.find(qn(tag))
        if el is None:
            el = rPr.makeelement(qn(tag), {})
            rPr.append(el)
        el.set('typeface', typeface)


def style(run, size=BODY_PT, bold=False, color=INK):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)
    _face(run)


def textbox(slide, box, lines, size=BODY_PT, color=INK, bold=False, align=PP_ALIGN.LEFT,
            bullet=False, spc=1.18):
    left, top, width, height = box
    shape = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width),
                                     Inches(height))
    tf = shape.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    for i, text in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spc
        p.space_before = Pt(0)
        p.space_after = Pt(6 if bullet else 2)
        run = p.add_run()
        run.text = ('- ' + text) if bullet else text
        style(run, size, bold, color)
    return shape


def picture(slide, path, top, bottom, max_width, center_x=SLIDE_W / 2.0):
    """가용 높이와 폭 안에 맞춰 가운데 정렬로 넣는다."""
    probe = slide.shapes.add_picture(path, 0, 0)
    nat_w, nat_h = Emu(probe.width).inches, Emu(probe.height).inches
    probe._element.getparent().remove(probe._element)
    scale = min(max_width / nat_w, (bottom - top) / nat_h)
    w, h = nat_w * scale, nat_h * scale
    return slide.shapes.add_picture(path, Inches(center_x - w / 2.0), Inches(top),
                                    Inches(w), Inches(h))


def slot(slide, box, label, note):
    """사람이 사진·영상을 넣을 빈 자리. 넣은 뒤에는 이 상자를 지운다."""
    left, top, width, height = box
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top),
                                   Inches(width), Inches(height))
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor.from_string('F4F7FA')
    shape.line.color.rgb = RGBColor.from_string(BLUE)
    shape.line.width = Pt(1.25)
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
    p2.space_before = Pt(6)
    run2 = p2.add_run()
    run2.text = note
    style(run2, CAP_PT, False, GRAY)
    return shape


def caption(slide, box, text, align=PP_ALIGN.CENTER):
    return textbox(slide, box, [text], size=CAP_PT, color=GRAY, align=align, spc=1.05)


# -------------------------------------------------------- 20초 자동 전환
def auto_advance(slide, ms=ADVANCE_MS):
    """p:sld 에 <p:transition advTm="20000"/> 를 넣는다. python-pptx에 API가 없다.

    CT_Slide의 자식 순서는 cSld, clrMapOvr, transition, timing, extLst 라서 clrMapOvr
    뒤에 넣는다. PowerPoint는 이 값을 '화면 전환: 다음 시간 후 00:20.00'으로 읽는다.
    """
    sld = slide._element
    for existing in sld.findall(qn('p:transition')):
        sld.remove(existing)
    el = sld.makeelement(qn('p:transition'), {'advTm': str(int(ms)), 'spd': 'med'})
    anchor = sld.find(qn('p:clrMapOvr'))
    if anchor is None:
        anchor = sld.find(qn('p:cSld'))
    anchor.addnext(el)
    return el


# ------------------------------------------------------------------ 발표자 노트
def notes(slide, en, ko):
    tf = slide.notes_slide.notes_text_frame
    tf.clear()
    blocks = [
        ('EN (%d words, 20 s)' % S.word_count(en), True),
        (en, False),
        ('', False),
        ('KO (20초)', True),
        (ko, False),
    ]
    for i, (text, bold) in enumerate(blocks):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        run = p.add_run()
        run.text = text
        style(run, 12, bold, INK)


# ----------------------------------------------------------------------- 덱
class Deck(object):
    def __init__(self):
        hits = glob.glob(os.path.join(TPL_DIR, '*.pptx'))
        if not hits:
            raise SystemExit('양식 파일이 없다: %s' % TPL_DIR)
        self.prs = Presentation(hits[0])
        self.spare = list(self.prs.slides)[1:]
        src = self.spare[0]
        self.decor = {}
        for sh in src.shapes:
            if sh.shape_type == MSO_SHAPE_TYPE.LINE:
                self.decor['line'] = copy.deepcopy(sh._element)
            elif sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
                self.decor['logo'] = sh.image.blob
                self.decor['logo_box'] = (Emu(sh.left).inches, Emu(sh.top).inches,
                                          Emu(sh.width).inches, Emu(sh.height).inches)
        self.layout = src.slide_layout
        self.order = [self.prs.slides[0]]

    def body(self, title):
        """양식 안내 장을 먼저 다 쓰고, 모자라면 같은 레이아웃으로 새로 만든다."""
        if self.spare:
            slide = self.spare.pop(0)
            for sh in list(slide.shapes):
                if sh.name.startswith('TextBox'):
                    sh._element.getparent().remove(sh._element)
        else:
            slide = self.prs.slides.add_slide(self.layout)
            slide._element.set('showMasterSp', '0')
            for ph in list(slide.placeholders):
                if ph.placeholder_format.idx != 0:
                    ph._element.getparent().remove(ph._element)
            slide.shapes._spTree.append(copy.deepcopy(self.decor['line']))
            box = self.decor['logo_box']
            slide.shapes.add_picture(io.BytesIO(self.decor['logo']), Inches(box[0]),
                                     Inches(box[1]), Inches(box[2]), Inches(box[3]))
        ph = slide.shapes[0]
        tf = ph.text_frame
        tf.clear()
        run = tf.paragraphs[0].add_run()
        run.text = title
        style(run, TITLE_PT, False, INK)
        self.order.append(slide)
        return slide

    def finish(self):
        tree = self.prs.slides._sldIdLst
        ids = {}
        for el, slide in zip(list(tree), list(self.prs.slides)):
            ids[id(slide._element)] = el
        for el in list(tree):
            tree.remove(el)
        for slide in self.order:
            tree.append(ids[id(slide._element)])
        self.prs.save(OUT)
        return OUT


# -------------------------------------------------------------------- 표지
def cover(prs):
    slide = prs.slides[0]

    def retext(shape, lines, size, gap=4):
        tf = shape.text_frame
        keep = tf.paragraphs[0].runs[0]
        for run in list(tf.paragraphs[0].runs)[1:]:
            run._r.getparent().remove(run._r)
        for p in list(tf.paragraphs)[1:]:
            p._p.getparent().remove(p._p)
        keep.text = lines[0]
        keep.font.size = Pt(size)
        _face(keep)
        for extra in lines[1:]:
            p = tf.add_paragraph()
            p.alignment = tf.paragraphs[0].alignment
            run = p.add_run()
            run.text = extra
            run._r.get_or_add_rPr().append(copy.deepcopy(keep._r.get_or_add_rPr()))
            style(run, size - gap, False, INK)

    for sh in list(slide.shapes):
        if sh.has_text_frame and '샘플 양식' in sh.text_frame.text:
            sh._element.getparent().remove(sh._element)
            continue
        if sh.has_text_frame and sh.text_frame.text.strip() == '2026-하계':
            retext(sh, [S.TERM], 14)
            continue
        if sh.name == '제목 1' and sh.shape_type == MSO_SHAPE_TYPE.PLACEHOLDER:
            retext(sh, ['Project Final Presentation'], 28)
            continue
        if sh.name == '부제목 2' and sh.shape_type == MSO_SHAPE_TYPE.PLACEHOLDER:
            retext(sh, [S.TITLE_EN], 17)
            continue
        if sh.name == '부제목 2' and sh.shape_type == MSO_SHAPE_TYPE.TEXT_BOX:
            tf = sh.text_frame
            tf.clear()
            rows = ([S.ADVISOR, S.MENTOR, 'Team : %s' % S.TEAM, 'Members :']
                    + ['    ' + m for m in S.MEMBERS]
                    + ['Period : %s' % S.TERM])
            for i, text in enumerate(rows):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                p.line_spacing = 1.15
                p.space_before = Pt(0)
                p.space_after = Pt(0)
                run = p.add_run()
                run.text = text
                style(run, 13, False, INK)
    return slide


# ------------------------------------------------------------------ 본문 배치
def lay_out(slide, spec):
    textbox(slide, (0.55, 0.88, 12.2, 0.46), spec['lead'], size=LEAD_PT, color=INK,
            spc=1.12)

    kind = spec['visual'][0]
    extra = spec.get('extra')
    extra_figure = spec.get('extra_figure')
    extra_slot = spec.get('extra_slot')

    if kind == 'figure':
        path = os.path.join(FIG, spec['visual'][1] + '.png')
        if extra_figure or extra_slot:
            picture(slide, path, CONTENT_TOP, CONTENT_BOTTOM - 0.3, 8.3, center_x=4.7)
            if extra_figure:
                picture(slide, os.path.join(FIG, extra_figure + '.png'),
                        CONTENT_TOP + 0.1, CONTENT_TOP + 3.5, 2.9, center_x=10.9)
            if extra_slot:
                slot(slide, (9.6, 5.15, 2.6, 1.5), extra_slot[0], extra_slot[1])
        else:
            picture(slide, path, CONTENT_TOP, CONTENT_BOTTOM, 11.6)

    elif kind == 'clip':
        name = spec['visual'][1]
        gif = os.path.join(CLIPS, name + '.gif')
        if os.path.exists(gif):
            pic = picture(slide, gif, CONTENT_TOP, CONTENT_BOTTOM - 0.42, 9.6)
            bottom = Emu(pic.top).inches + Emu(pic.height).inches
            caption(slide, (0.6, bottom + 0.08, 12.1, 0.3),
                    '%s  (animated, plays in slideshow; %s)'
                    % (os.path.basename(gif), spec['visual'][2]))
        else:
            slot(slide, (1.8, CONTENT_TOP, 9.7, 4.9),
                 '[CLIP of 20 s or less: %s]' % name, spec['visual'][2])

    else:                                                       # 'slot' — 사진·영상
        label, note = spec['visual'][1], spec['visual'][2]
        if extra:
            slot(slide, (0.55, CONTENT_TOP, 7.5, 5.0), label, note)
            textbox(slide, (8.35, CONTENT_TOP + 0.5, 4.45, 3.8), extra, size=BODY_PT,
                    bullet=True)
        elif extra_figure:
            slot(slide, (0.55, CONTENT_TOP, 7.0, 5.0), label, note)
            picture(slide, os.path.join(FIG, extra_figure + '.png'),
                    CONTENT_TOP + 0.9, CONTENT_TOP + 4.1, 5.3, center_x=10.3)
        else:
            slot(slide, (1.8, CONTENT_TOP, 9.7, 5.0), label, note)


def main():
    deck = Deck()
    cover(deck.prs)
    auto_advance(deck.prs.slides[0])
    for spec in S.SLIDES:
        slide = deck.body(spec['title'])
        lay_out(slide, spec)
        notes(slide, spec['en'], spec['ko'])
        auto_advance(slide)
    path = deck.finish()
    total = len(Presentation(path).slides.__iter__.__self__._sldIdLst)
    print('wrote %s' % os.path.relpath(path, ROOT))
    print('  표지 1장 + 본문 %d장 (전체 %d장)' % (total - 1, total))
    print('  모든 장에 자동 전환 %d초' % (ADVANCE_MS // 1000))
    print('  대본 단어 수: %s' % [S.word_count(s['en']) for s in S.SLIDES])


if __name__ == '__main__':
    main()

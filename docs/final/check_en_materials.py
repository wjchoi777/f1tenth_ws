#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""영어 제출물이 평가 기준을 지키는지 검사한다.

    python3 docs/final/check_en_materials.py

검사 항목
  1. 발표 pptx 가 표지 1장 + 본문 정확히 20장인가 (초과하면 감점)
  2. 모든 장에 20초 자동 전환(advTm=20000)이 들어 있는가
  3. 모든 본문 장에 영어·한국어 발표자 노트가 있고 영어가 45~55단어인가
  4. 본문 장마다 그림·클립·자리 표시가 하나 이상 있는가 (글만 있는 장이 없는가)
  5. 포스터가 A0 세로(841 x 1189 mm) 1쪽인가
  6. 클립이 20초 이내인가
실패하면 0이 아닌 코드로 끝난다.
"""
import os
import sys

from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.util import Mm

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import en_script as S                                                  # noqa: E402

DECK = os.path.join(HERE, 'F1x-It_Presentation_EN.pptx')
POSTER = os.path.join(HERE, 'F1x-It_Poster_EN.pptx')
CLIPS = os.path.join(HERE, 'clips')

BODY_SLIDES = 20
ADVANCE_MS = 20000
WORD_MIN, WORD_MAX = 45, 55
CLIP_LIMIT_S = 20.0

PICTURE, AUTO_SHAPE = 13, 1

fails = []


def check(ok, label, detail=''):
    print('%s %s%s' % ('  ok ' if ok else 'FAIL', label,
                       ('  — ' + detail) if detail else ''))
    if not ok:
        fails.append(label)


def check_deck():
    if not os.path.exists(DECK):
        check(False, '발표 pptx 가 있다', DECK)
        return
    prs = Presentation(DECK)
    slides = list(prs.slides)
    check(len(slides) == BODY_SLIDES + 1, '표지 1장 + 본문 %d장' % BODY_SLIDES,
          '실제 %d장' % len(slides))

    bad = [i for i, s in enumerate(slides)
           if s._element.find(qn('p:transition')) is None
           or s._element.find(qn('p:transition')).get('advTm') != str(ADVANCE_MS)]
    check(not bad, '모든 장에 %d초 자동 전환' % (ADVANCE_MS // 1000),
          '빠진 장: %s' % bad)

    missing_notes, bad_words, textonly = [], [], []
    for i, slide in enumerate(slides[1:], 1):
        if not slide.has_notes_slide:
            missing_notes.append(i)
            continue
        note = slide.notes_slide.notes_text_frame.text
        if 'EN (' not in note or 'KO (' not in note:
            missing_notes.append(i)
        spec = S.SLIDES[i - 1]
        n = S.word_count(spec['en'])
        if not WORD_MIN <= n <= WORD_MAX:
            bad_words.append((i, n))
        kinds = set(sh.shape_type for sh in slide.shapes)
        if PICTURE not in kinds and AUTO_SHAPE not in kinds:
            textonly.append(i)
    check(not missing_notes, '본문 20장에 영어·한국어 노트', '빠진 장: %s' % missing_notes)
    check(not bad_words, '영어 대본이 %d~%d단어' % (WORD_MIN, WORD_MAX),
          '벗어난 장: %s' % bad_words)
    check(not textonly, '모든 장에 그림·클립·자리 표시', '글만 있는 장: %s' % textonly)


def check_poster():
    if not os.path.exists(POSTER):
        check(False, '포스터 pptx 가 있다', POSTER)
        return
    prs = Presentation(POSTER)
    check(len(list(prs.slides)) == 1, '포스터가 1쪽')
    check(prs.slide_width == Mm(841) and prs.slide_height == Mm(1189),
          '포스터가 A0 세로 841 x 1189 mm',
          '%d x %d EMU' % (prs.slide_width, prs.slide_height))


def check_clips():
    try:
        from PIL import Image
    except ImportError:
        print('  -- Pillow 없음, 클립 길이 검사 건너뜀')
        return
    gifs = sorted(f for f in os.listdir(CLIPS) if f.endswith('.gif')) \
        if os.path.isdir(CLIPS) else []
    check(bool(gifs), '클립이 있다', '%s' % gifs)
    for name in gifs:
        with Image.open(os.path.join(CLIPS, name)) as im:
            total = 0.0
            for frame in range(im.n_frames):
                im.seek(frame)
                total += im.info.get('duration', 100) / 1000.0
        check(total <= CLIP_LIMIT_S, '%s 가 %.0f초 이내' % (name, CLIP_LIMIT_S),
              '%.1f초' % total)


def main():
    print('영어 제출물 검사 (%s)' % os.path.relpath(HERE, ROOT))
    check_deck()
    check_poster()
    check_clips()
    if fails:
        print('\n실패 %d건: %s' % (len(fails), ', '.join(fails)))
        return 1
    print('\n통과')
    return 0


if __name__ == '__main__':
    sys.exit(main())

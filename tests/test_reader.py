import numpy as np
from PIL import Image

from reader import chat_box_by_scrollbar


def game_chat(width=900, height=400, left=120, right=700, top=180, bottom=330):
    """A made-up lower game window: scenery, the chat's dark lines, its scrollbar (a grey track
    with blue arrow buttons at both ends) and the near-black frame line under it, no time stamps."""
    rng = np.random.default_rng(1)
    a = rng.integers(30, 200, (height, width, 3)).astype(np.uint8)  # scenery
    a[top:bottom, left:right] = (20, 24, 40)
    a[top:bottom, right:right + 14] = (170, 170, 170)  # the track
    a[top:top + 14, right + 1:right + 14] = (60, 90, 200)  # the arrows
    a[bottom - 14:bottom, right + 1:right + 14] = (60, 90, 200)
    a[bottom + 3, left:right + 14] = (12, 12, 12)  # the frame line
    return Image.fromarray(a)


def test_chat_found_by_its_scrollbar():
    box = chat_box_by_scrollbar(game_chat())
    assert box and abs(box["left"] - 120) <= 3 and box["left"] + box["width"] == 699
    assert abs(box["top"] - 178) <= 2 and abs(box["top"] + box["height"] - 331) <= 2


def test_no_scrollbar_no_chat():
    a = np.random.default_rng(2).integers(30, 200, (400, 900, 3)).astype(np.uint8)
    assert chat_box_by_scrollbar(Image.fromarray(a)) is None


def test_a_longer_grey_bar_in_the_scene_doesnt_hide_the_chat():
    img = game_chat(left=200, right=760)
    a = np.asarray(img).copy()
    a[20:380, 100:114] = (170, 170, 170)  # a taller "scrollbar" with nothing chat-wide beside it
    a[20:34, 101:114] = a[366:380, 101:114] = (60, 90, 200)
    a[383, 40:114] = (12, 12, 12)
    box = chat_box_by_scrollbar(Image.fromarray(a))
    assert box and box["left"] + box["width"] == 759


def test_drop_scene_blanks_the_dim_scene_but_keeps_chat_text_and_bands():
    import numpy as np
    from reader import drop_scene, BACKGROUNDS
    img = np.full((30, 100, 3), 40, np.uint8)       # the scene through the chat box
    img[2:6, 10:20] = 255                            # white map chat
    img[2:6, 60:70] = (120, 110, 100)                # a name tag behind the chat
    img[8:12, 30:40] = (0, 255, 0)                   # a whisper
    img[8:12, 60:70] = (190, 190, 190)               # a grey speech bubble behind it
    img[20:28] = BACKGROUNDS["super_megaphone"]      # a megaphone band...
    img[22:26, 10:20] = (119, 0, 66)                 # ...and its dark text
    out = drop_scene(img)
    assert (out[2:6, 10:20] == 255).all() and (out[8:12, 30:40] == img[8:12, 30:40]).all()
    assert (out[2:6, 60:70] == 0).all() and (out[8:12, 60:70] == 0).all()
    assert (out[20:28] == img[20:28]).all()


def test_drop_scene_follows_a_fade():
    import numpy as np
    from reader import drop_scene
    img = np.full((10, 50, 3), 20, np.uint8)
    img[2:6, 5:15] = 178                             # white text, the whole picture dimmed by a fade
    img[2:6, 30:40] = 80                             # the scene behind, dimmed too
    out = drop_scene(img)
    assert (out[2:6, 5:15] == 178).all() and (out[2:6, 30:40] == 0).all()


def test_korean_boxes_are_spotted_and_their_name_kept():
    from reader import keep_head, looks_korean
    line = [(0, 0), (500, 0), (500, 30), (0, 30)]  # a box 500 wide, 30 high
    assert looks_korean(line, "[12:36]Joel：早?", 0.94, 0.55)             # Hangul read as Chinese
    assert looks_korean(line, "[12:34]Wil:", 0.99, 0.55)                  # Hangul dropped: too little for the box
    assert looks_korean(line, "[12:36] Joel : hi", 0.40, 0.55)            # unsure
    assert not looks_korean(line, "[12:35] QuestGuy : finally 32!! gg ok", 0.98, 0.55)
    assert not looks_korean(line, "[12:39] Joel : Hej åäö, funkar det?", 0.98, 0.55)
    assert keep_head("[12:37] Littlewall:", "[12:37]Litlewall ㅋㅋㅋ고마워") == "[12:37] Littlewall: ㅋㅋㅋ고마워"
    assert keep_head("[12:34]Wil:", "[12:34] Wille : 안녕하세요") == "[12:34] Wille : 안녕하세요"  # it had one


def test_korean_chat_is_read():
    import pytest
    from PIL import ImageDraw, ImageFont
    import reader as core
    from pathlib import Path
    font_file = Path("C:/Windows/Fonts/malgun.ttf")
    if not font_file.exists() or not (core.KOREAN_DIR / "korean_rec.onnx").exists():
        pytest.skip("no Korean font or model here")
    lines = ["[12:34] Wille : 안녕하세요 길드 여러분", "[12:35] QuestGuy : finally 32!! gg", "[12:36] Joel : 오늘 보스 갈래?"]
    img = Image.new("RGB", (548, 17 * len(lines) + 4))
    draw, font = ImageDraw.Draw(img), ImageFont.truetype(str(font_file), 12)
    for i, t in enumerate(lines):
        draw.text((3, 2 + 17 * i), t, font=font, fill=(225, 172, 254))
    import customclassic_chat as mc
    said = lambda t: (lambda p: (p["time"], p["name"], p["body"].replace(" ", "")))(mc.parse(t))
    assert [said(ln.text) for ln in core.Reader(core.Config()).read(img)] == [said(t) for t in lines]


def test_korean_in_the_games_own_font_is_read():
    """A row from the game itself (white map chat): the main recogniser reads "[18:35] QuestGu:" and
    blanks, and the Korean one must still be asked."""
    import pytest
    import reader as core
    if not (core.KOREAN_DIR / "korean_rec.onnx").exists():
        pytest.skip("no Korean model")
    from pathlib import Path
    img = Image.open(Path(__file__).parent / "data" / "korean_row.png")
    texts = [ln.text for ln in core.Reader(core.Config()).read(img)]
    assert any("QuestGuy" in t and "안녕하세요" in t and "여러분" in t for t in texts), texts

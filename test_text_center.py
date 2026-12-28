from PIL import Image,ImageOps
from text_center import centered,displaced
from text_context import crop


def test_edge_target_stays_centered_and_mirrors_once():
    im = Image.new('L',(200,100),20)
    im.putpixel((190,50),240)
    box = [.91,.40,.99,.60]
    assert displaced(im.size,box)
    a = centered(im,box,False)
    b = centered(ImageOps.mirror(im),box,True)
    assert a.getpixel((a.width//2,a.height//2))==240
    assert a.getpixel((a.width-1,0))==127
    assert ImageOps.mirror(a).tobytes()==b.tobytes()


def test_interior_is_unchanged():
    im = Image.new('L',(200,100),40)
    box = [.4,.45,.6,.55]
    assert not displaced(im.size,box)
    assert centered(im,box,False).tobytes()==crop(im,box,False).tobytes()

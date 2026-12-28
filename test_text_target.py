from PIL import Image,ImageOps
from text_target import outlined


def test_outline_tracks_target_with_asymmetric_mirror_and_preserves_interior():
    im = Image.new('L',(200,100),50)
    im.putpixel((180,50),200)
    box = [.85,.4,.95,.6]
    for view,mirror in [(im,False),(ImageOps.mirror(im),True)]:
        result = outlined(view,box,mirror)
        x,y = result.width//2,result.height//2
        assert result.getpixel((x-11,y))==(255,0,0)
        assert result.getpixel((x-int(mirror),y))==(200,200,200)

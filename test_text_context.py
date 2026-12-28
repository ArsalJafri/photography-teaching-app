from PIL import Image, ImageOps

from text_context import crop


def test_crop_retains_context_without_including_entire_frame():
    im = Image.linear_gradient('L').rotate(90)
    for rect in ([.1,.3,.2,.4],[0,0,1,1],[.65,.5,.85,.6]):
        a = crop(im,rect,False)
        b = crop(ImageOps.mirror(im),rect,True)
        assert a.width < im.width and a.height < im.height
        assert ImageOps.mirror(a).tobytes()==b.tobytes()

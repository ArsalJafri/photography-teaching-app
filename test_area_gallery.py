from area_gallery import overlay


def test_overlay_uses_original_frame():
    assert overlay(None, 'mark') == ''
    assert overlay([.25, .25, .75, .75], 'model') == (
        '<rect class="model" x="250.0" y="250.0" width="500.0" height="500.0"/>')

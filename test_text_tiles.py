from text_tiles import owner, restore, windows


def test_tile_restores_original_coordinates_and_assigns_one_owner():
    size = (101,81)
    tiles = windows(size)
    assert tiles[-1]==(50,40,101,81)
    full = restore(dict(box=[0,0,1,1]),tiles[-1],size)
    assert full['box']==[50/101,40/81,1,1]
    assert owner(full['box'],tiles,size)==8
    assert owner([.46,.48,.54,.52],tiles,size)==4

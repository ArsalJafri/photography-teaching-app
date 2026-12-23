from pathlib import Path
import subprocess

from blind_review import packet


def test_packet_order_and_controls():
    rows = {}
    for i in range(20):
        rows[str(i)] = dict(original='left' if i < 12 else None,
                            repeat='left' if 7 <= i < 12 else None,
                            original_hit=7 <= i < 12, repeat_hit=7 <= i < 12,
                            choice='neither' if i >= 12 else 'same')
    keys = packet(rows)
    assert keys == packet(dict(reversed(list(rows.items()))))
    assert len(keys) == len(set(keys)) == 12
    assert set(map(str, range(7))) <= set(keys)


def test_walkthrough():
    script = Path('blind_review.html').read_text().split('<script>')[1].split('</script>')[0]
    setup = """
    const assert=require('node:assert/strict');
    const PHOTO_DATA=Array.from({length:12},(_,j)=>'photo'+j);
    const nodes={}, choices=['P','B','O','N'].map(id=>({dataset:{id},setAttribute(){}}));
    const document={querySelectorAll:()=>choices,getElementById:id=>nodes[id]??={
      style:{},getAttribute(k){return this[k]},complete:true,setPointerCapture(){},
      getBoundingClientRect(){return {left:5,top:10,width:200,height:100}}
    }};
    """
    walkthrough = """
    assert(el('next').disabled);
    choices[0].onclick();assert(el('next').disabled);
    frame.onpointerdown({button:0,isPrimary:true,clientX:155,clientY:90});
    frame.onpointerup({isPrimary:true,clientX:55,clientY:20});
    assert.deepEqual(answers[0].rect,[250,100,750,800]);
    assert(!el('next').disabled);el('next').onclick();
    for(let j=1;j<12;j++){assert.equal(photo.src,PHOTO_DATA[j]);choices[3].onclick();el('next').onclick()}
    assert.equal(el('output').value,'Review 01 P250,100,750,800'+' N'.repeat(11));
    el('back').onclick();assert.equal(i,11);assert(!el('next').disabled);
    """
    subprocess.run(['node'], input=setup+script+walkthrough, text=True, check=True)

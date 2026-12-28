from text_fresh_review import credit,totals


def test_credit_uses_text_and_source_without_remote_html():
    info = dict(descriptionurl='https://commons.wikimedia.org/wiki/File:Photo.jpg',
                extmetadata={'Artist':{'value':'<a href="example">A &amp; B</a><img src="tracking">'},
                             'LicenseShortName':{'value':'CC BY'}})
    html = credit(info)
    assert 'A &amp; B' in html and 'tracking' not in html and 'example' not in html


def test_summary_counts_control_scenes_and_distinct_subjects():
    report = {'a':{'tiles':dict(subjects={'x':dict(located=True,exact=False)},lines=['a','b'],proposed=3,accepted=2)},
              'b':{'tiles':dict(subjects={},lines=[],proposed=4,accepted=3)}}
    assert totals(report,'tiles')==['1/1','1/1',0,2,7,5,'1/1']

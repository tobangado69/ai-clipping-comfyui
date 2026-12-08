from local_backend.reframe import crop_filter, plan_x

W, CW = 1920, 606


def s(*cs):
    return [(i * 0.5, c) for i, c in enumerate(cs)]


def test_no_faces():
    assert plan_x(s(None, None), W, CW) == []


def test_edge_face_stays_in_frame():
    assert plan_x(s(5, 5), W, CW)[0][1] == 0
    assert plan_x(s(1915, 1915), W, CW)[0][1] == W - CW


def test_stray_sample_ignored():
    seg = plan_x(s(500, 500, 1500, 500, 500), W, CW)
    assert len(seg) == 1


def test_sustained_cut_followed():
    seg = plan_x(s(500, 500, 1500, 1500, 1500), W, CW)
    assert len(seg) == 2 and seg[1][1] > seg[0][1]


def test_small_jitter_ignored():
    assert len(plan_x(s(900, 930, 880, 910), W, CW)) == 1


def test_missing_samples_hold_position():
    assert len(plan_x(s(900, None, None, 905), W, CW)) == 1


def test_filter_expression():
    f = crop_filter([(0.0, 100), (2.5, 700)], CW)
    assert f == "crop=w=606:h=ih:x='if(gte(t,2.5),700,100)':y=0"


def test_min_hold_blocks_rapid_moves():
    # pindah di 1.0 s ditunda sampai 1.5 s sejak posisi awal; hanya satu perpindahan terjadi, tidak ada goyang
    seg = plan_x(s(300, 300, 1500, 1500, 300, 300, 300), W, CW)
    assert all(b[0] - a[0] >= 1.5 for a, b in zip(seg, seg[1:]))
